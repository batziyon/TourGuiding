import json
from datetime import datetime, timedelta
from typing import List, Optional
from fastapi import status
try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None
import secrets
import time
from threading import Lock
import os
import re
import bcrypt
from typing import Literal, get_args

from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ValidationError
from supabase import create_client, Client
from dotenv import load_dotenv

# טעינת משתני סביבה
load_dotenv()

app = FastAPI()

# הרשאת תקשורת עם React
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# התחברות ל-Supabase
supabase_url = os.getenv("SUPABASE_URL")
supabase_key = os.getenv("SUPABASE_KEY")

supabase: Client = create_client(supabase_url, supabase_key)


# מבנה הנתונים להרשמה
class RegisterCredentials(BaseModel):
    full_name: str
    email: str
    password: str


# מבנה הנתונים לכניסה
class UserCredentials(BaseModel):
    email: str
    password: str


# בדיקת תקינות אימייל
def validate_email(email: str):
    pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

    if not re.match(pattern, email):
        raise HTTPException(
            status_code=400,
            detail="כתובת האימייל אינה תקינה"
        )


# --- הרשמת משתמש חדש ---
@app.post("/api/register")
def register(credentials: RegisterCredentials):

    full_name = credentials.full_name.strip()
    email = credentials.email.strip().lower()
    password = credentials.password

    # בדיקת שם מלא
    if not full_name:
        raise HTTPException(
            status_code=400,
            detail="נא להזין שם מלא"
        )

    # בדיקת אימייל
    validate_email(email)

    # בדיקת סיסמה
    if len(password) < 8 or len(password.encode("utf-8")) > 72:
        raise HTTPException(
            status_code=400,
            detail="הסיסמה חייבת להכיל לפחות 8 תווים ועד 72 בתים"
        )

    # בדיקה אם האימייל כבר קיים
    existing = (
        supabase.table("users")
        .select("id")
        .eq("email", email)
        .execute()
    )

    if existing.data:
        raise HTTPException(
            status_code=400,
            detail="האימייל כבר רשום במערכת"
        )

    # יצירת Hash לסיסמה
    password_hash = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    # שמירת המשתמש בבסיס הנתונים
    result = supabase.table("users").insert({
        "full_name": full_name,
        "email": email,
        "password_hash": password_hash
    }).execute()

    return {
        "message": "ההרשמה הושלמה בהצלחה!",
        "user_id": result.data[0]["id"]
    }


# --- כניסת משתמש ---
sessions = {}
sessions_lock = Lock()
SESSION_DURATION = 60 * 60 * 8




@app.post("/api/login")
def login(credentials: UserCredentials):


    email = credentials.email.strip().lower()
    password = credentials.password


    validate_email(email)


    if not password or len(password.encode("utf-8")) > 72:
        raise HTTPException(
            status_code=401,
            detail="מייל או סיסמה שגויים"
        )


    result = (
        supabase.table("users")
        .select("id, full_name, email, password_hash, created_at")
        .eq("email", email)
        .execute()
    )


    if not result.data:
        raise HTTPException(
            status_code=401,
            detail="מייל או סיסמה שגויים"
        )


    user = result.data[0]


    try:
        password_matches = bcrypt.checkpw(
            password.encode("utf-8"),
            user["password_hash"].encode("utf-8")
        )
    except (ValueError, TypeError, AttributeError, KeyError):
        password_matches = False


    if not password_matches:
        raise HTTPException(
            status_code=401,
            detail="מייל או סיסמה שגויים"
        )


    return create_session(user)


class Preferences(BaseModel):
    interests: list[Literal["טבע ונופים", "היסטוריה", "תרבות", "אוכל", "אטרקציות", "קניות", "ארכיאולוגיה", "נקודות תצפית", "משפחות וילדים", "חיי לילה וברים"]] = Field(default_factory=list, max_length=5)
    tripType: Literal["עצמאי", "זוגי", "משפחתי", "קבוצתי"] = "עצמאי"
    difficulty: Literal["קל", "בינוני", "קשה"] = "בינוני"
    transport: Literal["רכב", "תחבורה ציבורית", "הליכה", "אופניים"] = "רכב"
    pace: Literal["רגוע", "בינוני", "אינטנסיבי"] = "בינוני"
    budget: Literal["נמוך", "בינוני", "גבוה"] = "בינוני"
    notes: str = Field(default="", max_length=1000)
    accessibility: Literal["ללא דרישות מיוחדות", "נגישות לכיסאות גלגלים", "מסלולים קלים"] = "ללא דרישות מיוחדות"


