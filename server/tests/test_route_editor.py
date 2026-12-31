"""US35/US41 API and US68 compatibility, isolated fake data, no remote writes."""
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import FastAPI, Header, HTTPException
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from route_editor import create_route_editor_router, schedule, Stop, distance_km
from reviews import router as reviews_router

def station(name, lat, lng, order=1, day=1, **extra):
    return dict(name=name, lat=lat, lng=lng, order=order, day=day,
                description=name, location_name="ירושלים", duration_minutes=30,
                category="היסטוריה", estimated_arrival="09:00", **extra)


STOPS = [station("תחנה א",31.77,35.2), station("תחנה ב",31.78,35.21,2)]
NEARBY = [
    station("קרובה",31.771,35.201, interests=["היסטוריה"], difficulty="קל"),
    station("רחוקה",32.0,35.25, interests=["היסטוריה"], difficulty="קל"),
    station("לא מתאימה",31.772,35.202, interests=["קניות"], difficulty="קל"),
    {**station("לא מתאימה",31.772,35.202), "category":"קניות","interests":["קניות"],"difficulty":"קל"},
    station("תחנה א",31.77,35.2, interests=["היסטוריה"], difficulty="קל"),
    station("קואורדינטות שגויות",910,35.21, interests=["היסטוריה"]),
]
# remove similarly named history-labelled example, leaving explicit nonmatch
NEARBY.pop(2)


class FakeDB:
    def __init__(self):
        self.tables = {"trips": [], "trip_reviews": [], "users": [], "user_preferences": []}
        self.fail_update = False
    def table(self,name):
        return Query(self,name)

class Query:
    def __init__(self,db,name):
        self.db=db; self.name=name; self.filters=[]; self.operation="select"; self.data=None
        self.order_field=None;self.desc=False;self.columns="*";self.one=False
    def select(self,columns="*"): self.columns=columns;return self
    def eq(self,k,v): self.filters.append((k,v,False));return self
    def neq(self,k,v): self.filters.append((k,v,True));return self
    def in_(self,k,v): self.filters.append((k,list(v),"in"));return self
    def order(self,k,desc=False): self.order_field=k;self.desc=desc;return self
    def single(self): self.one=True;return self
    def update(self,data): self.operation="update";self.data=data;return self
    def insert(self,data): self.operation="insert";self.data=data;return self
    def upsert(self,data,on_conflict):
        self.operation="upsert";self.data=data
        for k in on_conflict.split(","):self.eq(k,data[k])
        return self
    def delete(self):self.operation="delete";return self
    def execute(self):
        rows=self.db.tables[self.name]
        def match(r):
            return all(r.get(k) in v if neg=="in" else
                       r.get(k)!=v if neg else r.get(k)==v for k,v,neg in self.filters)
        found=[r for r in rows if match(r)]
        if self.operation=="insert" or self.operation=="upsert" and not found:
            row={"id":max((r.get("id",0) for r in rows),default=0)+1}
            if self.name=="trips":
                row.update(revision=0,is_saved=False,is_public=False,start_time="09:00",preferences={})
            row.update(deepcopy(self.data));rows.append(row);found=[row]
        elif self.operation in ("update","upsert"):
            if self.operation=="update" and self.db.fail_update:raise RuntimeError("fixture outage")
            for row in found:row.update(deepcopy(self.data))
        elif self.operation=="delete":
            for row in found:rows.remove(row)
        elif self.order_field:
            found.sort(key=lambda r:r.get(self.order_field) or "",reverse=self.desc)
        output=deepcopy(found)
        if self.operation=="select" and self.columns!="*":
            output=[{k:r.get(k) for k in self.columns.split(",")} for r in output]
        return SimpleNamespace(data=output[0] if self.one and output else output)


