import logging
import sys
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel

router = APIRouter(prefix="/api", tags=["trips-catalog"])


def _get_main_module():
    main_mod = sys.modules.get("main")
    if main_mod is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="שירות השרת אינו זמין.",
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


def _try_get_current_user_id(request: Request) -> Optional[int]:
    """מחזיר user_id אם נשלח טוקן תקף, אחרת None (לקריאה ציבורית)."""
    authorization = request.headers.get("Authorization") or ""
    if not authorization.strip():
        return None
    main_mod = _get_main_module()
    if not hasattr(main_mod, "authenticated"):
        return None
    try:
        _, session = main_mod.authenticated(authorization)
        if hasattr(main_mod, "real_user_id"):
            return int(main_mod.real_user_id((authorization, session)))
        if session.get("user_id") is not None:
            return int(session["user_id"])
    except Exception:
        return None
    return None


class TripCatalogItem(BaseModel):
    id: int
    user_id: int
    title: str
    destination: str
    duration_value: int
    duration_unit: str
    transport: str
    trip_type: Optional[str] = None
    difficulty: Optional[str] = None
    is_public: bool = True
    is_fallback: bool = False
    stops_count: int = 0
    stops_preview: List[str] = []
    average_rating: float = 0.0
    reviews_count: int = 0
    created_at: Optional[str] = None


class TripCatalogResponse(BaseModel):
    total: int
    trips: List[TripCatalogItem]


class TripDetailResponse(TripCatalogItem):
    stops: List[Dict[str, Any]] = []


def _extract_stops_preview(stops: Any) -> tuple[int, List[str]]:
    if not isinstance(stops, list):
        return 0, []
    names: List[str] = []
    for item in stops:
        if isinstance(item, dict):
            name = item.get("name") or item.get("location_name")
            if name:
                names.append(str(name))
    return len(stops), names[:3]


def _duration_to_hours(item: TripCatalogItem) -> float:
    unit = (item.duration_unit or "").strip().lower()
    if unit in ("days", "day", "ימים", "יום"):
        return float(item.duration_value) * 24.0
    if unit in ("weeks", "week", "שבועות", "שבוע"):
        return float(item.duration_value) * 24.0 * 7.0
    return float(item.duration_value)


def _load_reviews_stats(db, trip_ids: List[int]) -> Dict[int, tuple[float, int]]:
    if not trip_ids:
        return {}
    try:
        res = (
            db.table("trip_reviews")
            .select("trip_id,rating")
            .in_("trip_id", trip_ids)
            .execute()
        )
    except Exception as e:
        logging.warning(f"⚠️ Failed loading review stats for catalog: {e}")
        return {}

    buckets: Dict[int, List[int]] = {}
    for row in res.data or []:
        tid = row.get("trip_id")
        rating = row.get("rating")
        if tid is None or rating is None:
            continue
        buckets.setdefault(int(tid), []).append(int(rating))

    stats: Dict[int, tuple[float, int]] = {}
    for tid, ratings in buckets.items():
        avg = round(sum(ratings) / len(ratings), 2)
        stats[tid] = (avg, len(ratings))
    return stats


def _row_to_catalog_item(row: Dict[str, Any], rating_stat: tuple[float, int]) -> TripCatalogItem:
    stops = row.get("stops") if isinstance(row.get("stops"), list) else []
    stops_count, stops_preview = _extract_stops_preview(stops)
    avg_rating, reviews_count = rating_stat
    destination = str(row.get("destination") or "")
    title = (row.get("title") or "").strip() or f"מסלול ב{destination}"

    return TripCatalogItem(
        id=int(row["id"]),
        user_id=int(row["user_id"]),
        title=title,
        destination=destination,
        duration_value=int(row["duration_value"]),
        duration_unit=str(row["duration_unit"]),
        transport=str(row["transport"]),
        trip_type=row.get("trip_type"),
        difficulty=row.get("difficulty"),
        is_public=bool(row.get("is_public", False)),
        is_fallback=bool(row.get("is_fallback", False)),
        stops_count=stops_count,
        stops_preview=stops_preview,
        average_rating=avg_rating,
        reviews_count=reviews_count,
        created_at=row.get("created_at"),
    )