def create_session(user, demo=False):
    token = secrets.token_urlsafe(32)
    now = time.monotonic()
    with sessions_lock:
        for key in list(sessions):
            if sessions[key]["expires_at"] <= now:
                sessions.pop(key, None)
        sessions[token] = {
            "user_id": user["id"], "fullName": (user.get("full_name") or user["email"]),
            "email": user["email"], "demo": demo, "createdAt": user.get("created_at"),
            "expires_at": now + SESSION_DURATION,
            "preferences": Preferences().model_dump() if demo else None,
        }
    return {"user_id": user["id"], "fullName": (user.get("full_name") or user["email"]),
            "email": user["email"], "token": token, "demo": demo, "createdAt": user.get("created_at")}


def authenticated(authorization: str = Header(default="")):
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "יש להתחבר מחדש")
    with sessions_lock:
        session = sessions.get(token)
        if not session or session["expires_at"] <= time.monotonic():
            sessions.pop(token, None)
            raise HTTPException(401, "יש להתחבר מחדש")
        return token, session


@app.get("/api/me")
def me(auth=Depends(authenticated)):
    _, session = auth
    return {key: session[key] for key in ("user_id", "fullName", "email", "demo", "createdAt")}


@app.post("/api/logout")
def logout(auth=Depends(authenticated)):
    token, _ = auth
    with sessions_lock:
        sessions.pop(token, None)
    return {"message": "התנתקת בהצלחה"}


def demo_enabled():
    return os.getenv("ENABLE_DEMO_LOGIN", "").lower() == "true"


@app.get("/api/demo/status")
def demo_status():
    return {"enabled": demo_enabled()}


@app.post("/api/demo/login")
def demo_login(profile: Literal["solo", "family"] = "solo"):
    if not demo_enabled():
        raise HTTPException(404, "חשבון הדגמה אינו זמין")
    # Each visitor gets an isolated, temporary demo; no real user data.
    name = "משפחה עם ילדים" if profile == "family" else "מטייל עצמאי"
    result = create_session({"id": "demo-" + secrets.token_hex(16),
                             "full_name": name, "email": ""}, demo=True)
    if profile == "family":
        with sessions_lock:
            sessions[result["token"]]["preferences"] = Preferences(
                tripType="משפחתי", interests=["משפחות וילדים", "טבע ונופים"], difficulty="קל").model_dump()
    return result


def load_preferences(session):
    if session["demo"]:
        return Preferences.model_validate(session["preferences"])
    result = (supabase.table("user_preferences")
              .select("interests,trip_type,difficulty,transport,pace,budget,accessibility,notes")
              .eq("user_id", session["user_id"]).execute())
    if not result.data:
        return Preferences()
    data = dict(result.data[0])
    data["tripType"] = data.pop("trip_type", "עצמאי")
    data = {key: value for key, value in data.items() if value is not None}
    try:
        return Preferences.model_validate(data)
    except ValidationError:
        # Older onboarding accepted arbitrary strings. Make legacy rows readable
        # without changing the database or weakening validation of new writes.
        defaults = Preferences().model_dump()
        cleaned = dict(data)
        allowed_interests = set(get_args(get_args(Preferences.model_fields["interests"].annotation)[0]))
        raw_interests = data.get("interests", [])
        cleaned["interests"] = list(dict.fromkeys(
            value for value in raw_interests
            if isinstance(value, str) and value in allowed_interests
        ))[:5] if isinstance(raw_interests, list) else []
        for field in ("tripType", "difficulty", "transport", "pace", "budget", "accessibility"):
            allowed = get_args(Preferences.model_fields[field].annotation)
            value = data.get(field, defaults[field])
            if isinstance(value, str):
                value = value.strip()
            cleaned[field] = value if value in allowed else defaults[field]
        notes = data.get("notes", "")
        cleaned["notes"] = notes[:1000] if isinstance(notes, str) else ""
        return Preferences.model_validate(cleaned)


