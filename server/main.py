import os
import re
import secrets
import bcrypt
from typing import Optional

from fastapi import FastAPI, HTTPException, Header, Depends, status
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

# שמירת טוקנים פעילים בזיכרון השרת: token -> user_id (int)
active_sessions: dict[str, int] = {}

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_REGEX = re.compile(r"^[0-9+\-\s()]{7,20}$")


# ---------------------------------------------------------
# מודלים (Pydantic)
# ---------------------------------------------------------
class RegisterCredentials(BaseModel):
    full_name: str
    email: str
    password: str


class UserCredentials(BaseModel):
    email: str
    password: str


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


# ---------------------------------------------------------
# פונקציות עזר לאימות וולידציה
# ---------------------------------------------------------
def validate_email(email: str):
    if not EMAIL_REGEX.match(email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="כתובת האימייל אינה תקינה"
        )


def create_session_token(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    active_sessions[token] = int(user_id)
    return token


def get_current_user_id(authorization: Optional[str] = Header(default=None)) -> int:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="נדרשת התחברות למערכת כדי לגשת לפרופיל האישי."
        )

    token = authorization.replace("Bearer ", "", 1).strip()
    user_id = active_sessions.get(token)

    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="אסימון ההתחברות אינו תקין או פג תוקפו. יש להתחבר מחדש."
        )

    return int(user_id)


def validate_profile_data(payload: ProfileUpdateRequest) -> dict:
    full_name = payload.full_name.strip()
    email = payload.email.strip().lower()
    city = (payload.city or "").strip()
    phone = (payload.phone or "").strip()

    if len(full_name) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="השם המלא חייב להכיל לפחות 2 תווים."
        )

    validate_email(email)

    if city and len(city) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="שם העיר חייב להכיל לפחות 2 תווים."
        )

    if phone and not PHONE_REGEX.match(phone):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="מספר הטלפון אינו תקין (יש להזין 7-20 תווים, ספרות וסימנים מותרים בלבד)."
        )

    return {
        "full_name": full_name,
        "email": email,
        "city": city,
        "phone": phone,
    }


# ---------------------------------------------------------
# הרשמת משתמש חדש
# ---------------------------------------------------------
@app.post("/api/register")
def register(credentials: RegisterCredentials):
    full_name = credentials.full_name.strip()
    email = credentials.email.strip().lower()
    password = credentials.password

    if not full_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="נא להזין שם מלא"
        )

    validate_email(email)

    if len(password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="הסיסמה חייבת להכיל לפחות 8 תווים"
        )

    existing = (
        supabase.table("users")
        .select("id")
        .eq("email", email)
        .execute()
    )

    if existing.data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="האימייל כבר רשום במערכת"
        )

    password_hash = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    result = supabase.table("users").insert({
        "full_name": full_name,
        "email": email,
        "password_hash": password_hash
    }).execute()

    user_id = int(result.data[0]["id"])
    token = create_session_token(user_id)

    return {
        "message": "ההרשמה הושלמה בהצלחה!",
        "user_id": user_id,
        "token": token
    }


# ---------------------------------------------------------
# כניסת משתמש
# ---------------------------------------------------------
@app.post("/api/login")
def login(credentials: UserCredentials):
    email = credentials.email.strip().lower()
    password = credentials.password

    validate_email(email)

    result = (
        supabase.table("users")
        .select("*")
        .eq("email", email)
        .execute()
    )

    if not result.data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="מייל או סיסמה שגויים"
        )

    user = result.data[0]

    password_matches = bcrypt.checkpw(
        password.encode("utf-8"),
        user["password_hash"].encode("utf-8")
    )

    if not password_matches:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="מייל או סיסמה שגויים"
        )

    user_id = int(user["id"])
    token = create_session_token(user_id)

    return {
        "message": f"ברוך הבא, {user.get('full_name', email)}!",
        "user_id": user_id,
        "token": token
    }


# ---------------------------------------------------------
# GET /api/profile - שליפת פרטי הפרופיל של המשתמש המחובר (US 13)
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
                detail="לא נמצא פרופיל עבור המשתמש המחובר."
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
            detail="אירעה שגיאה בטעינת פרטי הפרופיל. נסו שוב."
        )


# ---------------------------------------------------------
# PATCH /api/profile - עדכון פרטי הפרופיל של המשתמש המחובר (US 13)
# ---------------------------------------------------------
@app.patch("/api/profile", response_model=ProfileResponse)
def update_my_profile(
    payload: ProfileUpdateRequest,
    current_user_id: int = Depends(get_current_user_id),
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
            detail='כתובת הדוא"ל שהוזנה כבר רשומה למשתמש אחר במערכת.'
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
                detail="לא ניתן לשמור את השינויים כרגע."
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
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="אירעה שגיאה בשמירת פרטי הפרופיל. נסו שוב."
        )


# בדיקת תקינות השרת
@app.get("/api/health")
def health_check():
    return {"status": "ok"}


@app.get("/api/hello/{name}")
def hello(name: str):
    return {"message": "hello", "name": name}