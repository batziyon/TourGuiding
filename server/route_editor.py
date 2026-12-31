"""US35/US41: nearby suggestions and private, versioned trip editing."""
import json
import logging
import math
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_STOPS = 200
TRANSPORT_SPEED = {"הליכה": (4.5, 0), "אופניים": (15, 2), "רכב": (30, 5), "תחבורה ציבורית": (18, 8)}


class Stop(BaseModel):
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=3000)
    location_name: str = Field(default="", max_length=300)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    duration_minutes: int = Field(default=60, ge=1, le=480)
    category: str | None = Field(default="", max_length=200)
    day: int = Field(default=1, ge=1, le=30)
    order: int = Field(default=1, ge=1, le=MAX_STOPS)
    estimated_arrival: str = ""
    travel_minutes: int = Field(default=0, ge=0)

    @field_validator("name")
    @classmethod
    def nonempty_name(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("שם התחנה חסר")
        return value


class TripPrefs(BaseModel):
    interests: list[str] = Field(default_factory=list, max_length=15)
    trip_type: str = Field(default="עצמאי", max_length=80)
    difficulty: str = Field(default="בינוני", max_length=80)
    transport: str = Field(default="רכב", max_length=80)
    pace: str | None = Field(default="בינוני", max_length=80)
    budget: str | None = Field(default="בינוני", max_length=80)
    accessibility: str | None = Field(default="ללא דרישות מיוחדות", max_length=80)
    notes: str | None = Field(default="", max_length=1000)


class AlternativesRequest(BaseModel):
    destination: str = Field(min_length=2, max_length=150)
    origin: Stop
    stops: list[Stop] = Field(min_length=1, max_length=MAX_STOPS)
    preferences: TripPrefs = Field(default_factory=TripPrefs)


class RouteSaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    trip_id: int | None = Field(default=None, gt=0)
    revision: int = Field(default=0, ge=0)
    destination: str = Field(min_length=2, max_length=150)
    duration_value: int = Field(ge=1, le=30)
    duration_unit: Literal["days", "hours"]
    transport: str = Field(min_length=1, max_length=80)
    start_time: str = Field(default="09:00", pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    preferences: TripPrefs = Field(default_factory=TripPrefs)
    is_fallback: bool = False
    stops: list[Stop] = Field(min_length=1, max_length=MAX_STOPS)


def distance_km(a, b):
    p1, p2 = math.radians(a.lat), math.radians(b.lat)
    dp = p2 - p1
    dl = math.radians(b.lng - a.lng)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(min(1, max(0, h))))


def transfer_minutes(a, b, transport):
    speed, padding = TRANSPORT_SPEED.get(transport, (5, 0))
    return max(1, math.ceil(distance_km(a, b) / speed * 60 * 1.25 + padding))


def name_key(name):
    return " ".join(name.casefold().split())


def duplicate(a, b):
    return name_key(a.name) == name_key(b.name) or distance_km(a, b) < 0.05


def schedule(stops, start_time, transport, duration_value, duration_unit):
    """Stable order within each day; distances and times are estimates, not navigation."""
    start = int(start_time[:2]) * 60 + int(start_time[3:])
    ordered = sorted(stops, key=lambda s: s.day)
    seen = set()
    result = []
    previous = None
    minutes = start
    warnings = []
    for index, stop in enumerate(ordered):
        day = stop.day
        if day > (1 if duration_unit == "hours" else duration_value):
            raise HTTPException(422, "יום התחנה מחוץ למשך הטיול.")
        key = name_key(stop.name)
        if key in seen:
            raise HTTPException(422, "לא ניתן להוסיף תחנה כפולה למסלול.")
        seen.add(key)
        if previous is None or previous.day != day:
            minutes = start
            travel = 0
        else:
            travel = transfer_minutes(previous, stop, transport)
            minutes += travel
        if minutes + stop.duration_minutes > 1440:
            raise HTTPException(422, "המסלול חורג מסוף היום. יש להעביר או להסיר תחנה.")
        if duration_unit == "hours" and minutes + stop.duration_minutes > start + duration_value * 60:
            warnings = ["המסלול המעודכן חורג ממשך הטיול שנבחר."]
        result.append(stop.model_copy(update={
            "order": index + 1,
            "estimated_arrival": f"{minutes // 60:02d}:{minutes % 60:02d}",
            "travel_minutes": travel,
        }).model_dump())
        minutes += stop.duration_minutes
        previous = stop
    return result, warnings


# Broad labels in the planner and detailed labels in the profile refer to the same categories.
ALIASES = {
    "טבע ונופים": ("טבע", "נוף", "גנים", "פארק", "תצפית"),
    "טבע ונוף": ("טבע", "נוף", "גנים", "פארק", "תצפית"),
    "היסטוריה ותרבות": ("היסטוריה", "תרבות", "מוזיאון", "ארכיאולוגיה"),
    "אמנות ומוזיאונים": ("אמנות", "מוזיאון", "תרבות"),
    "אוכל ומסעדות": ("אוכל", "מסעדה", "שוק"),
    "אטרקציות למשפחות": ("משפחות", "ילדים", "אטרקציות"),
    "משפחות וילדים": ("משפחות", "ילדים", "אטרקציות"),
    "נקודות תצפית": ("תצפית", "נוף"),
}


def preference_match(raw, preferences):
    if not preferences.interests:
        return True
    text = " ".join([str(raw.get("category", "")), *map(str, raw.get("interests") or [])]).casefold()
    return any(any(word.casefold() in text for word in ALIASES.get(interest, (interest,)))
               for interest in preferences.interests)


def filter_candidates(raw_stops, request, source):
    max_km = 3 if request.preferences.transport == "הליכה" else 5
    candidates = []
    for raw in raw_stops:
        if not isinstance(raw, dict):
            continue
        try:
            stop = Stop.model_validate({**raw, "day": request.origin.day, "order": 1})
        except ValueError:
            continue
        km = distance_km(request.origin, stop)
        if km > max_km or duplicate(request.origin, stop):
            continue
        if any(duplicate(existing, stop) for existing in request.stops):
            continue
        if not preference_match(raw, request.preferences):
            continue
        if request.preferences.difficulty == "קל" and raw.get("difficulty") != "קל":
            continue
        accessibility = request.preferences.accessibility
        if accessibility and accessibility != "ללא דרישות מיוחדות" and accessibility not in (raw.get("accessibility") or []):
            # Do not claim a place meets accessibility requirements without supporting data.
            continue
        if any(duplicate(existing[0], stop) for existing in candidates):
            continue
        candidates.append((stop, km, source))
    return candidates


def nearby_suggestions(request, fallback_provider, ai_provider):
    candidates = []
    try:
        candidates.extend(filter_candidates(fallback_provider(request.destination), request, "local"))
    except HTTPException as err:
        if err.status_code != 404:
            raise
    ai_failed = False
    if not candidates:
        try:
            candidates.extend(filter_candidates(ai_provider(request), request, "ai"))
        except Exception as err:
            logging.info("Nearby AI unavailable: %s", type(err).__name__)
            ai_failed = True
    candidates.sort(key=lambda x: x[1])
    items = [{**stop.model_dump(), "distance_km": round(km, 2), "source": source}
             for stop, km, source in candidates[:5]]
    if items:
        message = None
    elif ai_failed:
        message = "לא ניתן לאתר חלופה מתאימה כרגע. אפשר לנסות שוב; המסלול לא השתנה."
    else:
        message = "לא נמצאו תחנות מתאימות בקרבת התחנה ובהתאם להעדפות. המסלול לא השתנה."
    return {"alternatives": items, "message": message}


def gemini_candidates(request, genai, types, api_key):
    if not genai or not api_key:
        raise RuntimeError("AI unavailable")
    context = {"destination": request.destination,
               "origin": request.origin.model_dump(),
               "existing": [s.name for s in request.stops],
               "preferences": request.preferences.model_dump()}
    prompt = (
        "Suggest up to 8 real tourist sites in the same area, within "
        "3 km for walking or 5 km otherwise of the origin, matching the preferences. "
        "Exclude all existing stops. Return JSON only: {stops:[{name,description,"
        "location_name,lat,lng,duration_minutes,category,interests,difficulty,accessibility}]}. "
        "Use Hebrew for display fields and category/interests from preferences. "
        "Do not invent a site or claim verified accessibility; omit uncertain accessibility. "
        "If there are no suitable sites return {stops:[]}. Context: " + json.dumps(context, ensure_ascii=False)
    )
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite", contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2),
    )
    parsed = json.loads(response.text or "{}")
    raw = parsed.get("stops")
    if not isinstance(raw, list):
        raise ValueError("Invalid response")
    return raw[:20]


