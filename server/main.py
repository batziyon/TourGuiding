import secrets
import time
from threading import Lock
import os
import re
import bcrypt
from typing import Literal

from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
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
    return Preferences.model_validate({key: value for key, value in data.items() if value is not None})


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
