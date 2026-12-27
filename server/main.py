
import os
import re
import time
import uuid as uuidlib
import base64
import hashlib
import hmac
import secrets
import bcrypt

from typing import List, Optional
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from supabase import create_client, Client
from dotenv import load_dotenv

# טעינת משתני סביבה
load_dotenv()

app = FastAPI()

# מפתח חתימה ייעודי לטוקנים (אין להשתמש ב-SUPABASE_KEY לחתימה).
# אם המשתנה אינו מוגדר, נוצר מפתח אקראי חד-פעמי למשך הרצת התהליך,
# כך שטוקנים יפוגו בכל הפעלה מחדש עד שיוגדר SESSION_SECRET קבוע.
SESSION_SECRET = os.getenv("SESSION_SECRET")
if not SESSION_SECRET:
    print("אזהרה: SESSION_SECRET אינו מוגדר; נוצר מפתח אקראי זמני להרצה זו בלבד")
    SESSION_SECRET = secrets.token_urlsafe(64)

SESSION_TTL_SECONDS = 24 * 60 * 60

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
    full_name: str = ""
    email: str = ""
    password: str = ""


# מבנה הנתונים לכניסה
class UserCredentials(BaseModel):
    email: str
    password: str


# מבנה הנתונים לשמירת העדפות (user_id אינו נקלט מהלקוח כלל)
class PreferencesPayload(BaseModel):
    pace: str
    interests: List[str]
    transport: str
    budget: str
    accessibility: str


# ערכים חוקיים להעדפות, בהתאמה לאפשרויות המוצגות במסכים
ALLOWED_PACES = {"רגוע", "בינוני", "אינטנסיבי"}
ALLOWED_INTERESTS = {"טבע ונופים", "היסטוריה", "תרבות", "אוכל", "אטרקציות", "קניות"}
ALLOWED_TRANSPORTS = {"רכב", "תחבורה ציבורית", "הליכה", "אופניים"}
ALLOWED_BUDGETS = {"נמוך", "בינוני", "גבוה"}
ALLOWED_ACCESSIBILITY = {"ללא דרישות מיוחדות", "נגישות לכיסאות גלגלים", "מסלולים קלים"}


