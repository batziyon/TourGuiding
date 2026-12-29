import logging
import sys
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api", tags=["reviews"])


# ---------------------------------------------------------
# גישה לתלויות מתוך main (למניעת circular import)
# ---------------------------------------------------------
def _get_main_module():
    main_mod = sys.modules.get("main")
    if main_mod is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="מנגנון האימות אינו זמין.",
        )
    return main_mod


def _get_supabase():
    main_mod = _get_main_module()
    if not hasattr(main_mod, "supabase"):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="חיבור מסד הנתונים אינו זמין.",
        )
    return main_mod.supabase


def _auth_dependency(request: Request) -> int:
    main_mod = _get_main_module()
    if not hasattr(main_mod, "authenticated"):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="מנגנון האימות אינו זמין.",
        )

    authorization = request.headers.get("Authorization") or ""
    _, session = main_mod.authenticated(authorization)

    if hasattr(main_mod, "real_user_id"):
        return main_mod.real_user_id((authorization, session))

    if session.get("demo"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="לא ניתן לפרסם או לערוך ביקורות בחשבון הדגמה.",
        )

    return int(session["user_id"])


# ---------------------------------------------------------
# מודלים (Pydantic)
# ---------------------------------------------------------
class ReviewUpsertRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    review_text: Optional[str] = Field(default="", max_length=2000)


class ReviewUpdateRequest(BaseModel):
    rating: Optional[int] = Field(default=None, ge=1, le=5)
    review_text: Optional[str] = Field(default=None, max_length=2000)


class ReviewItem(BaseModel):
    id: int
    trip_id: int
    user_id: int
    rating: int
    review_text: str
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class TripReviewsResponse(BaseModel):
    trip_id: int
    average_rating: float
    reviews_count: int
    reviews: List[ReviewItem]


# ---------------------------------------------------------
# פונקציות עזר (Auth & Ownership + חישוב ממוצע)
# ---------------------------------------------------------
def _get_owned_review(review_id: int, current_user_id: int) -> dict:
    db = _get_supabase()
    try:
        res = (
            db.table("trip_reviews")
            .select("*")
            .eq("id", review_id)
            .execute()
        )
    except Exception as e:
        logging.error(f"❌ Failed fetching review_id={review_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="שגיאה בטעינת הביקורת.",
        )

    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="הביקורת לא נמצאה.",
        )

    review = res.data[0]
    if int(review["user_id"]) != int(current_user_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="אין לך הרשאה לערוך או למחוק ביקורת של משתמש אחר.",
        )
    return review


def _build_reviews_summary_from_rows(trip_id: int, rows: list) -> TripReviewsResponse:
    count = len(rows)
    avg = round(sum(int(r["rating"]) for r in rows) / count, 2) if count else 0.0

    return TripReviewsResponse(
        trip_id=trip_id,
        average_rating=avg,
        reviews_count=count,
        reviews=[ReviewItem(**r) for r in rows],
    )


def _build_trip_reviews_summary(trip_id: int) -> TripReviewsResponse:
    db = _get_supabase()
    try:
        res = (
            db.table("trip_reviews")
            .select("*")
            .eq("trip_id", trip_id)
            .order("created_at", desc=True)
            .execute()
        )
    except Exception as e:
        logging.error(f"❌ Failed fetching reviews for trip_id={trip_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="שגיאה בטעינת הביקורות.",
        )

    return _build_reviews_summary_from_rows(trip_id, res.data or [])