def store_preferences(preferences, auth):
    token, session = auth
    data = preferences.model_dump()
    if session["demo"]:
        with sessions_lock:
            if token not in sessions:
                raise HTTPException(401, "יש להתחבר מחדש")
            sessions[token]["preferences"] = data
    else:
        row = dict(data)
        row["trip_type"] = row.pop("tripType")
        row["user_id"] = session["user_id"]
        result = supabase.table("user_preferences").upsert(row, on_conflict="user_id").execute()
        if not result.data:
            raise HTTPException(500, "לא ניתן לשמור העדפות")
    return data


@app.get("/api/preferences", response_model=Preferences)
@app.get("/api/users/me/preferences", response_model=Preferences)
def get_preferences(auth=Depends(authenticated)):
    _, session = auth
    return load_preferences(session)


@app.put("/api/preferences", response_model=Preferences)
def put_preferences(preferences: Preferences, auth=Depends(authenticated)):
    return store_preferences(preferences, auth)


@app.put("/api/users/me/preferences")
def put_shared_preferences(preferences: Preferences, auth=Depends(authenticated)):
    """Compatibility with onboarding and temporary-trip branches.
    Preserve fields omitted by their five-field preference form.
    """
    _, session = auth
    data = load_preferences(session).model_dump()
    data.update(preferences.model_dump(exclude_unset=True))
    combined = Preferences.model_validate(data)
    if not combined.interests:
        raise HTTPException(400, "יש לבחור לפחות תחום עניין אחד")
    saved = store_preferences(combined, auth)
    return {"status": "saved", "data": [saved]}


# בדיקת תקינות השרת
@app.get("/api/health")
def health_check():
    return {"status": "ok"}


@app.get("/api/hello/{name}")
def hello(name: str):
    return {"message": "hello", "name": name}

GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
PHONE_REGEX = re.compile(r'^[0-9+\-\s()]{7,20}$')
class ProfileResponse(BaseModel):
    full_name: str
    email: str
    city: Optional[str] = ""
    phone: Optional[str] = ""


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=255)
    email: str = Field(..., min_length=5, max_length=255)
    city: Optional[str] = Field(default="", max_length=255)
    phone: Optional[str] = Field(default="", max_length=30)


class TripPreferencesInput(BaseModel):
    interests: List[str] = Field(default_factory=list)
    trip_type: str = "עצמאי"
    difficulty: str = "בינוני"
    transport: str = "רכב"
    pace: Optional[str] = "בינוני"
    budget: Optional[str] = "בינוני"
    accessibility: Optional[str] = "ללא דרישות מיוחדות"
    notes: Optional[str] = ""


class TripPlanRequest(BaseModel):
    destination: str = Field(..., min_length=2, max_length=150)
    duration_value: int = Field(..., ge=1, le=30)
    duration_unit: Literal["hours", "days"] = "days"
    start_time: Optional[str] = "09:00"
    use_profile_preferences: bool = True
    preferences: Optional[TripPreferencesInput] = None


class PlannedStop(BaseModel):
    order: int
    day: int
    name: str
    description: str
    location_name: str
    lat: float
    lng: float
    estimated_arrival: str
    duration_minutes: int
    category: Optional[str] = ""


class TripPlanResponse(BaseModel):
    destination: str
    duration_value: int
    duration_unit: str
    transport: str
    availability_warning: Optional[str] = None
    stops: List[PlannedStop]


def validate_profile_data(payload: ProfileUpdateRequest) -> dict:
    full_name = payload.full_name.strip()
    email = payload.email.strip().lower()
    city = (payload.city or "").strip()
    phone = (payload.phone or "").strip()

    if len(full_name) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="השם המלא חייב להכיל לפחות 2 תווים.",
        )

    validate_email(email)

    if city and len(city) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="שם העיר חייב להכיל לפחות 2 תווים.",
        )

    if phone and not PHONE_REGEX.match(phone):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="מספר הטלפון אינו תקין (יש להזין 7-20 תווים, ספרות וסימנים מותרים בלבד).",
        )

    return {
        "full_name": full_name,
        "email": email,
        "city": city,
        "phone": phone,
    }


def _estimate_travel_minutes(transport: str) -> int:
    mapping = {
        "הליכה": 20,
        "תחבורה ציבורית": 25,
        "אופניים": 15,
        "רכב": 15,
    }
    return mapping.get(transport, 20)


