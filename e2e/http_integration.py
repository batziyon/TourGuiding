"""Integration runner against the isolated HTTP server, not a live DB."""
import unittest
import httpx

class Integration(unittest.TestCase):
    def setUp(self):
        self.client = httpx.Client(base_url="http://127.0.0.1:8000", timeout=15, trust_env=False)
    def tearDown(self):
        self.client.close()
    def login(self, email="one@example.com", password="testpass123"):
        return self.client.post("/api/login", json={"email": email, "password": password})
    def headers(self, email="one@example.com"):
        r = self.login(email)
        self.assertEqual(r.status_code, 200)
        return {"Authorization": "Bearer " + r.json()["token"]}
    def prefs(self, h):
        r = self.client.get("/api/preferences", headers=h)
        self.assertEqual(r.status_code, 200)
        return r.json()
    def update(self, h, **kwargs):
        r = self.client.put("/api/preferences", headers=h, json={**self.prefs(h), **kwargs})
        self.assertEqual(r.status_code, 200)
        return r.json()
    def test_E01_valid_identity(self):
        h = self.headers()
        r = self.client.get("/api/me", headers=h)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["fullName"], "Test One")
        self.assertNotIn("password_hash", r.json())
    def test_E02_wrong_password(self):
        self.assertEqual(self.login(password="wrong").status_code, 401)
    def test_E03_empty_fields(self):
        self.assertEqual(self.login(email="").status_code, 400)
        self.assertEqual(self.login(password="").status_code, 401)
    def test_E04_malformed_email(self):
        self.assertEqual(self.login(email="invalid").status_code, 400)
    def test_E05_protection_logout(self):
        self.assertEqual(self.client.get("/api/preferences").status_code, 401)
        h = self.headers()
        self.assertEqual(self.client.post("/api/logout", headers=h).status_code, 200)
        self.assertEqual(self.client.get("/api/me", headers=h).status_code, 401)
    def test_E06_demo_isolation(self):
        a = self.client.post("/api/demo/login?profile=family")
        b = self.client.post("/api/demo/login?profile=solo")
        self.assertEqual(a.status_code, 200)
        self.assertEqual(b.status_code, 200)
        self.assertNotEqual(a.json()["user_id"], b.json()["user_id"])
        h = {"Authorization": "Bearer " + a.json()["token"]}
        self.assertEqual(self.prefs(h)["tripType"], "משפחתי")
    def test_E07_save_then_load(self):
        h = self.headers()
        result = self.update(h, transport="תחבורה ציבורית", notes="Fixture museums")
        self.assertEqual(self.prefs(h), result)
    def test_E08_relogin_isolation(self):
        h = self.headers()
        other = self.prefs(self.headers("two@example.com"))
        saved = self.update(h, transport="הליכה")
        self.assertEqual(self.client.post("/api/logout", headers=h).status_code, 200)
        self.assertEqual(self.prefs(self.headers()), saved)
        self.assertEqual(self.prefs(self.headers("two@example.com")), other)
    def test_E09_limit_interests(self):
        h = self.headers()
        before = self.prefs(h)
        response = self.client.put("/api/preferences", headers=h, json={**before, "interests": ["היסטוריה", "אוכל", "תרבות", "קניות", "אטרקציות", "ארכיאולוגיה"]})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.prefs(h), before)
    def test_E10_trip_defaults_and_temporary(self):
        h = self.headers()
        saved = self.update(h, transport="תחבורה ציבורית")
        payload = {"destination": "Jerusalem", "duration_value": 1}
        default = self.client.post("/api/trips/plan", headers=h, json=payload)
        self.assertEqual(default.status_code, 200)
        self.assertEqual(default.json()["transport"], "תחבורה ציבורית")
        self.assertEqual(len(default.json()["stops"]), 3)
        temp = self.client.post("/api/trips/plan", headers=h, json={**payload, "use_profile_preferences": False, "preferences": {**saved, "trip_type": saved["tripType"], "transport": "הליכה"}})
        self.assertEqual(temp.status_code, 200)
        self.assertEqual(temp.json()["transport"], "הליכה")
        self.assertEqual(self.prefs(h), saved)

if __name__ == "__main__":
    unittest.main(verbosity=2)
