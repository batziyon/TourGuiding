import json
import os
import re
import time
import uuid as uuidlib
from datetime import datetime, timedelta, timezone
from typing import List, Literal, Optional

import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from supabase import Client, create_client

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None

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
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="אסימון ההתחברות אינו תקין. יש להתחבר מחדש.",
        )


# ---------------------------------------------------------
# פונקציות עזר לוולידציה ולמיפוי העדפות
# ---------------------------------------------------------
def validate_email(email: str):
    if not EMAIL_REGEX.match(email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="כתובת האימייל אינה תקינה",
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
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="טעינת ההעדפות נכשלה, נסו שוב",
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
    except Exception:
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

    user_id = int(result.data[0]["id"])
    token = create_session_token(user_id)

    return {
        "message": "ההרשמה הושלמה בהצלחה!",
        "user_id": user_id,
        "full_name": full_name,
        "token": token,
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
    except Exception:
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

    user_id = int(user["id"])
    token = create_session_token(user_id)

    return {
        "message": f"ברוך הבא, {user.get('full_name', email)}!",
        "user_id": user_id,
        "full_name": user.get("full_name", ""),
        "email": user.get("email", ""),
        "token": token,
    }


# ---------------------------------------------------------
# GET /api/preferences — חוזה מאוחד: {"preferences": {...}|null}
# ---------------------------------------------------------
@app.get("/api/preferences")
def get_preferences(current_user_id: int = Depends(get_current_user_id)):
    try:
        result = (
            supabase.table("user_preferences")
            .select("*")
            .eq("user_id", current_user_id)
            .execute()
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="טעינת ההעדפות נכשלה, נסו שוב",
        )

    if not result.data:
        return {"preferences": None}

    row = result.data[0]

    return {
        "preferences": {
            "pace": row.get("pace") or "בינוני",
            "interests": row.get("interests") or [],
            "transport": row.get("transport") or "רכב",
            "budget": row.get("budget") or "בינוני",
            "accessibility": row.get("accessibility") or "ללא דרישות מיוחדות",
            "trip_type": row.get("trip_type") or "עצמאי",
            "difficulty": row.get("difficulty") or "בינוני",
            "notes": row.get("notes") or "",
            "updated_at": row.get("updated_at"),
        }
    }


# ---------------------------------------------------------
# PUT /api/preferences — שמירה/עדכון עם כל עמודות החובה (US7 + US24)
# ---------------------------------------------------------
@app.put("/api/preferences")
def save_preferences(
    payload: PreferencesPayload,
    current_user_id: int = Depends(get_current_user_id),
):
    pace = payload.pace.strip()
    transport = payload.transport.strip()
    budget = payload.budget.strip()
    accessibility = payload.accessibility.strip()
    interests = [item.strip() for item in payload.interests if item and item.strip()]

    if pace not in ALLOWED_PACES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="ערך לא תקין לקצב הטיול",
        )

    if transport not in ALLOWED_TRANSPORTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="ערך לא תקין לאמצעי תחבורה",
        )

    if budget not in ALLOWED_BUDGETS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="ערך לא תקין לתקציב",
        )

    if accessibility not in ALLOWED_ACCESSIBILITY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="ערך לא תקין לנגישות",
        )

    for interest in interests:
        if interest not in ALLOWED_INTERESTS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="ערך לא תקין בתחומי העניין",
            )

    # שליפת הרשומה הקיימת כדי לשמר את המזהה שלה וערכים שלא נשלחו בבקשה
    try:
        existing_res = (
            supabase.table("user_preferences")
            .select("id,trip_type,difficulty,notes")
            .eq("user_id", current_user_id)
            .execute()
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="שמירת ההעדפות נכשלה, נסו שוב",
        )

    existing = existing_res.data[0] if existing_res.data else {}

    trip_type_value = _resolve_optional_preference_field(
        payload,
        "trip_type",
        existing.get("trip_type"),
        "עצמאי",
        ALLOWED_TRIP_TYPES,
        "ערך לא תקין לסוג הטיול",
    )

    difficulty_value = _resolve_optional_preference_field(
        payload,
        "difficulty",
        existing.get("difficulty"),
        "בינוני",
        ALLOWED_DIFFICULTIES,
        "ערך לא תקין לרמת הקושי",
    )

    notes_value = _resolve_optional_preference_field(
        payload,
        "notes",
        existing.get("notes"),
        "",
    )

    if len(notes_value) > MAX_NOTES_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="ההערות ארוכות מדי (מותר עד 500 תווים)",
        )

    record = {
        "id": existing.get("id") or str(uuidlib.uuid4()),
        "user_id": current_user_id,
        "pace": pace,
        "interests": interests,
        "transport": transport,
        "budget": budget,
        "accessibility": accessibility,
        "trip_type": trip_type_value,
        "difficulty": difficulty_value,
        "notes": notes_value,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }

    try:
        result = (
            supabase.table("user_preferences")
            .upsert(record, on_conflict="user_id")
            .execute()
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="שמירת ההעדפות נכשלה, נסו שוב",
        )

    if not result.data:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="שמירת ההעדפות נכשלה, נסו שוב",
        )

    return {"message": "ההעדפות נשמרו בהצלחה"}


# ---------------------------------------------------------
# GET /api/profile — שליפת פרטי הפרופיל של המשתמש המחובר (US13)
# ---------------------------------------------------------
@app.get("/api/profile", response_model=ProfileResponse)
def get_my_profile(current_user_id: int = Depends(get_current_user_id)):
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
# PATCH /api/profile — עדכון פרטי הפרופיל של המשתמש המחובר (US13)
# ---------------------------------------------------------
@app.patch("/api/profile", response_model=ProfileResponse)
def update_my_profile(
    payload: ProfileUpdateRequest,
    current_user_id: int = Depends(get_current_user_id),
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
    except Exception:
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
        return ProfileResponse(
            full_name=updated.get("full_name") or "",
            email=updated.get("email") or "",
            city=updated.get("city") or "",
            phone=updated.get("phone") or "",
        )
    except HTTPException:
        raise
    except Exception as exc:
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
# POST /api/trips/plan — יצירת מסלול טיול מבוסס AI (US24)
# ---------------------------------------------------------
@app.post("/api/trips/plan", response_model=TripPlanResponse)
def plan_trip_with_ai(
    payload: TripPlanRequest,
    current_user_id: int = Depends(get_current_user_id),
):
    destination = payload.destination.strip()
    if len(destination) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="נא להזין יעד תקין לטיול.",
        )

    if payload.use_profile_preferences or payload.preferences is None:
        prefs = _fetch_user_preferences_from_db(current_user_id)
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
                time.sleep(1.5 * (attempt + 1))

    if raw_stops is None:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="אירעה שגיאה בתקשורת עם מודל ה-AI ביצירת המסלור. אנא נסו שוב.",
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
@app.get("/api/health")
def health_check():
    return {"status": "ok"}


@app.get("/api/hello/{name}")
def hello(name: str):
    return {"message": "hello", "name": name}
