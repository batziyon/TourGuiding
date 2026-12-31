"""Exercise the actual FastAPI app from planning through saving and reviews.
Uses only the isolated fixture's fake Supabase/Gemini, never external services.
Run: python e2e/test_route_editor_http.py
"""
from copy import deepcopy
from fastapi.testclient import TestClient
from route_editor_fixture import main, db

client = TestClient(main.app)

def login(email):
    response = client.post("/api/login", json={"email": email, "password": "testpass123"})
    assert response.status_code == 200, response.text
    return {"Authorization": "Bearer " + response.json()["token"]}

def passed(response):
    assert response.status_code == 200, response.text
    return response.json()

def run():
    first = login("one@example.com")
    plan = passed(client.post("/api/trips/plan", headers=first, json={
        "destination":"ירושלים","duration_value":2,"duration_unit":"days",
        "start_time":"09:00","use_profile_preferences":False,
        "preferences":{"interests":["היסטוריה"],"transport":"הליכה"},
    }))
    trip_id = plan["trip_id"]
    assert trip_id and len(plan["stops"]) == 3, plan
    review = passed(client.post(f"/api/trips/{trip_id}/reviews", headers=first,
                                json={"rating":5,"review_text":"בדיקת אינטגרציה"}))
    before = deepcopy(db.tables)
    alternatives = passed(client.post("/api/trips/alternatives", headers=first, json={
        "destination":plan["destination"],"origin":plan["stops"][0],
        "stops":plan["stops"],"preferences":plan["preferences"],
    }))["alternatives"]
    assert alternatives and alternatives[0]["name"]=="חלופה א", alternatives
    assert before == db.tables
    fields=("trip_id","revision","destination","duration_value","duration_unit",
            "transport","start_time","preferences","is_fallback","stops")
    payload={k:plan[k] for k in fields}
    payload["stops"]=[{**alternatives[0],"day":1},*plan["stops"][1:]]
    saved=passed(client.post("/api/trips/save", headers=first, json=payload))
    assert saved["trip_id"] == trip_id and saved["is_saved"] and saved["revision"]==1
    assert saved["stops"][0]["name"] == "חלופה א"
    assert len(db.tables["trips"])==1
    reviews=passed(client.get("/api/destinations/ירושלים/reviews"))
    assert reviews["reviews_count"]==1 and reviews["reviews"][0]["id"]==review["id"]
    snapshot=deepcopy(db.tables)
    payload["revision"]=1
    payload["stops"]=payload["stops"][1:]
    db.fail_update=True
    assert client.post("/api/trips/save", headers=first,json=payload).status_code==503
    assert db.tables==snapshot
    db.fail_update=False
    passed(client.post("/api/logout",headers=first))
    assert client.get("/api/trips/saved",headers=first).status_code==401
    second=login("one@example.com")
    assert passed(client.get("/api/trips/saved",headers=second))["trips"][0]["trip_id"]==trip_id
    assert passed(client.get(f"/api/trips/saved/{trip_id}",headers=second))["stops"]==saved["stops"]
    other=login("two@example.com")
    assert passed(client.get("/api/trips/saved",headers=other))["trips"]==[]
    assert client.get(f"/api/trips/saved/{trip_id}",headers=other).status_code==404
    assert client.post("/api/trips/save",headers=other,json=payload).status_code==404
    print("PASS: real app login, plan, replacement, save, reviews, failed save, logout/relogin, owner isolation")
if __name__=="__main__":
    run()
