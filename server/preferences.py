import os
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import List
import httpx
from supabase import create_client, Client

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")


def _disable_httpx_ssl_verify_globally():
    orig_init = httpx.Client.__init__
    orig_async_init = httpx.AsyncClient.__init__

    def patched_init(self, *args, **kwargs):
        kwargs["verify"] = False
        return orig_init(self, *args, **kwargs)

    def patched_async_init(self, *args, **kwargs):
        kwargs["verify"] = False
        return orig_async_init(self, *args, **kwargs)

    httpx.Client.__init__ = patched_init
    httpx.AsyncClient.__init__ = orig_async_init


def _build_supabase_client() -> Client:
    ssl_verify_env = os.getenv("SUPABASE_SSL_VERIFY", "true").lower()
    if ssl_verify_env in ("0", "false", "no"):
        _disable_httpx_ssl_verify_globally()
    return create_client(SUPABASE_URL, SUPABASE_KEY)


supabase: Client = _build_supabase_client()

router = APIRouter(prefix="/api/users/me", tags=["Preferences"])

MAX_INTERESTS = 5


class PreferencesPayload(BaseModel):
    pace: str = Field(..., min_length=1)
    interests: List[str] = Field(..., min_length=1, max_length=MAX_INTERESTS)
    transport: str = Field(..., min_length=1)
    budget: str = Field(..., min_length=1)
    accessibility: str = Field(..., min_length=1)


# החליפי בפונקציה שמחזירה את המשתמש המחובר אצלכן בפרויקט
def get_current_user_id() -> int:
    return 1  # זמני לבדיקה — חייב להיות id שקיים בטבלת users!


@router.get("/preferences")
def get_preferences(user_id: int = Depends(get_current_user_id)):
    res = (
        supabase.table("user_preferences")
        .select("*")
        .eq("user_id", user_id)
        .execute()
    )
    if res.data:
        return res.data[0]
    return {
        "user_id": user_id,
        "pace": "בינוני",
        "interests": [],
        "transport": "רכב",
        "budget": "בינוני",
        "accessibility": "ללא דרישות מיוחדות",
    }


@router.put("/preferences")
def save_preferences(
    payload: PreferencesPayload,
    user_id: int = Depends(get_current_user_id),
):
    if len(payload.interests) == 0:
        raise HTTPException(
            status_code=400, detail="יש לבחור לפחות תחום עניין אחד."
        )
    if len(payload.interests) > MAX_INTERESTS:
        raise HTTPException(
            status_code=400,
            detail=f"ניתן לבחור עד {MAX_INTERESTS} תחומי עניין בלבד.",
        )

    data = {"user_id": user_id, **payload.model_dump()}
    res = (
        supabase.table("user_preferences")
        .upsert(data, on_conflict="user_id")
        .execute()
    )
    return {"status": "saved", "data": res.data}