@router.get("/trips/public", response_model=TripCatalogResponse)
def list_public_trips(
    q: Optional[str] = Query(default=None),
    destination: Optional[str] = Query(default=None),
    trip_type: Optional[str] = Query(default=None),
    difficulty: Optional[str] = Query(default=None),
    duration_unit: Optional[str] = Query(default=None),
    max_duration: Optional[int] = Query(default=None, ge=1),
    min_rating: Optional[float] = Query(default=None, ge=0, le=5),
    sort: str = Query(default="newest"),
):
    """מאגר מסלולים ציבוריים בלבד עם חיפוש, סינון ומיון."""
    db = _get_supabase()
    try:
        query = db.table("trips").select("*").eq("is_public", True)
        if destination and destination.strip():
            query = query.ilike("destination", f"%{destination.strip()}%")
        if trip_type and trip_type.strip():
            query = query.eq("trip_type", trip_type.strip())
        if difficulty and difficulty.strip():
            query = query.eq("difficulty", difficulty.strip())
        if duration_unit and duration_unit.strip():
            query = query.eq("duration_unit", duration_unit.strip())
        if max_duration is not None:
            query = query.lte("duration_value", max_duration)

        res = query.order("created_at", desc=True).execute()
    except Exception as e:
        logging.error(f"❌ Failed loading public trips catalog: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="שגיאה בטעינת מאגר המסלולים הציבוריים.",
        )

    rows = res.data or []
    trip_ids = [int(r["id"]) for r in rows if r.get("id") is not None]
    stats = _load_reviews_stats(db, trip_ids)

    items = [_row_to_catalog_item(r, stats.get(int(r["id"]), (0.0, 0))) for r in rows]

    # חיפוש חופשי בשם מסלול, יעד או תחנות/אטרקציות
    if q and q.strip():
        needle = q.strip().lower()
        filtered: List[TripCatalogItem] = []
        for row, item in zip(rows, items):
            stops_text = ""
            if isinstance(row.get("stops"), list):
                stops_text = " ".join(
                    str(s.get("name", "")) + " " + str(s.get("description", ""))
                    for s in row["stops"]
                    if isinstance(s, dict)
                ).lower()
            haystack = f"{item.title.lower()} {item.destination.lower()} {stops_text}"
            if needle in haystack:
                filtered.append(item)
        items = filtered

    if min_rating is not None and min_rating > 0:
        items = [item for item in items if item.average_rating >= min_rating]

    if sort == "rating":
        items.sort(key=lambda x: (x.average_rating, x.reviews_count, x.id), reverse=True)
    elif sort == "duration_asc":
        items.sort(key=lambda x: (_duration_to_hours(x), x.id))
    elif sort == "duration_desc":
        items.sort(key=lambda x: (-_duration_to_hours(x), -x.id))
    else:
        items.sort(key=lambda x: x.created_at or "", reverse=True)

    return TripCatalogResponse(total=len(items), trips=items)


@router.get("/trips/{trip_id}", response_model=TripDetailResponse)
def get_trip_details(trip_id: int, request: Request):
    """החזרת פרטי מסלול (ציבורי לכולם, או פרטי לבעלים בלבד)."""
    db = _get_supabase()
    try:
        res = db.table("trips").select("*").eq("id", trip_id).execute()
    except Exception as e:
        logging.error(f"❌ Failed loading trip_id={trip_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="שגיאה בטעינת פרטי המסלול.",
        )

    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="המסלול לא נמצא.",
        )

    row = res.data[0]
    is_public = bool(row.get("is_public", False))
    current_user_id = _try_get_current_user_id(request)
    is_owner = current_user_id is not None and int(row["user_id"]) == int(current_user_id)

    if not is_public and not is_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="אין גישה למסלול פרטי של משתמש אחר.",
        )

    stats = _load_reviews_stats(db, [int(row["id"])])
    base = _row_to_catalog_item(row, stats.get(int(row["id"]), (0.0, 0)))
    stops = row.get("stops") if isinstance(row.get("stops"), list) else []

    return TripDetailResponse(**base.model_dump(), stops=stops)
