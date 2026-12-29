import json
import logging
import os
import re
import time
import uuid as uuidlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import List, Literal, Optional, get_args
from threading import Lock

import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ValidationError
from supabase import Client, create_client

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None

# הגדרת logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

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

try:
    supabase: Client = create_client(supabase_url, supabase_key)
    logging.info("✅ Supabase client initialized successfully")
except Exception as e:
    logging.error(f"❌ CRITICAL: Supabase client initialization failed: {e}", exc_info=True)
    raise

# מפתח Gemini עבור US 24 (חסר = ה-endpoint מחזיר 503 מוסבר)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# הגדרות JWT — מנגנון האימות היחיד בשרת.
# אין ברירת מחדל: בהיעדר JWT_SECRET חזק השרת נעצר בעלייה עם הודעה ברורה.
JWT_SECRET = os.getenv("JWT_SECRET")
if not JWT_SECRET or len(JWT_SECRET.strip()) < 32:
    raise RuntimeError(
        "JWT_SECRET אינו מוגדר או קצר מדי (נדרשים לפחות 32 תווים). "
        "יש להוסיף לקובץ .env ערך אקראי ארוך ולהריץ מחדש את השרת."
    )
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_DAYS = 7

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_REGEX = re.compile(r"^[0-9+\-\s()]{7,20}$")

# ערכים חוקיים להעדפות US7, בהתאמה לאפשרויות המוצגות במסכים
ALLOWED_PACES = {"רגוע", "בינוני", "אינטנסיבי"}
ALLOWED_INTERESTS = {"טבע ונופים", "היסטוריה", "תרבות", "אוכל", "אטרקציות", "קניות"}
ALLOWED_TRANSPORTS = {"רכב", "תחבורה ציבורית", "הליכה", "אופניים"}
ALLOWED_BUDGETS = {"נמוך", "בינוני", "גבוה"}
ALLOWED_ACCESSIBILITY = {"ללא דרישות מיוחדות", "נגישות לכיסאות גלגלים", "מסלולים קלים"}

# Session management (from main branch)
sessions = {}
sessions_lock = Lock()
SESSION_DURATION = 60 * 60 * 8

