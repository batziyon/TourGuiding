"""Isolated US35/41/68/73 fixture; never contacts real Supabase or Gemini."""
from route_editor_fixture import main, db, station
from test_route_editor import Query

# Implement the extra PostgREST filters used by the catalog on the fake query.
original_execute = Query.execute

def ilike(self, key, pattern):
    self.catalog_filters = getattr(self, "catalog_filters", []) + [
        (key, lambda v: pattern.strip("%").casefold() in str(v or "").casefold())]
    return self

def lte(self, key, value):
    self.catalog_filters = getattr(self, "catalog_filters", []) + [
        (key, lambda v: v is not None and v <= value)]
    return self

def execute(self):
    result = original_execute(self)
    for key, fn in getattr(self, "catalog_filters", []):
        result.data = [row for row in result.data if fn(row.get(key))]
    return result

Query.ilike = ilike
Query.lte = lte
Query.execute = execute

for i, (name, duration, unit, difficulty, pub, rating) in enumerate([
    ("ציבורי ארבע שעות", 4, "hours", "קל", True, 5),
    ("ציבורי שש שעות", 6, "hours", "בינוני", True, 3),
    ("ציבורי יום", 1, "days", "מאתגר", True, 4),
    ("ציבורי יומיים", 2, "days", "קל", True, 0),
    ("פרטי סודי", 1, "days", "קל", False, 5),
], start=101):
    db.tables["trips"].append({
        "id": i, "user_id": 1, "title": name, "destination": "ירושלים",
        "duration_value": duration, "duration_unit": unit, "transport": "הליכה",
        "stops": [station("יעד "+name, 31.77, 35.2), station("תחנה שנייה", 31.78, 35.21, 2)],
        "is_public": pub, "trip_type": "משפחתי", "difficulty": difficulty,
        "is_saved": True, "revision": 0, "is_fallback": False,
        "preferences": {"trip_type": "משפחתי", "difficulty": difficulty, "transport": "הליכה"},
        "start_time": "09:00", "created_at": "2026-12-30T00:00:00Z",
        "updated_at": "2026-12-30T00:00:00Z",
    })
    if rating:
        db.tables["trip_reviews"].append({
            "id": i, "trip_id": i, "user_id": 1, "rating": rating,
            "review_text": "ביקורת "+name, "created_at": "2026-12-30T00:00:00Z",
            "updated_at": "2026-12-30T00:00:00Z",
        })

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(main.app, host="127.0.0.1", port=8000)