# Deliberately expose only fields necessary to the current owner's editor.
TRIP_COLUMNS = ("id,destination,duration_value,duration_unit,transport,is_fallback,"
                "stops,start_time,preferences,is_saved,revision,is_public,updated_at,created_at")


def serialize_trip(row):
    return {
        "trip_id": row["id"], "destination": row["destination"],
        "duration_value": row["duration_value"], "duration_unit": row["duration_unit"],
        "transport": row["transport"], "is_fallback": row.get("is_fallback", False),
        "stops": row.get("stops") or [], "start_time": row.get("start_time") or "09:00",
        "preferences": row.get("preferences") or {}, "is_saved": row.get("is_saved", False),
        "revision": row.get("revision", 0), "is_public": row.get("is_public", False),
        "updated_at": row.get("updated_at"), "created_at": row.get("created_at"),
    }


def create_route_editor_router(authenticated, get_db, fallback_provider, ai_provider):
    router = APIRouter(prefix="/api/trips", tags=["route-editor"])

    def owner(auth=Depends(authenticated)):
        if auth[1].get("demo"):
            raise HTTPException(403, "שמירה בחשבון אישי זמינה רק למשתמשים רשומים.")
        return int(auth[1]["user_id"])

    @router.post("/alternatives")
    def alternatives(payload: AlternativesRequest, auth=Depends(authenticated)):
        return nearby_suggestions(payload, fallback_provider, ai_provider)

    @router.get("/saved")
    def saved_trips(user_id=Depends(owner)):
        try:
            rows = get_db().table("trips").select(TRIP_COLUMNS).eq("user_id", user_id).eq(
                "is_saved", True).order("updated_at", desc=True).execute().data
            return {"trips": [serialize_trip(row) for row in rows or []]}
        except Exception:
            logging.exception("Could not load saved trips")
            raise HTTPException(503, "לא ניתן לטעון את המסלולים השמורים כרגע. נסו שוב.")

    @router.get("/saved/{trip_id}")
    def saved_trip(trip_id: int, user_id=Depends(owner)):
        try:
            rows = get_db().table("trips").select(TRIP_COLUMNS).eq("id", trip_id).eq(
                "user_id", user_id).eq("is_saved", True).execute().data
        except Exception:
            logging.exception("Could not load saved trip")
            raise HTTPException(503, "לא ניתן לטעון את המסלול כרגע.")
        if not rows:
            raise HTTPException(404, "המסלול לא נמצא בחשבון שלך.")
        return serialize_trip(rows[0])

    @router.post("/save")
    def save_trip(payload: RouteSaveRequest, user_id=Depends(owner)):
        stops, warnings = schedule(payload.stops, payload.start_time, payload.transport,
                                   payload.duration_value, payload.duration_unit)
        from datetime import datetime, timezone
        # Keep existing row ID and publication status. A new row is explicitly private.
        values = {"destination": payload.destination.strip(), "duration_value": payload.duration_value,
                  "duration_unit": payload.duration_unit, "transport": payload.transport,
                  "is_fallback": payload.is_fallback, "stops": stops,
                  "start_time": payload.start_time,
                  "preferences": payload.preferences.model_dump(),
                  "trip_type": payload.preferences.trip_type, "difficulty": payload.preferences.difficulty,
                  "is_saved": True, "revision": payload.revision + 1,
                  "updated_at": datetime.now(timezone.utc).isoformat()}
        try:
            db = get_db()
            if payload.trip_id is not None:
                existing = db.table("trips").select("id,destination,revision,user_id").eq(
                    "id", payload.trip_id).eq("user_id", user_id).execute().data
                if not existing:
                    raise HTTPException(404, "המסלול לא נמצא בחשבון שלך.")
                if existing[0]["destination"] != values["destination"]:
                    raise HTTPException(409, "לא ניתן לשנות את יעד המסלול הקיים.")
                if existing[0]["revision"] != payload.revision:
                    raise HTTPException(409, "המסלול השתנה מאז הטעינה. פתחו את הגרסה המעודכנת ונסו שוב.")
                rows = db.table("trips").update(values).eq("id", payload.trip_id).eq(
                    "user_id", user_id).eq("revision", payload.revision).execute().data
                if not rows:
                    raise HTTPException(409, "המסלול השתנה מאז הטעינה. פתחו את הגרסה המעודכנת ונסו שוב.")
            else:
                if payload.revision != 0:
                    raise HTTPException(422, "גרסת מסלול חדש חייבת להתחיל ב-0.")
                rows = db.table("trips").insert({**values, "user_id": user_id, "is_public": False}).execute().data
                if not rows:
                    raise HTTPException(503, "המסלול לא נשמר. הטיוטה נשארה פתוחה.")
            return {**serialize_trip(rows[0]), "warnings": warnings}
        except HTTPException:
            raise
        except Exception:
            logging.exception("Could not save edited trip")
            raise HTTPException(503, "שמירת המסלול נכשלה. הגרסה האחרונה שנשמרה לא שונתה.")

    return router