# ================================================================
# מסד נתונים סטטי למנגנון Local Fallback (US31 Task 2)
# כל התחנות מבוססות על מידע אמין וקואורדינטות מאומתות
# ================================================================
FALLBACK_DESTINATIONS = {
    "ירושלים": {
        "keywords": ["ירושלים", "jerusalem", "ירושלי", "ירושלם"],
        "stops": [
            {
                "name": "הכותל המערבי",
                "description": "אתר קדוש ומרכזי ביהדות, חלק מהעיר העתיקה",
                "location_name": "העיר העתיקה, ירושלים",
                "lat": 31.7767,
                "lng": 35.2345,
                "category": "היסטוריה",
                "interests": ["היסטוריה", "תרבות"],
                "duration_minutes": 60,
                "difficulty": "קל"
            },
            {
                "name": "מוזיאון ישראל",
                "description": "מוזיאון האמנות והארכיאולוגיה הגדול בישראל",
                "location_name": "גבעת רם, ירושלים",
                "lat": 31.7725,
                "lng": 35.2042,
                "category": "תרבות",
                "interests": ["תרבות", "היסטוריה"],
                "duration_minutes": 120,
                "difficulty": "קל"
            },
            {
                "name": "שוק מחנה יהודה",
                "description": "שוק מסורתי ססגוני עם מזון, תבלינים ואווירה מקומית",
                "location_name": "מחנה יהודה, ירושלים",
                "lat": 31.7848,
                "lng": 35.2126,
                "category": "אוכל",
                "interests": ["אוכל", "קניות"],
                "duration_minutes": 90,
                "difficulty": "קל"
            },
            {
                "name": "יד ושם",
                "description": "מוזיאון השואה הארצי - אתר מרגש ומשמעותי",
                "location_name": "הר הזיכרון, ירושלים",
                "lat": 31.7742,
                "lng": 35.1756,
                "category": "היסטוריה",
                "interests": ["היסטוריה"],
                "duration_minutes": 150,
                "difficulty": "בינוני"
            },
            {
                "name": "גן סאקר",
                "description": "פארק ירוק גדול עם שטחי דשא ונוף פסטורלי",
                "location_name": "גן סאקר, ירושלים",
                "lat": 31.7656,
                "lng": 35.2214,
                "category": "טבע",
                "interests": ["טבע ונופים"],
                "duration_minutes": 60,
                "difficulty": "קל"
            }
        ]
    },
    "תל אביב": {
        "keywords": ["תל אביב", "tel aviv", "תל-אביב", "תל אביב יפו", "תל אביב-יפו"],
        "stops": [
            {
                "name": "שוק הכרמל",
                "description": "שוק עממי וססגוני במרכז תל אביב",
                "location_name": "שוק הכרמל, תל אביב",
                "lat": 32.0695,
                "lng": 34.7698,
                "category": "אוכל",
                "interests": ["אוכל", "קניות"],
                "duration_minutes": 90,
                "difficulty": "קל"
            },
            {
                "name": "נמל תל אביב",
                "description": "נמל משופץ עם מסעדות, חנויות ונוף לים",
                "location_name": "נמל תל אביב",
                "lat": 32.0973,
                "lng": 34.7738,
                "category": "אוכל",
                "interests": ["אוכל", "טבע ונופים"],
                "duration_minutes": 120,
                "difficulty": "קל"
            },
            {
                "name": "יפו העתיקה",
                "description": "עיר נמל עתיקה עם סמטאות ציוריות וגלריות אמנות",
                "location_name": "יפו העתיקה",
                "lat": 32.0543,
                "lng": 34.7516,
                "category": "היסטוריה",
                "interests": ["היסטוריה", "תרבות"],
                "duration_minutes": 90,
                "difficulty": "קל"
            },
            {
                "name": "טיילת תל אביב",
                "description": "טיילת חופית לאורך הים התיכון",
                "location_name": "טיילת הרברט סמואל, תל אביב",
                "lat": 32.0778,
                "lng": 34.7692,
                "category": "טבע",
                "interests": ["טבע ונופים", "אטרקציות"],
                "duration_minutes": 60,
                "difficulty": "קל"
            }
        ]
    },
    "אילת": {
        "keywords": ["אילת", "eilat", "אילתי"],
        "stops": [
            {
                "name": "מצפה תת ימי",
                "description": "חלון לעולם המים של ים סוף",
                "location_name": "חוף האלמוגים, אילת",
                "lat": 29.5088,
                "lng": 34.9201,
                "category": "אטרקציות",
                "interests": ["אטרקציות", "טבע ונופים"],
                "duration_minutes": 90,
                "difficulty": "קל"
            },
            {
                "name": "שמורת האלמוגים",
                "description": "חוף שמורה לשנורקלינג וצלילה",
                "location_name": "חוף האלמוגים, אילת",
                "lat": 29.5097,
                "lng": 34.9195,
                "category": "טבע",
                "interests": ["טבע ונופים"],
                "duration_minutes": 120,
                "difficulty": "בינוני"
            },
            {
                "name": "טיילת הים האדום",
                "description": "טיילת ים לאורך חוף אילת עם מסעדות ונוף",
                "location_name": "טיילת הים האדום, אילת",
                "lat": 29.5581,
                "lng": 34.9482,
                "category": "אוכל",
                "interests": ["אוכל", "טבע ונופים"],
                "duration_minutes": 90,
                "difficulty": "קל"
            }
        ]
    },
    "חיפה": {
        "keywords": ["חיפה", "haifa", "חיפאי"],
        "stops": [
            {
                "name": "גני הבהאים",
                "description": "גנים מדורגים מרהיבים על הר הכרמל",
                "location_name": "גני הבהאים, חיפה",
                "lat": 32.8148,
                "lng": 34.9896,
                "category": "טבע",
                "interests": ["טבע ונופים", "תרבות"],
                "duration_minutes": 60,
                "difficulty": "קל"
            },
            {
                "name": "שוק תלפיות",
                "description": "שוק מקומי עממי בלב חיפה",
                "location_name": "שוק תלפיות, חיפה",
                "lat": 32.7995,
                "lng": 34.9885,
                "category": "אוכל",
                "interests": ["אוכל", "קניות"],
                "duration_minutes": 75,
                "difficulty": "קל"
            },
            {
                "name": "מוזיאון חיפה לאמנות",
                "description": "מוזיאון אמנות עכשווית וקלאסית",
                "location_name": "שדרות הציונות, חיפה",
                "lat": 32.7925,
                "lng": 34.9893,
                "category": "תרבות",
                "interests": ["תרבות"],
                "duration_minutes": 90,
                "difficulty": "קל"
            }
        ]
    }
}

