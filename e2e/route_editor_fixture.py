"""Isolated browser fixture. Never connects to real Supabase or Gemini."""
import sys
import json
from pathlib import Path
from types import SimpleNamespace

import bcrypt
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server" / "tests"))
from test_auth_preferences import main
from test_route_editor import FakeDB, station

db = FakeDB()
password = bcrypt.hashpw(b"testpass123", bcrypt.gensalt()).decode()
db.tables["users"] = [
    {"id": i, "email": email, "full_name": name, "password_hash": password}
    for i, email, name in [(1, "one@example.com", "Test One"), (2, "two@example.com", "Test Two")]
]
main.supabase = db
stops = [station("תחנה א", 31.77, 35.20), station("תחנה ב", 31.78, 35.21, 2),
         station("תחנה ג", 31.79, 35.22, 3, 2)]
nearby = [station("חלופה א", 31.771, 35.201, interests=["היסטוריה"], difficulty="קל"),
          station("חלופה ב", 31.772, 35.202, interests=["היסטוריה"], difficulty="קל")]
main.FALLBACK_DESTINATIONS = {"ירושלים": {"keywords": ["ירושלים"], "stops": nearby}}
main.genai = SimpleNamespace(Client=lambda **kwargs: SimpleNamespace(models=SimpleNamespace(
    generate_content=lambda **kwargs: SimpleNamespace(text=json.dumps({"stops": stops})))))
main.types = SimpleNamespace(GenerateContentConfig=lambda **kwargs: kwargs)
main.GEMINI_API_KEY = "test-only"

if __name__ == "__main__":
    uvicorn.run(main.app, host="127.0.0.1", port=8000)
