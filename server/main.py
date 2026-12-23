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
        .select("id, full_name, email, password_hash")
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
    interests: list[Literal["טבע ונופים", "היסטוריה", "תרבות", "אוכל", "אטרקציות", "קניות"]] = Field(default_factory=list, max_length=6)
    tripType: Literal["עצמאי", "זוגי", "משפחתי", "קבוצתי"] = "עצמאי"
    difficulty: Literal["קל", "בינוני", "קשה"] = "בינוני"
    transport: Literal["רכב", "תחבורה ציבורית", "הליכה", "אופניים"] = "רכב"
    pace: Literal["רגוע", "בינוני", "אינטנסיבי"] = "בינוני"
    budget: Literal["נמוך", "בינוני", "גבוה"] = "בינוני"
    accessibility: Literal["ללא דרישות מיוחדות", "נגישות לכיסאות גלגלים", "מסלולים קלים"] = "ללא דרישות מיוחדות"


def create_session(user, demo=False):
    token = secrets.token_urlsafe(32)
    now = time.monotonic()
    with sessions_lock:
        for key in list(sessions):
            if sessions[key]["expires_at"] <= now:
                sessions.pop(key, None)
        sessions[token] = {
            "user_id": user["id"], "fullName": user["full_name"],
            "email": user["email"], "demo": demo,
            "expires_at": now + SESSION_DURATION,
            "preferences": Preferences().model_dump() if demo else None,
        }
    return {"user_id": user["id"], "fullName": user["full_name"],
            "email": user["email"], "token": token, "demo": demo}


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
    return {key: session[key] for key in ("user_id", "fullName", "email", "demo")}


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
def demo_login():
    if not demo_enabled():
        raise HTTPException(404, "חשבון הדגמה אינו זמין")
    # Each visitor gets an isolated, temporary demo; no real user data.
    return create_session({"id": "demo-" + secrets.token_hex(16),
                           "full_name": "משתמש הדגמה", "email": ""}, demo=True)


@app.get("/api/preferences", response_model=Preferences)
def get_preferences(auth=Depends(authenticated)):
    _, session = auth
    if session["demo"]:
        return session["preferences"]
    result = supabase.table("users").select("preferences").eq("id", session["user_id"]).execute()
    if not result.data:
        raise HTTPException(404, "משתמש לא נמצא")
    return Preferences.model_validate(result.data[0].get("preferences") or {})


@app.put("/api/preferences", response_model=Preferences)
def put_preferences(preferences: Preferences, auth=Depends(authenticated)):
    token, session = auth
    data = preferences.model_dump()
    if session["demo"]:
        with sessions_lock:
            if token not in sessions:
                raise HTTPException(401, "יש להתחבר מחדש")
            sessions[token]["preferences"] = data
    else:
        result = supabase.table("users").update({"preferences": data}).eq("id", session["user_id"]).execute()
        if not result.data:
            raise HTTPException(404, "לא ניתן לשמור העדפות")
    return data


# בדיקת תקינות השרת
@app.get("/api/health")
def health_check():
    return {"status": "ok"}


@app.get("/api/hello/{name}")
def hello(name: str):
    return {"message": "hello", "name": name}
