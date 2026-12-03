import logging
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from app.deps import get_current_user
from app.supabase_client import get_supabase, get_supabase_admin

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/reviews", tags=["reviews"])

MAX_PAGE_SIZE = 100
DEFAULT_PAGE_SIZE = 20


class ReviewCreate(BaseModel):
    sneaker_id: UUID
    order_item_id: UUID
    rating: int = Field(ge=1, le=5)
    comment: str = Field(min_length=1, max_length=2000)

    @field_validator("comment")
    @classmethod
    def strip_and_validate_comment(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Comment cannot be empty or whitespace.")
        return v


class ReviewUpdate(BaseModel):
    rating: Optional[int] = Field(default=None, ge=1, le=5)
    comment: Optional[str] = Field(default=None, min_length=1, max_length=2000)

    @field_validator("comment")
    @classmethod
    def strip_and_validate_comment(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError("Comment cannot be empty or whitespace.")
        return v


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_unique_violation(exc: Exception) -> bool:
    """Robustly detect a Postgres unique-constraint violation (23505)."""
    # postgrest-py raises APIError with .code on newer versions
    code = getattr(exc, "code", None)
    if code == "23505":
        return True

    # Fall back to inspecting the message — but require the SQLSTATE, not
    # the generic word "unique", to avoid false positives.
    msg = str(exc)
    return "23505" in msg or "duplicate key value violates unique constraint" in msg.lower()


def _generic_db_error(context: str, exc: Exception) -> HTTPException:
    logger.exception("Database error during %s: %s", context, exc)
    return HTTPException(500, "Something went wrong. Please try again.")


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.post("", status_code=201)
async def create_review(
    payload: ReviewCreate,
    user: dict = Depends(get_current_user),
):
    """Submit a review for a sneaker purchased in a delivered order."""

    supabase = get_supabase_admin()

    try:
        item_response = (
            supabase.table("order_items")
            .select(
                "id, sneaker_id, "
                "order:orders!order_items_order_id_fkey(buyer_id, status)"
            )
            .eq("id", str(payload.order_item_id))
            .execute()
        )
    except Exception as exc:
        raise _generic_db_error("order_item lookup", exc)

    if not item_response.data:
        raise HTTPException(404, "Purchased item not found.")

    item = item_response.data[0]
    order = item.get("order")

    if item["sneaker_id"] != str(payload.sneaker_id):
        raise HTTPException(400, "Sneaker does not match this purchase.")

    if not order or order["buyer_id"] != user["id"]:
        raise HTTPException(403, "You cannot review this purchase.")

    if order["status"] != "delivered":
        raise HTTPException(
            400,
            "You can only review sneakers from delivered orders.",
        )

    try:
        response = (
            supabase.table("reviews")
            .insert(
                {
                    "sneaker_id": str(payload.sneaker_id),
                    "user_id": user["id"],
                    "order_item_id": str(payload.order_item_id),
                    "rating": payload.rating,
                    "comment": payload.comment,  # already stripped by validator
                }
            )
            .execute()
        )
    except Exception as exc:
        if _is_unique_violation(exc):
            raise HTTPException(
                409, "You have already reviewed this purchase."
            )
        raise _generic_db_error("review insert", exc)

    if not response.data:
        logger.error("Review insert returned no data for user=%s", user["id"])
        raise HTTPException(500, "Review could not be saved.")

    return response.data[0]


@router.get("/{sneaker_id}/summary")
async def review_summary(sneaker_id: UUID):
    """Return average rating and total number of reviews."""

    supabase = get_supabase()

    # Aggregate in the database — do NOT pull every row into Python.
    # Requires an RPC function, e.g.:
    #
    #   create or replace function sneaker_review_summary(p_sneaker_id uuid)
    #   returns table (average_rating numeric, review_count bigint)
    #   language sql stable as $$
    #     select coalesce(avg(rating), 0)::numeric(3,1), count(*)
    #     from reviews where sneaker_id = p_sneaker_id;
    #   $$;
    try:
        response = supabase.rpc(
            "sneaker_review_summary",
            {"p_sneaker_id": str(sneaker_id)},
        ).execute()
    except Exception as exc:
        raise _generic_db_error("review summary", exc)

    row = (response.data or [{}])[0] if response.data else {}
    avg = row.get("average_rating")
    count = row.get("review_count", 0) or 0

    return {
        "sneaker_id": str(sneaker_id),
        "average_rating": round(float(avg), 1) if avg is not None else 0.0,
        "review_count": int(count),
    }


@router.get("/{sneaker_id}")
async def list_reviews(
    sneaker_id: UUID,
    limit: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(0, ge=0),
):
    """Return paginated reviews for a particular sneaker."""

    supabase = get_supabase()

    try:
        response = (
            supabase.table("reviews")
            .select(
                "id, sneaker_id, user_id, rating, comment, created_at",
                count="exact",
            )
            .eq("sneaker_id", str(sneaker_id))
            .order("created_at", desc=True)
            .range(offset, offset + limit - 1)
            .execute()
        )
    except Exception as exc:
        raise _generic_db_error("list reviews", exc)

    total = response.count if response.count is not None else len(response.data or [])

    return {
        "items": response.data or [],
        "limit": limit,
        "offset": offset,
        "total": total,
    }


@router.patch("/{review_id}")
async def update_review(
    review_id: UUID,
    payload: ReviewUpdate,
    user: dict = Depends(get_current_user),
):
    """Edit your own review. At least one field must be provided."""

    if payload.rating is None and payload.comment is None:
        raise HTTPException(400, "Nothing to update.")

    supabase = get_supabase_admin()

    try:
        existing = (
            supabase.table("reviews")
            .select("id, user_id")
            .eq("id", str(review_id))
            .execute()
        )
    except Exception as exc:
        raise _generic_db_error("review ownership lookup", exc)

    if not existing.data:
        raise HTTPException(404, "Review not found.")

    if existing.data[0]["user_id"] != user["id"]:
        raise HTTPException(403, "You can only edit your own reviews.")

    update_fields = {
        k: v for k, v in payload.model_dump(exclude_unset=True).items() if v is not None
    }

    try:
        response = (
            supabase.table("reviews")
            .update(update_fields)
            .eq("id", str(review_id))
            .eq("user_id", user["id"])  # defense in depth
            .execute()
        )
    except Exception as exc:
        raise _generic_db_error("review update", exc)

    if not response.data:
        raise HTTPException(404, "Review not found.")

    return response.data[0]


@router.delete("/{review_id}", status_code=204)
async def delete_review(
    review_id: UUID,
    user: dict = Depends(get_current_user),
):
    """Delete your own review."""

    supabase = get_supabase_admin()

    try:
        existing = (
            supabase.table("reviews")
            .select("id, user_id")
            .eq("id", str(review_id))
            .execute()
        )
    except Exception as exc:
        raise _generic_db_error("review ownership lookup", exc)

    if not existing.data:
        raise HTTPException(404, "Review not found.")

    if existing.data[0]["user_id"] != user["id"]:
        raise HTTPException(403, "You can only delete your own reviews.")

    try:
        supabase.table("reviews").delete().eq("id", str(review_id)).eq(
            "user_id", user["id"]
        ).execute()
    except Exception as exc:
        raise _generic_db_error("review delete", exc)

    return None