def _post_process_and_validate_stops(
    raw_stops: list,
    duration_value: int,
    duration_unit: str,
    start_time_str: str,
    transport: str,
) -> tuple[List[PlannedStop], Optional[str]]:
    seen_names = set()
    cleaned_stops: List[PlannedStop] = []

    try:
        start_hour, start_minute = map(int, (start_time_str or "09:00").split(":"))
    except Exception:
        start_hour, start_minute = 9, 0

    travel_gap = _estimate_travel_minutes(transport)
    current_day = 1
    current_dt = datetime(2026, 1, 1, start_hour, start_minute)

    for item in raw_stops:
        name = str(item.get("name", "")).strip()
        if not name:
            continue
        norm_name = name.lower()
        if norm_name in seen_names:
            continue
        seen_names.add(norm_name)

        try:
            lat = float(item.get("lat"))
            lng = float(item.get("lng"))
            if not (-90 <= lat <= 90 and -180 <= lng <= 180):
                continue
        except (TypeError, ValueError):
            continue

        day = int(item.get("day") or 1)
        if duration_unit == "hours":
            day = 1
        else:
            day = max(1, min(day, duration_value))

        if day > current_day:
            current_day = day
            current_dt = datetime(2026, 1, 1, start_hour, start_minute)

        visit_duration = int(item.get("duration_minutes") or 60)
        visit_duration = max(20, min(visit_duration, 240))

        order_num = len(cleaned_stops) + 1
        if order_num > 1 and day == current_day:
            current_dt += timedelta(minutes=travel_gap)

        cleaned_stops.append(
            PlannedStop(
                order=order_num,
                day=day,
                name=name,
                description=str(item.get("description", "")).strip(),
                location_name=str(item.get("location_name", name)).strip(),
                lat=round(lat, 6),
                lng=round(lng, 6),
                estimated_arrival=current_dt.strftime("%H:%M"),
                duration_minutes=visit_duration,
                category=str(item.get("category", "")).strip(),
            )
        )
        current_dt += timedelta(minutes=visit_duration)

    warning = None
    if len(cleaned_stops) < 3:
        warning = (
            f"נמצאו רק {len(cleaned_stops)} תחנות מתאימות העונות על ההעדפות והמגבלות ליעד זה. "
            "ניתן להרחיב את תחומי העניין או לשנות את סוג הטיול כדי לקבל תחנות נוספות."
        )

    return cleaned_stops, warning



def real_user_id(auth=Depends(authenticated)):
    if auth[1]['demo']:
        raise HTTPException(403, 'לא ניתן לערוך פרטים אישיים בחשבון הדגמה')
    return auth[1]['user_id']

@app.get("/api/profile", response_model=ProfileResponse)
def get_my_profile(current_user_id: int = Depends(real_user_id)):
    try:
        result = (
            supabase.table("users")
            .select("full_name, email, city, phone")  # לא שולפים password_hash
            .eq("id", current_user_id)
            .single()
            .execute()
        )
        data = result.data
        if not data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="לא נמצא פרופיל עבור המשתמש המחובר.",
            )

        return ProfileResponse(
            full_name=data.get("full_name") or "",
            email=data.get("email") or "",
            city=data.get("city") or "",
            phone=data.get("phone") or "",
        )
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="אירעה שגיאה בטעינת פרטי הפרופיל. נסו שוב.",
        )


# ---------------------------------------------------------
# PATCH /api/profile - עדכון פרטי הפרופיל של המשתמש המחובר (US 13)
# ---------------------------------------------------------
@app.patch("/api/profile", response_model=ProfileResponse)
def update_my_profile(
    payload: ProfileUpdateRequest,
    current_user_id: int = Depends(real_user_id),
):
    cleaned = validate_profile_data(payload)

    # בדיקת כפילות אימייל מול משתמשים אחרים
    existing_email_res = (
        supabase.table("users")
        .select("id")
        .eq("email", cleaned["email"])
        .neq("id", current_user_id)
        .execute()
    )
    if existing_email_res.data:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail='כתובת הדוא"ל שהוזנה כבר רשומה למשתמש אחר במערכת.',
        )

    # עדכון השדות המותרים בלבד בטבלת users
    try:
        update_res = (
            supabase.table("users")
            .update(cleaned)
            .eq("id", current_user_id)
            .execute()
        )
        if not update_res.data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="לא ניתן לשמור את השינויים כרגע.",
            )

        updated = update_res.data[0]
        with sessions_lock:
            for session in sessions.values():
                if session['user_id'] == current_user_id:
                    session['fullName'] = updated.get('full_name') or ''
                    session['email'] = updated.get('email') or ''
        return ProfileResponse(
            full_name=updated.get("full_name") or "",
            email=updated.get("email") or "",
            city=updated.get("city") or "",
            phone=updated.get("phone") or "",
        )
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="אירעה שגיאה בשמירת פרטי הפרופיל. נסו שוב.",
        )