# ערכים חוקיים לשדות ההעדפות שנוספו עבור US24
ALLOWED_TRIP_TYPES = {"עצמאי", "משפחתי", "זוגי", "קבוצתי"}
ALLOWED_DIFFICULTIES = {"קל", "בינוני", "מאתגר"}
MAX_NOTES_LENGTH = 500


# ---------------------------------------------------------
# מודלים (Pydantic)
# ---------------------------------------------------------
class RegisterCredentials(BaseModel):
    full_name: str = ""
    email: str = ""
    password: str = ""


class UserCredentials(BaseModel):
    email: str
    password: str


# מבנה הנתונים לשמירת העדפות (user_id אינו נקלט מהלקוח כלל)
class PreferencesPayload(BaseModel):
    pace: str = ""
    interests: List[str] = Field(default_factory=list)
    transport: str = ""
    budget: str = ""
    accessibility: str = ""
    trip_type: Optional[str] = None
    difficulty: Optional[str] = None
    notes: Optional[str] = None


# Preferences model for session-based auth (from main branch)
class Preferences(BaseModel):
    interests: list[Literal["טבע ונופים", "היסטוריה", "תרבות", "אוכל", "אטרקציות", "קניות", "ארכיאולוגיה", "נקודות תצפית", "משפחות וילדים", "חיי לילה וברים"]] = Field(default_factory=list, max_length=5)
    tripType: Literal["עצמאי", "זוגי", "משפחתי", "קבוצתי"] = "עצמאי"
    difficulty: Literal["קל", "בינוני", "קשה"] = "בינוני"
    transport: Literal["רכב", "תחבורה ציבורית", "הליכה", "אופניים"] = "רכב"
    pace: Literal["רגוע", "בינוני", "אינטנסיבי"] = "בינוני"
    budget: Literal["נמוך", "בינוני", "גבוה"] = "בינוני"
    notes: str = Field(default="", max_length=1000)
    accessibility: Literal["ללא דרישות מיוחדות", "נגישות לכיסאות גלגלים", "מסלולים קלים"] = "ללא דרישות מיוחדות"


# Session management functions (from main branch)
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


# ---------------------------------------------------------
# פונקציות עזר לוולידציה ולמיפוי העדפות (from batziyon)
# ---------------------------------------------------------
def validate_email(email: str):
    if not EMAIL_REGEX.match(email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="כתובת האימייל אינה תקינה",
        )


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
    generation_time_seconds: Optional[float] = None
    is_fallback: Optional[bool] = None
# ---------------------------------------------------------
# אימות JWT (מנגנון האימות היחיד בשרת)
# ---------------------------------------------------------
def create_session_token(user_id: int) -> str:
    payload = {
        "sub": str(user_id),
        "exp": datetime.utcnow() + timedelta(days=JWT_EXPIRE_DAYS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def get_current_user_id(authorization: Optional[str] = Header(default=None)) -> int:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="נדרשת התחברות למערכת כדי לגשת לפעולה זו.",
        )

    token = authorization.replace("Bearer ", "", 1).strip()
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            raise ValueError("Missing sub")
        return int(user_id)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="תוקף ההתחברות פג. יש להתחבר מחדש.",
        )
    except Exception as e:
        logging.error(f"❌ JWT decode failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="אסימון ההתחברות אינו תקין. יש להתחבר מחדש.",
        )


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


def _fetch_user_preferences_from_db(user_id: int) -> TripPreferencesInput:
    try:
        res = (
            supabase.table("user_preferences")
            .select("*")
            .eq("user_id", user_id)
            .execute()
        )
    except Exception as e:
        logging.error(f"❌ _fetch_user_preferences_from_db failed for user_id={user_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="טעינת ההעדלה, נסו שוב",
        )

    if not res.data:
        return TripPreferencesInput()

    row = res.data[0]
    return TripPreferencesInput(
        interests=row.get("interests") or [],
        trip_type=row.get("trip_type") or "עצמאי",
        difficulty=row.get("difficulty") or "בינוני",
        transport=row.get("transport") or "רכב",
        pace=row.get("pace") or "בינוני",
        budget=row.get("budget") or "בינוני",
        accessibility=row.get("accessibility") or "ללא דרישות מיוחדות",
        notes=row.get("notes") or "",
    )