class RouteEditorTests(unittest.TestCase):
    def setUp(self):
        self.db=FakeDB()
        self.tokens={"one":(1,False),"two":(2,False),"demo":("demo-1",True)}
        def authenticated(authorization: str=Header(default="")):
            token=authorization.removeprefix("Bearer ")
            if token not in self.tokens:raise HTTPException(401,"יש להתחבר מחדש")
            uid,demo=self.tokens[token]; return token,{"user_id":uid,"demo":demo}
        self.authenticated=authenticated
        self.app=FastAPI()
        self.app.include_router(create_route_editor_router(authenticated,lambda:self.db,
            lambda dest:NEARBY,lambda r:[]))
        self.app.include_router(reviews_router)
        self.client=TestClient(self.app)
        self.one={"Authorization":"Bearer one"};self.two={"Authorization":"Bearer two"}
        self.trip=self.db.table("trips").insert({
            "user_id":1,"destination":"ירושלים","duration_value":2,"duration_unit":"days",
            "transport":"הליכה","stops":STOPS,"is_fallback":False}).execute().data[0]
        self.payload={k:self.trip[k] for k in ("destination","duration_value","duration_unit","transport","stops","is_fallback")}
        self.payload.update(trip_id=self.trip["id"],revision=0,start_time="09:00",preferences={"interests":["היסטוריה"],"difficulty":"קל","transport":"הליכה"})
        self.fake_main=SimpleNamespace(supabase=self.db,authenticated=authenticated)
        self.patch=patch.dict(sys.modules,{"main":self.fake_main})
        self.patch.start()
        self.addCleanup(self.patch.stop)
    def save(self,payload=None,headers=None):
        return self.client.post("/api/trips/save",json=payload or self.payload,headers=headers or self.one)
    def test_nearby_filters_radius_duplicates_preferences_no_mutation(self):
        payload={"destination":"ירושלים","origin":STOPS[0],"stops":STOPS,
                 "preferences":self.payload["preferences"]}
        before=deepcopy(self.db.tables)
        resp=self.client.post("/api/trips/alternatives",headers=self.one,json=payload)
        self.assertEqual(resp.status_code,200)
        self.assertEqual([x["name"] for x in resp.json()["alternatives"]],["קרובה"])
        self.assertLess(resp.json()["alternatives"][0]["distance_km"],3)
        self.assertEqual(before,self.db.tables)
        payload["preferences"]["interests"]=["מוזיקה"]
        none=self.client.post("/api/trips/alternatives",headers=self.one,json=payload)
        self.assertEqual(none.json()["alternatives"],[])
        self.assertTrue(none.json()["message"])
        self.assertEqual(before,self.db.tables)
        self.assertEqual(self.client.post("/api/trips/alternatives",json=payload).status_code,401)
    def test_save_preserves_identity_and_review(self):
        review=self.client.post(f"/api/trips/{self.trip['id']}/reviews",headers=self.one,json={"rating":5,"review_text":"מעולה"})
        self.assertEqual(review.status_code,200,review.text)
        review_id=review.json()["id"]
        payload=deepcopy(self.payload)
        payload["stops"]=[NEARBY[0],STOPS[1]]
        resp=self.save(payload)
        self.assertEqual(resp.status_code,200,resp.text)
        self.assertEqual(resp.json()["trip_id"],self.trip["id"])
        self.assertEqual(resp.json()["revision"],1)
        self.assertEqual(resp.json()["stops"][0]["estimated_arrival"],"09:00")
        self.assertGreater(resp.json()["stops"][1]["travel_minutes"],0)
        self.assertEqual(len(self.db.tables["trips"]),1)
        public=self.client.get("/api/destinations/ירושלים/reviews")
        self.assertEqual(public.status_code,200,public.text)
        self.assertEqual(public.json()["reviews"][0]["id"],review_id)
        self.assertEqual(public.json()["average_rating"],5)
        self.assertEqual(self.client.patch(f"/api/reviews/{review_id}",headers=self.two,json={"rating":1}).status_code,403)
    def test_saved_route_is_owner_only_after_new_session(self):
        resp=self.save();self.assertEqual(resp.status_code,200,resp.text)
        self.tokens.pop("one");self.tokens["new"]=(1,False)
        new={"Authorization":"Bearer new"}
        self.assertEqual(self.client.get("/api/trips/saved",headers=self.one).status_code,401)
        saved=self.client.get("/api/trips/saved",headers=new)
        self.assertEqual(saved.status_code,200)
        self.assertEqual(saved.json()["trips"][0]["trip_id"],self.trip["id"])
        self.assertEqual(self.client.get("/api/trips/saved",headers=self.two).json()["trips"],[])
        self.assertEqual(self.client.get(f"/api/trips/saved/{self.trip['id']}",headers=self.two).status_code,404)
        self.assertEqual(self.save(headers=self.two).status_code,404)
        self.assertFalse(self.db.tables["trips"][0]["is_public"])
    def test_failed_save_and_conflict_do_not_overwrite(self):
        self.assertEqual(self.save().status_code,200)
        unchanged=deepcopy(self.db.tables["trips"])
        stale=deepcopy(self.payload);stale["stops"]=[NEARBY[0]]
        self.assertEqual(self.save(stale).status_code,409)
        self.assertEqual(self.db.tables["trips"],unchanged)
        stale["revision"]=1;self.db.fail_update=True
        self.assertEqual(self.save(stale).status_code,503)
        self.assertEqual(self.db.tables["trips"],unchanged)
    def test_new_route_is_private_and_validation(self):
        body={**self.payload,"trip_id":None}
        self.assertEqual(self.save(body,headers={"Authorization":"Bearer demo"}).status_code,403)
        r=self.save(body);self.assertEqual(r.status_code,200,r.text)
        self.assertNotEqual(r.json()["trip_id"],self.trip["id"])
        self.assertFalse(r.json()["is_public"])
        self.assertEqual(self.save({**body,"stops":[]}).status_code,422)
        self.assertEqual(self.save({**body,"user_id":2}).status_code,422)
        self.assertEqual(self.save({**body,"stops":[{**STOPS[0],"lat":91}]}).status_code,422)
    def test_schedule_day_reset_and_duration(self):
        a=Stop(**STOPS[0]);b=Stop(**STOPS[1]);c=Stop(**{**NEARBY[0],"day":2})
        rows,warnings=schedule([a,c,b],"09:00","הליכה",2,"days")
        self.assertEqual([x["day"] for x in rows],[1,1,2])
        self.assertEqual(rows[2]["estimated_arrival"],"09:00")
        self.assertEqual(rows[2]["travel_minutes"],0)
        self.assertTrue(schedule([a,b],"09:00","הליכה",1,"hours")[1])
        self.assertGreater(distance_km(a,b),0)

if __name__ == "__main__":
    unittest.main()