@app.post("/api/trips/plan", response_model=TripPlanResponse)
def plan_trip_with_ai(
    payload: TripPlanRequest,
    auth=Depends(authenticated),
):
    destination = payload.destination.strip()
    if len(destination) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="נא להזין יעד תקין לטיול.",
        )

    if payload.use_profile_preferences or payload.preferences is None:
        data = load_preferences(auth[1]).model_dump()
        data['trip_type'] = data.pop('tripType')
        prefs = TripPreferencesInput(**data)
    else:
        prefs = payload.preferences

    if not genai or not GEMINI_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="שירות ה-AI אינו זמין כרגע (חסר מפתח GEMINI_API_KEY בשרת).",
        )

    duration_label = (
        f"{payload.duration_value} שעות"
        if payload.duration_unit == "hours"
        else f"{payload.duration_value} ימים"
    )
    interests_text = ", ".join(prefs.interests) if prefs.interests else "כללי"

    prompt = f"""
אתה מתכנן טיולים מקצועי. צור מסלול טיול מובנה בעברית בהתאם לנתונים הבאים:
- יעד: {destination}
- משך הטיול: {duration_label}
- שעת התחלה מועדפת: {payload.start_time or "09:00"}
- תחומי עניין: {interests_text}
- סוג הטיול: {prefs.trip_type}
- רמת קושי: {prefs.difficulty}
- אמצעי תחבורה: {prefs.transport}
- קצב ותקציב: {prefs.pace}, {prefs.budget}
- נגישות והערות: {prefs.accessibility} {prefs.notes}

דרישות חובה:
1. החזר לפחות 3 תחנות אמיתיות ומתאימות ליעד (אם קיימות מספיק אפשרויות).
2. אל תחזיר תחנות כפולות.
3. לכל תחנה חובה לספק קואורדינטות גיאוגרפיות אמיתיות ומדויקות (lat, lng) להצגה על גבי מפה.
4. סדר את התחנות בסדר גיאוגרפי והגיוני לביקור.

החזר JSON בלבד במבנה הבא (ללא טקסט מסביב):
{{
  "stops": [
    {{
      "day": 1,
      "name": "שם התחנה",
      "description": "תיאור קצר של הפעילות",
      "location_name": "כתובת או אזור",
      "lat": 31.7767,
      "lng": 35.2345,
      "duration_minutes": 60,
      "category": "תרבות / טבע / אוכל"
    }}
  ]
}}
"""

    raw_stops = None
    for attempt in range(3):  # עד 3 ניסיונות אוטומטיים
        try:
            client = genai.Client(api_key=GEMINI_API_KEY)
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.4,
                ),
            )
            raw_text = (response.text or "").strip()
            if raw_text.startswith("```"):
                raw_text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text).strip()
            parsed = json.loads(raw_text)
            raw_stops = parsed.get("stops", [])
            break
        except Exception as e:
            print(f"GEMINI ATTEMPT {attempt + 1} ERROR: {e}")
            if attempt < 2:
                time.sleep(1.0 * (attempt + 1))
            if attempt < 2:
                time.sleep(0.5)

    if raw_stops is None:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="אירעה שגיאה בתקשורת עם מודל ה-AI ביצירת המסלול. אנא נסו שוב.",
        )

    stops, warning = _post_process_and_validate_stops(
        raw_stops=raw_stops,
        duration_value=payload.duration_value,
        duration_unit=payload.duration_unit,
        start_time_str=payload.start_time or "09:00",
        transport=prefs.transport,
    )

    return TripPlanResponse(
        destination=destination,
        duration_value=payload.duration_value,
        duration_unit=payload.duration_unit,
        transport=prefs.transport,
        availability_warning=warning,
        stops=stops,
    )
    

# ---------------------------------------------------------
# בדיקת תקינות השרת
# ---------------------------------------------------------
