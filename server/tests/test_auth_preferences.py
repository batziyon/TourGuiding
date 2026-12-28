"""API tests using an in-memory substitute for Supabase (no live data)."""
import os
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import bcrypt
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("SUPABASE_URL", "https://example.invalid")
os.environ.setdefault("SUPABASE_KEY", "test-only")
with patch("supabase.create_client"):
    import main


class FakeTable:
    def __init__(self, rows):
        self.rows = rows
        self.filters = {}
        self.values = None
        self.fields = "*"

    def select(self, fields):
        self.fields = fields
        return self

    def eq(self, field, value):
        self.filters[field] = value
        return self

    def update(self, values):
        self.values = values
        return self

    def upsert(self, values, on_conflict):
        self.values = values
        self.filters = {on_conflict: values[on_conflict]}
        if not any(row.get(on_conflict) == values[on_conflict] for row in self.rows):
            self.rows.append(deepcopy(values))
        return self

    def execute(self):
        rows = [row for row in self.rows if all(row.get(k) == v for k, v in self.filters.items())]
        if self.values is not None:
            for row in rows:
                row.update(deepcopy(self.values))
        return SimpleNamespace(data=deepcopy(rows))


class AuthPreferencesTests(unittest.TestCase):
    def setUp(self):
        password = bcrypt.hashpw(b"testpass123", bcrypt.gensalt()).decode()
        self.rows = [
            {"id": 1, "email": "one@example.com", "full_name": "One", "password_hash": password, "preferences": {}},
            {"id": 2, "email": "two@example.com", "full_name": "Two", "password_hash": password, "preferences": {}},
        ]
        self.preferences_rows = []
        tables = {"users": self.rows, "user_preferences": self.preferences_rows}
        main.supabase = SimpleNamespace(table=lambda name: FakeTable(tables[name]))
        main.sessions.clear()
        self.client = TestClient(main.app)

    def login(self, email="one@example.com"):
        result = self.client.post("/api/login", json={"email": email, "password": "testpass123"})
        self.assertEqual(result.status_code, 200)
        return {"Authorization": "Bearer " + result.json()["token"]}

    def test_bad_password_and_missing_token(self):
        self.assertEqual(self.client.post("/api/login", json={"email": "one@example.com", "password": "wrong"}).status_code, 401)
        self.assertEqual(self.client.get("/api/preferences").status_code, 401)

    def test_logout_revokes_token(self):
        auth = self.login()
        self.assertEqual(self.client.get("/api/me", headers=auth).status_code, 200)
        self.assertEqual(self.client.post("/api/logout", headers=auth).status_code, 200)
        self.assertEqual(self.client.get("/api/me", headers=auth).status_code, 401)

    def test_expired_session(self):
        auth = self.login()
        token = auth["Authorization"].split()[1]
        main.sessions[token]["expires_at"] = 0
        self.assertEqual(self.client.get("/api/me", headers=auth).status_code, 401)

    def test_preferences_persist_and_are_isolated(self):
        auth = self.login()
        initial = self.client.get("/api/preferences", headers=auth).json()
        original_trip = deepcopy(initial)
        edited = {**initial, "difficulty": "קשה", "interests": ["אוכל"]}
        result = self.client.put("/api/preferences", headers=auth, json=edited)
        self.assertEqual(result.status_code, 200)
        self.client.post("/api/logout", headers=auth)
        self.assertEqual(self.client.get("/api/preferences", headers=self.login()).json(), edited)
        self.assertEqual(self.client.get("/api/preferences", headers=self.login("two@example.com")).json(), initial)
        self.assertEqual(original_trip, initial)
        self.assertEqual(self.client.put("/api/preferences", headers=self.login(), json={"difficulty":"invalid"}).status_code, 422)

    def test_shared_contract_preserves_fields_and_user_isolation(self):
        auth = self.login()
        legacy = {"tripType": "משפחתי", "difficulty": "קשה", "interests": ["אוכל"]}
        self.assertEqual(self.client.put("/api/preferences", headers=auth, json=legacy).status_code, 200)
        path = "/api/users/me/preferences"
        self.assertEqual(self.client.get(path).status_code, 401)
        self.assertEqual(self.client.put(path, json={"interests": ["אוכל"]}).status_code, 401)
        self.assertEqual(self.client.get(path, headers=auth).json()["tripType"], "משפחתי")
        saved = self.client.put(path, headers=auth, json={"pace": "רגוע", "interests": ["תרבות"]})
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.json()["status"], "saved")
        self.assertEqual(saved.json()["data"][0]["difficulty"], "קשה")
        self.assertEqual(self.client.get("/api/preferences", headers=auth).json()["pace"], "רגוע")
        self.assertEqual(self.client.get(path, headers=self.login("two@example.com")).json()["interests"], [])
        self.assertEqual(self.client.put(path, headers=auth, json={"interests": []}).status_code, 400)
        self.assertEqual(self.client.put(path, headers=auth, json={"interests": ["אוכל"] * 6}).status_code, 422)

    def test_profile_notes_and_demo_variants(self):
        auth = self.login()
        new = {"notes":"בתי קפה מקומיים","interests":["ארכיאולוגיה","משפחות וילדים"]}
        result = self.client.put("/api/preferences", headers=auth, json=new)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(self.client.get("/api/preferences", headers=self.login()).json()["notes"], new["notes"])
        self.assertEqual(self.client.get("/api/preferences", headers=self.login("two@example.com")).json()["notes"], "")
        self.assertEqual(self.client.put("/api/users/me/preferences", headers=auth, json={"pace":"רגוע"}).json()["data"][0]["notes"],new["notes"])
        with patch.dict(os.environ, {"ENABLE_DEMO_LOGIN":"true"}):
            solo = self.client.post("/api/demo/login?profile=solo").json()
            family = self.client.post("/api/demo/login?profile=family").json()
            self.assertNotEqual(solo["user_id"], family["user_id"])
            data = self.client.get("/api/preferences", headers={"Authorization":"Bearer "+family["token"]}).json()
            self.assertEqual(data["tripType"],"משפחתי")

    def test_demo_isolation(self):
        with patch.dict(os.environ, {"ENABLE_DEMO_LOGIN":"false"}):
            self.assertEqual(self.client.post("/api/demo/login").status_code, 404)
        with patch.dict(os.environ, {"ENABLE_DEMO_LOGIN":"true"}):
            tokens = [self.client.post("/api/demo/login").json()["token"] for _ in range(2)]
            headers = [{"Authorization": "Bearer " + t} for t in tokens]
            self.assertEqual(self.client.put("/api/preferences", headers=headers[0], json={"difficulty":"קשה"}).status_code, 200)
            self.assertEqual(self.client.get("/api/preferences", headers=headers[1]).json()["difficulty"], "בינוני")
            self.assertEqual(self.preferences_rows, [])


    def test_integrated_planner_auth_and_preferences(self):
        path = "/api/trips/plan"
        payload = {"destination": "Jerusalem", "duration_value": 1}
        self.assertEqual(self.client.post(path, json=payload).status_code, 401)
        auth = self.login()
        self.client.put("/api/preferences", headers=auth, json={"tripType": "משפחתי", "difficulty": "קל"})
        with patch.object(main, "GEMINI_API_KEY", None):
            self.assertEqual(self.client.post(path, headers=auth, json=payload).status_code, 503)
            self.assertEqual(self.client.post(path, headers=auth, json={**payload, "use_profile_preferences": False, "preferences": {"trip_type": "זוגי"}}).status_code, 503)
        self.assertEqual(self.client.get("/api/preferences", headers=auth).json()["tripType"], "משפחתי")
        self.client.post("/api/logout", headers=auth)
        self.assertEqual(self.client.post(path, headers=auth, json=payload).status_code, 401)


if __name__ == "__main__":
    unittest.main()