def _resolve_optional_preference_field(
    payload: PreferencesPayload,
    field_name: str,
    existing_value: Optional[str],
    default_value: str,
    allowed_values: Optional[set] = None,
    error_detail: Optional[str] = None,
) -> str:
    # שדה שלא נשלח כלל — נשמר הערך הקיים ברשומה (או ברירת המחדל בהיעדר רשומה).
    if field_name not in payload.model_fields_set:
        return existing_value if existing_value else default_value

    value = getattr(payload, field_name)

    # שדה שנשלח במפורש כ-null או כמחרוזת ריקה — מאופס לברירת המחדל.
    if value is None:
        return default_value

    value = value.strip()
    if not value:
        return default_value

    if allowed_values is not None and value not in allowed_values:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_detail or "ערך לא תקין בהעדפות",
        )

    return value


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
) -> tuple:
    seen_names = set()
    cleaned_stops = []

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


def _search_fallback_sources(destination: str) -> dict:
    """
    מחפשת תחנות זמינות ממקורות הגיבוי הקיימים.

    Args:
        destination: היעד המבוקש

    Returns:
        dict: מילון עם המפתחות:
            - "stops": רשימת תחנות זמינות
            - "source_name": שם המקור (לצורך הודעות)
            - "total_available": מספר תחנות זמינות

    Raises:
        HTTPException: אם לא נמצא מקור מידע ליעד
    """
    # נרמול היעד לחיפוש
    dest_normalized = destination.lower()

    # חיפוש במאגר הסטטי המקומי
    matched_destination = None
    for dest_key, dest_data in FALLBACK_DESTINATIONS.items():
        if dest_normalized == dest_key.lower():
            matched_destination = dest_data
            break
        for keyword in dest_data.get("keywords", []):
            if keyword.lower() in dest_normalized or dest_normalized in keyword.lower():
                matched_destination = dest_data
                break
        if matched_destination:
            break

    if not matched_destination:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"מצטערים, אין מידע מקומי זמין עבור היעד '{destination}'. אנא נסו יעד אחר או נסו שוב מאוחר יותר כאשר שירות ה-AI יהיה זמין.",
        )

    return {
        "stops": matched_destination["stops"],
        "source_name": "מאגר מידע מקומי",
        "total_available": len(matched_destination["stops"])
    }


