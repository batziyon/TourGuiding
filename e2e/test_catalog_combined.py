"""Run with python e2e/test_catalog_combined.py; only synthetic data."""
from catalog_integration_fixture import db, main
from fastapi.testclient import TestClient
from copy import deepcopy

c = TestClient(main.app)

def good(r):
    assert r.status_code == 200, r.text
    return r.json()

def login(email):
    return {"Authorization": "Bearer " + good(c.post("/api/login", json={"email": email, "password": "testpass123"}))["token"]}

def catalog(**params):
    return good(c.get("/api/trips/public", params=params))["trips"]

def ids(rows):
    return [r["id"] for r in rows]

def run():
    one, two = login("one@example.com"), login("two@example.com")
    assert set(ids(catalog())) == {101, 102, 103, 104}
    assert ids(catalog(sort="duration_asc")) == [101, 102, 103, 104]
    assert ids(catalog(sort="duration_desc")) == [104, 103, 102, 101]
    assert ids(catalog(sort="rating")) == [101, 103, 102, 104]
    assert ids(catalog(q="ארבע שעות")) == [101]
    assert ids(catalog(q="תחנה שנייה", min_rating=4, sort="rating")) == [101, 103]
    assert set(ids(catalog(destination="ירושל", trip_type="משפחתי", difficulty="קל"))) == {101, 104}
    assert ids(catalog(duration_unit="hours", max_duration=4)) == [101]
    assert catalog(q="NO_MATCH") == []
    assert c.get("/api/trips/105", headers=two).status_code == 403
    assert c.get("/api/trips/105").status_code == 403
    assert good(c.get("/api/trips/105", headers=one))["id"] == 105
    assert good(c.get("/api/trips/101", headers=two))["average_rating"] == 5
    # If the dynamic catalog detail route is registered first, /saved returns 422.
    assert {t["trip_id"] for t in good(c.get("/api/trips/saved", headers=one))["trips"]} == {101, 102, 103, 104, 105}
    assert good(c.get("/api/trips/saved", headers=two))["trips"] == []
    assert c.get("/api/trips/saved").status_code == 401
    fields = ("revision", "destination", "duration_value", "duration_unit", "transport",
              "start_time", "preferences", "is_fallback", "stops")
    payload = {k: deepcopy(db.tables["trips"][0][k]) for k in fields}
    payload.update(trip_id=101)
    payload["stops"][0]["name"] = "אטרקציה חדשה"
    payload["stops"][0]["description"] = "תיאור חדש"
    before = deepcopy(db.tables["trip_reviews"])
    res = good(c.post("/api/trips/save", headers=one, json=payload))
    assert res["trip_id"] == 101 and res["is_public"] and res["revision"] == 1
    assert db.tables["trips"][0]["title"] == "ציבורי ארבע שעות"
    assert db.tables["trip_reviews"] == before
    assert ids(catalog(q="אטרקציה חדשה")) == [101]
    assert not catalog(q="יעד ציבורי ארבע שעות")
    detail = good(c.get("/api/trips/101"))
    assert detail["stops"][0]["name"] == "אטרקציה חדשה" and detail["average_rating"] == 5
    assert c.post("/api/trips/save", headers=two, json={**payload, "revision": 1}).status_code == 404
    private = good(c.post("/api/trips/save", headers=one, json={**payload, "trip_id": None, "revision": 0}))
    assert not private["is_public"] and private["trip_id"] not in ids(catalog())
    assert c.get(f"/api/trips/{private['trip_id']}", headers=two).status_code == 403
    assert c.get("/api/trips/101/reviews").status_code == 200
    review = good(c.post("/api/trips/101/reviews", headers=two, json={"rating": 3, "review_text": "בדיקה"}))
    assert good(c.get("/api/trips/101"))["average_rating"] == 4
    assert c.patch(f"/api/reviews/{review['id']}", headers=one, json={"rating": 1}).status_code == 403
    good(c.patch(f"/api/reviews/{review['id']}", headers=two, json={"rating": 1}))
    assert good(c.get("/api/trips/101"))["average_rating"] == 3
    good(c.delete(f"/api/reviews/{review['id']}", headers=two))
    assert good(c.get("/api/trips/101"))["average_rating"] == 5
    print("PASS: catalog filters, duration/rating sort, access, saved priority, public edit, search, private save, rating create/edit/delete")

if __name__ == "__main__":
    run()