# --- זהות חתומה: יצירה ואימות טוקן ---
def create_token(user_id: int) -> str:
    payload = f"{user_id}.{int(time.time()) + SESSION_TTL_SECONDS}"
    signature = hmac.new(
        SESSION_SECRET.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()
    return base64.urlsafe_b64encode(
        f"{payload}.{signature}".encode("ascii")
    ).decode("ascii")


def require_user_id(authorization: Optional[str]) -> int:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="נדרשת התחברות מחדש"
        )

    token = authorization[len("Bearer "):]

    try:
        decoded = base64.urlsafe_b64decode(token.encode("ascii")).decode("ascii")
        raw_user_id, raw_expires, signature = decoded.rsplit(".", 2)
        payload = f"{raw_user_id}.{raw_expires}"
    except Exception:
        raise HTTPException(
            status_code=401,
            detail="נדרשת התחברות מחדש"
        )

    expected_signature = hmac.new(
        SESSION_SECRET.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(signature, expected_signature):
        raise HTTPException(
            status_code=401,
            detail="נדרשת התחברות מחדש"
        )

    if int(raw_expires) < int(time.time()):
        raise HTTPException(
            status_code=401,
            detail="פג תוקף ההתחברות, יש להתחבר מחדש"
        )

    return int(raw_user_id)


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

    # בדיקת שם מלא: חובה, ניקוי רווחים מיותרים, לפחות שתי מילים
    full_name = " ".join(credentials.full_name.split())
    email = credentials.email.strip().lower()
    password = credentials.password

    if not full_name:
        raise HTTPException(
            status_code=400,
            detail="יש להזין שם מלא"
        )

    if len(full_name.split()) < 2:
        raise HTTPException(
            status_code=400,
            detail="השם המלא חייב להכיל לפחות שתי מילים (שם פרטי ושם משפחה)"
        )

    # בדיקת אימייל
    validate_email(email)

    # בדיקת סיסמה
    if len(password) < 8:
        raise HTTPException(
            status_code=400,
            detail="הסיסמה חייבת להכיל לפחות 8 תווים"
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
    try:
        result = supabase.table("users").insert({
            "full_name": full_name,
            "email": email,
            "password_hash": password_hash
        }).execute()
    except Exception as exc:
        if "duplicate key" in str(exc).lower():
            raise HTTPException(
                status_code=400,
                detail="האימייל כבר רשום במערכת"
            )
        raise HTTPException(
            status_code=500,
            detail="שמירת המשתמש נכשלה, נסו שוב"
        )

    if not result.data:
        raise HTTPException(
            status_code=500,
            detail="שמירת המשתמש נכשלה, נסו שוב"
        )

    return {
        "message": "ההרשמה הושלמה בהצלחה!",
        "user_id": result.data[0]["id"],
        "full_name": full_name,
        "token": create_token(result.data[0]["id"])
    }


# --- כניסת משתמש ---
@app.post("/api/login")
def login(credentials: UserCredentials):

    email = credentials.email.strip().lower()
    password = credentials.password

    validate_email(email)

    # חיפוש המשתמש
    result = (
        supabase.table("users")
        .select("*")
        .eq("email", email)
        .execute()
    )

    if not result.data:
        raise HTTPException(
            status_code=401,
            detail="מייל או סיסמה שגויים"
        )

    user = result.data[0]

    # בדיקת סיסמה
    password_matches = bcrypt.checkpw(
        password.encode("utf-8"),
        user["password_hash"].encode("utf-8")
    )

    if not password_matches:
        raise HTTPException(
            status_code=401,
            detail="מייל או סיסמה שגויים"
        )

    return {
        "message": f"ברוך הבא, {user.get('full_name', email)}!",
        "user_id": user["id"],
        "full_name": user.get("full_name", ""),
        "email": user.get("email", ""),
        "token": create_token(user["id"])
    }


# --- טעינת העדפות המשתמש המחובר ---
@app.get("/api/preferences")
def get_preferences(authorization: Optional[str] = Header(None)):

    user_id = require_user_id(authorization)

    try:
        result = (
            supabase.table("user_preferences")
            .select("pace,interests,transport,budget,accessibility,updated_at")
            .eq("user_id", user_id)
            .execute()
        )
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="טעינת ההעדפות נכשלה, נסו שוב"
        )

    if not result.data:
        return {"preferences": None}

    return {"preferences": result.data[0]}


# --- שמירת או עדכון העדפות המשתמש המחובר ---
@app.put("/api/preferences")
def save_preferences(
    payload: PreferencesPayload,
    authorization: Optional[str] = Header(None)
):

    user_id = require_user_id(authorization)

    pace = payload.pace.strip()
    transport = payload.transport.strip()
    budget = payload.budget.strip()
    accessibility = payload.accessibility.strip()
    interests = [item.strip() for item in payload.interests if item and item.strip()]

    if pace not in ALLOWED_PACES:
        raise HTTPException(
            status_code=400,
            detail="ערך לא תקין לקצב הטיול"
        )

    if transport not in ALLOWED_TRANSPORTS:
        raise HTTPException(
            status_code=400,
            detail="ערך לא תקין לאמצעי תחבורה"
        )

    if budget not in ALLOWED_BUDGETS:
        raise HTTPException(
            status_code=400,
            detail="ערך לא תקין לתקציב"
        )

    if accessibility not in ALLOWED_ACCESSIBILITY:
        raise HTTPException(
            status_code=400,
            detail="ערך לא תקין לנגישות"
        )

    for interest in interests:
        if interest not in ALLOWED_INTERESTS:
            raise HTTPException(
                status_code=400,
                detail="ערך לא תקין בתחומי העניין"
            )

    record = {
        "id": str(uuidlib.uuid4()),
        "user_id": user_id,
        "pace": pace,
        "interests": interests,
        "transport": transport,
        "budget": budget,
        "accessibility": accessibility,
        "updated_at": datetime.now(timezone.utc).isoformat()
    }

    try:
        result = (
            supabase.table("user_preferences")
            .upsert(record, on_conflict="user_id")
            .execute()
        )
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="שמירת ההעדפות נכשלה, נסו שוב"
        )

    if not result.data:
        raise HTTPException(
            status_code=500,
            detail="שמירת ההעדפות נכשלה, נסו שוב"
        )

    return {"message": "ההעדפות נשמרו בהצלחה"}


# בדיקת תקינות השרת
@app.get("/api/health")
def health_check():
    return {"status": "ok"}


@app.get("/api/hello/{name}")
def hello(name: str):
    return {"message": "hello", "name": name}