def _filter_stops_by_preferences(
    available_stops: list,
    prefs: TripPreferencesInput,
    destination: str,
    duration_value: int,
    duration_unit: str
) -> tuple:
    """
    מסננת תחנות לפי העדפות המשתמש ומתאימה למשך הטיול.

    Args:
        available_stops: רשימת תחנות זמינות
        prefs: העדפות המשתמש
        destination: שם היעד (לצורך הודעות)
        duration_value: משך הטיול
        duration_unit: יחידת זמן

    Returns:
        tuple: (filtered_stops, warning_message)
    """
    # הגנה מפני interests=None
    user_interests = []
    if prefs.interests and isinstance(prefs.interests, list):
        user_interests = [i.strip().lower() for i in prefs.interests if i and isinstance(i, str)]

    # סינון לפי interests
    filtered_stops = []
    for stop in available_stops:
        # אם אין העדפות - כל התחנות מתאימות
        if not user_interests:
            filtered_stops.append(stop)
            continue

        # בדיקת התאמה לעניינים
        stop_interests = [i.strip().lower() for i in stop.get("interests", [])]
        if any(ui in " ".join(stop_interests) for ui in user_interests):
            filtered_stops.append(stop)

    # בניית הודעת אזהרה מתאימה
    if not filtered_stops and user_interests:
        warning = (
            f"⚠️ שירות ה-AI אינו זמין. "
            f"המסלול נוצר מתוך {len(available_stops)} תחנות זמינות ב{destination}, "
            f"אך אף אחת מהן אינה תואמת במדויק את תחומי העניין שבחרת "
            f"({', '.join(prefs.interests)}). "
            f"מוצגות תחנות כלליות. ניתן לנסות שוב מאוחר יותר עם שירות ה-AI."
        )
        filtered_stops = available_stops  # הצג הכל עם אזהרה
    else:
        interest_match_text = ""
        if user_interests and filtered_stops:
            interest_match_text = f" נמצאו {len(filtered_stops)} תחנות מתאימות להעדפותיך."
        elif not user_interests:
            interest_match_text = " מוצגות תחנות מומלצות."

        warning = (
            f"ℹ️ שירות ה-AI אינו זמין. "
            f"המסלול נוצר מתוך מאגר מידע מקומי.{interest_match_text} "
            f"ניתן לנסות שוב מאוחר יותר לקבלת המלצות מותאמות אישית יותר."
        )

    # התאמת מספר תחנות למשך הטיול
    if duration_unit == "hours":
        # חישוב: כל תחנה 60-90 דקות + 15 דקות נסיעה
        max_stops = max(1, min(len(filtered_stops), (duration_value + 1) // 2))
    else:  # days
        # חישוב: יום אחד → 3 תחנות (טיול רגוע)
        stops_per_day = 3
        max_stops = max(2, min(len(filtered_stops), duration_value * stops_per_day))

    selected_stops = filtered_stops[:max_stops]

    # אזהרה נוספת אם המסלול קצר מדי
    if len(selected_stops) < 2:
        warning += (
            f" שימו לב: משך הטיול ({duration_value} {duration_unit}) "
            f"מאפשר רק {len(selected_stops)} תחנה."
        )

    return selected_stops, warning


def _generate_fallback_trip(
    destination: str,
    duration_value: int,
    duration_unit: str,
    start_time_str: str,
    prefs: TripPreferencesInput,
) -> tuple:
    """
    מתזמרת את תהליך יצירת מסלול חלופי: חיפוש, סינון ועיבוד.

    Args:
        destination: היעד המבוקש
        duration_value: משך הטיול (מספר)
        duration_unit: יחידת זמן ("hours" או "days")
        start_time_str: שעת התחלה (פורמט "HH:MM")
        prefs: העדפות המשתמש

    Returns:
        tuple: (stops_list, warning_message)

    Raises:
        HTTPException: אם אין נתונים מתאימים ליעד המבוקש
    """
    # הגנה מפני ערכים חסרים
    destination = (destination or "").strip()
    if not destination:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="נדרש יעד תקין ליצירת מסלול.",
        )

    duration_value = max(1, int(duration_value or 1))
    duration_unit = (duration_unit or "days").lower()
    start_time_str = (start_time_str or "09:00").strip()

    # הגנה מפני prefs=None
    if prefs is None:
        prefs = TripPreferencesInput()

    # שלב 1: חיפוש תחנות ממקורות גיבוי
    source_data = _search_fallback_sources(destination)
    available_stops = source_data["stops"]

    # שלב 2: סינון והתאמה להעדפות
    selected_stops, fallback_warning = _filter_stops_by_preferences(
        available_stops=available_stops,
        prefs=prefs,
        destination=destination,
        duration_value=duration_value,
        duration_unit=duration_unit
    )

    # הגנה מפני transport=None
    transport = (prefs.transport or "רכב").strip()

    # שלב 3: עיבוד דרך הפונקציה הקיימת
    stops, existing_warning = _post_process_and_validate_stops(
        raw_stops=selected_stops,
        duration_value=duration_value,
        duration_unit=duration_unit,
        start_time_str=start_time_str,
        transport=transport,
    )

    # שילוב אזהרות
    if existing_warning and "נמצאו רק" in existing_warning:
        fallback_warning = fallback_warning + " " + existing_warning

    return stops, fallback_warning


# ---------------------------------------------------------
# הרשמת משתמש חדש (US7 — ולידציה מלאה + JWT)
# ---------------------------------------------------------
@app.post("/api/register")
def register(credentials: RegisterCredentials):
    # בדיקת שם מלא: חובה, ניקוי רווחים מיותרים, לפחות שתי מילים
    full_name = " ".join(credentials.full_name.split())
    email = credentials.email.strip().lower()
    password = credentials.password

    if not full_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="יש להזין שם מלא",
        )

    if len(full_name.split()) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="השם המלא חייב להכיל לפחות שתי מילים (שם פרטי ושם משפחה)",
        )

    validate_email(email)

    if len(password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="הסיסמה חייבת להכיל לפחות 8 תווים",
        )

    try:
        existing = (
            supabase.table("users")
            .select("id")
            .eq("email", email)
            .execute()
        )
    except Exception as e:
        logging.error(f"❌ POST /api/register - check email failed for email={email}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="אירעה שגיאה בבדיקת האימייל, נסו שוב",
        )

    if existing.data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="האימייל כבר רשום במערכת",
        )

    password_hash = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt(),
    ).decode("utf-8")

    # שמירת המשתמש בבסיס הנתונים (city/phone בטבלה ניתנים להשמטה)
    try:
        result = supabase.table("users").insert({
            "full_name": full_name,
            "email": email,
            "password_hash": password_hash
        }).execute()
    except Exception as exc:
        logging.error(f"❌ POST /api/register - insert user failed for email={email}: {exc}", exc_info=True)
        if "duplicate key" in str(exc).lower():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="האימייל כבר רשום במערכת",
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="שמירת המשתמש נכשלה, נסו שוב",
        )

    if not result.data:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="שמירת המשתמש נכשלה, נסו שוב",
        )

    user_data = result.data[0]
    session_result = create_session(user_data)

    # שמירה על פורמט ה-JSON שה-Frontend מצפה לו
    return {
        "message": "ההרשמה הושלמה בהצלחה!",
        "user_id": session_result["user_id"],
        "full_name": session_result["fullName"],
        "email": session_result["email"],
        "token": session_result["token"],
    }


