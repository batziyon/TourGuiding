
import os
import re
import bcrypt

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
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
        "user_id": user["id"]
    }


# בדיקת תקינות השרת
@app.get("/api/health")
def health_check():
    return {"status": "ok"}


@app.get("/api/hello/{name}")
def hello(name: str):
    return {"message": "hello", "name": name}

from preferences import router as preferences_router
app.include_router(preferences_router)

