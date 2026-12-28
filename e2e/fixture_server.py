"""Test-only backend: actual FastAPI endpoints, isolated fake DB and deterministic Gemini."""
import os
import sys
import json
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server" / "tests"))
os.environ["ENABLE_DEMO_LOGIN"] = "true"
from test_auth_preferences import main, FakeTable
import bcrypt
import uvicorn

password = bcrypt.hashpw(b"testpass123", bcrypt.gensalt()).decode()
tables = {
    "users": [
        {"id": 1, "email": "one@example.com", "full_name": "Test One", "password_hash": password},
        {"id": 2, "email": "two@example.com", "full_name": "Test Two", "password_hash": password},
    ],
    "user_preferences": [],
}
main.supabase = SimpleNamespace(table=lambda name: FakeTable(tables[name]))
stops = [{"name": f"Fixture stop {i}", "lat": 31.7 + i / 100, "lng": 35.2,
          "duration_minutes": 30, "day": 1} for i in range(1, 4)]
main.genai = SimpleNamespace(Client=lambda **kwargs: SimpleNamespace(models=SimpleNamespace(
    generate_content=lambda **kwargs: SimpleNamespace(text=json.dumps({"stops": stops})))))
main.types = SimpleNamespace(GenerateContentConfig=lambda **kwargs: kwargs)
main.GEMINI_API_KEY = "test-only"
if __name__ == "__main__":
    uvicorn.run(main.app, host="127.0.0.1", port=8000)