# ---------------------------------------------------------
# כניסת משתמש (US7 + זהות למסכים)
# ---------------------------------------------------------
@app.post("/api/login")
def login(credentials: UserCredentials):
    email = credentials.email.strip().lower()
    password = credentials.password

    validate_email(email)

    try:
        result = (
            supabase.table("users")
            .select("*")
            .eq("email", email)
            .execute()
        )
    except Exception as e:
        logging.error(f"❌ POST /api/login failed for email={email}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="אירעה שגיאה בהתחברות, נסו שוב",
        )

    if not result.data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="מייל או סיסמה שגויים",
        )

    user = result.data[0]

    try:
        password_matches = bcrypt.checkpw(
            password.encode("utf-8"),
            (user.get("password_hash") or "").encode("utf-8"),
        )
    except (ValueError, TypeError, AttributeError):
        print("LOGIN: password_hash invalid or missing for user", user.get("id"))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="מייל או סיסמה שגויים",
        )

    if not password_matches:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="מייל או סיסמה שגויים",
        )

    session_result = create_session(user)

    # שמירה על פורמט ה-JSON שה-Frontend מצפה לו (כולל message)
    return {
        "message": f"ברוך הבא, {user.get('full_name', email)}!",
        "user_id": session_result["user_id"],
        "full_name": session_result["fullName"],
        "email": session_result["email"],
        "token": session_result["token"],
    }


# ---------------------------------------------------------
# GET /api/profile — שליפת פרטי הפרופיל של המשתמש המחובר (US13)
# ---------------------------------------------------------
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
    except Exception as e:
        logging.error(f"❌ GET /api/profile failed for user_id={current_user_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="אירעה שגיאה בטעינת פרטי הפרופיל. נסו שוב.",
        )


# ---------------------------------------------------------
# PATCH /api/profile — עדכון פרטי הפרופיל של המשתמש המחובר (US13)
# ---------------------------------------------------------
@app.patch("/api/profile", response_model=ProfileResponse)
def update_my_profile(
    payload: ProfileUpdateRequest,
    current_user_id: int = Depends(real_user_id),
):
    cleaned = validate_profile_data(payload)

    # בדיקת כפילות אימייל מול משתמשים אחרים
    try:
        existing_email_res = (
            supabase.table("users")
            .select("id")
            .eq("email", cleaned["email"])
            .neq("id", current_user_id)
            .execute()
        )
    except Exception as e:
        logging.error(f"❌ PATCH /api/profile - check email failed for user_id={current_user_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="אירעה שגיאה בבדיקת האימייל. נסו שוב.",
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
    except Exception as exc:
        logging.error(f"❌ PATCH /api/profile - update failed for user_id={current_user_id}: {exc}", exc_info=True)
        if "duplicate key" in str(exc).lower():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail='כתובת הדוא"ל שהוזנה כבר רשומה למשתמש אחר במערכת.',
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="אירעה שגיאה בשמירת פרטי הפרופיל. נסו שוב.",
        )