# ---------------------------------------------------------
# Endpoints
# ---------------------------------------------------------
@router.get("/destinations/{destination}/reviews", response_model=TripReviewsResponse)
def get_destination_reviews(destination: str):
    """קריאה ציבורית של כל הדירוגים והביקורות עבור יעד מסוים."""
    db = _get_supabase()
    clean_destination = destination.strip()
    if not clean_destination:
        return TripReviewsResponse(
            trip_id=0,
            average_rating=0.0,
            reviews_count=0,
            reviews=[],
        )

    try:
        trips_res = (
            db.table("trips")
            .select("id")
            .eq("destination", clean_destination)
            .execute()
        )
        trip_ids = [
            int(row["id"])
            for row in (trips_res.data or [])
            if row.get("id") is not None
        ]
        if not trip_ids:
            return TripReviewsResponse(
                trip_id=0,
                average_rating=0.0,
                reviews_count=0,
                reviews=[],
            )

        reviews_res = (
            db.table("trip_reviews")
            .select("*")
            .in_("trip_id", trip_ids)
            .order("created_at", desc=True)
            .execute()
        )
    except Exception as e:
        logging.error(
            f"❌ Failed fetching reviews for destination={clean_destination}: {e}",
            exc_info=True,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="שגיאה בטעינת הביקורות ליעד.",
        )

    return _build_reviews_summary_from_rows(trip_ids[-1], reviews_res.data or [])


@router.get("/trips/{trip_id}/reviews", response_model=TripReviewsResponse)
def get_trip_reviews(trip_id: int):
    """קריאה ציבורית של דירוגים, ביקורות וממוצע למסלול."""
    return _build_trip_reviews_summary(trip_id)


@router.post("/trips/{trip_id}/reviews", response_model=ReviewItem)
def create_or_update_trip_review(
    trip_id: int,
    payload: ReviewUpsertRequest,
    current_user_id: int = Depends(_auth_dependency),
):
    """יצירה או עדכון של דירוג/ביקורת למשתמש המחובר בלבד."""
    db = _get_supabase()
    row = {
        "trip_id": trip_id,
        "user_id": current_user_id,
        "rating": payload.rating,
        "review_text": (payload.review_text or "").strip(),
    }
    try:
        res = (
            db.table("trip_reviews")
            .upsert(row, on_conflict="trip_id,user_id")
            .execute()
        )
    except Exception as e:
        logging.error(
            f"❌ Failed saving review for trip_id={trip_id}, user_id={current_user_id}: {e}",
            exc_info=True,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="שמירת הדירוג והביקורת נכשלה. נסו שוב.",
        )

    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="שמירת הדירוג והביקורת נכשלה. נסו שוב.",
        )

    return ReviewItem(**res.data[0])


@router.patch("/reviews/{review_id}", response_model=ReviewItem)
def update_review(
    review_id: int,
    payload: ReviewUpdateRequest,
    current_user_id: int = Depends(_auth_dependency),
):
    """עריכת ביקורת קיימת (רק על ידי הבעלים)."""
    _get_owned_review(review_id, current_user_id)
    db = _get_supabase()

    updates = {}
    if payload.rating is not None:
        updates["rating"] = payload.rating
    if payload.review_text is not None:
        updates["review_text"] = payload.review_text.strip()

    if not updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="לא נשלחו שדות לעדכון.",
        )

    try:
        res = (
            db.table("trip_reviews")
            .update(updates)
            .eq("id", review_id)
            .execute()
        )
    except Exception as e:
        logging.error(f"❌ Failed updating review_id={review_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="עדכון הביקורת נכשל. נסו שוב.",
        )

    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="עדכון הביקורת נכשל. נסו שוב.",
        )

    return ReviewItem(**res.data[0])


@router.delete("/reviews/{review_id}")
def delete_review(
    review_id: int,
    current_user_id: int = Depends(_auth_dependency),
):
    """מחיקת ביקורת (רק על ידי הבעלים)."""
    _get_owned_review(review_id, current_user_id)
    db = _get_supabase()

    try:
        db.table("trip_reviews").delete().eq("id", review_id).execute()
    except Exception as e:
        logging.error(f"❌ Failed deleting review_id={review_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="מחיקת הביקורת נכשלה. נסו שוב.",
        )

    return {"message": "הביקורת נמחקה בהצלחה."}