# ---------------------------------------------------------
# POST /api/trips/plan — יצירת מסלול טיול מבוסס AI (US24 + US31 Task 2)
# ---------------------------------------------------------
@app.post("/api/trips/plan", response_model=TripPlanResponse)
def plan_trip_with_ai(
    payload: TripPlanRequest,
    auth=Depends(authenticated),
):
    # התחלת מדידת זמן יצירת המסלול (Task 1)
    start_time = time.perf_counter()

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

    # ניסיון יצירת מסלול באמצעות AI
    ai_succeeded = False
    raw_stops = None

    try:
        # בדיקת זמינות AI
        if not genai:
            raise ImportError("Gemini library not available")
        if not GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY not configured")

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

        # לולאת ניסיונות חוזרים
        for attempt in range(3):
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
                if raw_stops:
                    ai_succeeded = True
                    break
            except (json.JSONDecodeError, KeyError) as parse_error:
                logging.warning(f"Gemini attempt {attempt + 1} - parsing error: {type(parse_error).__name__}")
            except Exception as api_error:
                logging.warning(f"Gemini attempt {attempt + 1} - API error: {type(api_error).__name__}")

            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))

        if not raw_stops:
            raise RuntimeError("AI returned no valid stops after 3 attempts")

        # הצלחה - עיבוד נתונים מ-AI
        stops, warning = _post_process_and_validate_stops(
            raw_stops=raw_stops,
            duration_value=payload.duration_value,
            duration_unit=payload.duration_unit,
            start_time_str=payload.start_time or "09:00",
            transport=prefs.transport,
        )

        # חישוב זמן יצירת המסלול
        generation_time = round(time.perf_counter() - start_time, 2)

        return TripPlanResponse(
            destination=destination,
            duration_value=payload.duration_value,
            duration_unit=payload.duration_unit,
            transport=prefs.transport,
            availability_warning=warning,
            stops=stops,
            generation_time_seconds=generation_time,
            is_fallback=False,
        )

    except (ImportError, ValueError, RuntimeError) as expected_ai_error:
        # שגיאות צפויות של AI - מעבר ל-fallback
        logging.info(f"AI_UNAVAILABLE: {type(expected_ai_error).__name__} - {expected_ai_error}")

    except Exception as unexpected_error:
        # שגיאה בלתי צפויה - לוג מפורט ללא חשיפה למשתמש
        logging.error(f"UNEXPECTED_ERROR_IN_AI_PLANNING: {type(unexpected_error).__name__}", exc_info=True)

    # ═══════════════════════════════════════════════════════════
    # מעבר ל-Fallback (מקום אחד ויחיד לכל סוגי הכשלים)
    # ═══════════════════════════════════════════════════════════
    try:
        logging.info(f"Attempting fallback for destination: {destination}")
        fallback_stops, fallback_warning = _generate_fallback_trip(
            destination=destination,
            duration_value=payload.duration_value,
            duration_unit=payload.duration_unit,
            start_time_str=payload.start_time or "09:00",
            prefs=prefs,
        )
        generation_time = round(time.perf_counter() - start_time, 2)

        return TripPlanResponse(
            destination=destination,
            duration_value=payload.duration_value,
            duration_unit=payload.duration_unit,
            transport=prefs.transport,
            availability_warning=fallback_warning,
            stops=fallback_stops,
            generation_time_seconds=generation_time,
            is_fallback=True,
        )

    except HTTPException as known_fallback_error:
        # יעד לא נמצא - העברה ללקוח (הודעה ידידותית כבר ב-HTTPException)
        raise

    except Exception as fallback_error:
        # כשל טכני ב-fallback - לוג מפורט ללא חשיפה
        logging.error(f"FALLBACK_MECHANISM_FAILED: {type(fallback_error).__name__}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="שירות ה-AI אינו זמין ולא ניתן ליצור מסלול חלופי כרגע. אנא נסו שוב מאוחר יותר.",
        )


# ---------------------------------------------------------
# בדיקת תקינות השרת
# ---------------------------------------------------------
@app.get("/api/health")
def health_check():
    return {"status": "ok"}


@app.get("/api/hello/{name}")
def hello(name: str):
    return {"message": "hello", "name": name}

from preferences import router as preferences_router
app.include_router(preferences_router)
