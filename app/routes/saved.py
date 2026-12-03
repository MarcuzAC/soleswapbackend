
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.deps import get_current_user
from app.supabase_client import get_supabase

router = APIRouter(prefix="/saved", tags=["saved"])


class SavedAdd(BaseModel):
    sneaker_id: str


@router.get("")
async def list_saved(user: dict = Depends(get_current_user)):
    """Return every sneaker the signed-in user has saved."""
    supabase = get_supabase()

    response = (
        supabase.table("saved_sneakers")
        .select(
            "id, created_at, "
            "sneaker:sneakers!saved_sneakers_sneaker_fk(*)"
        )
        .eq("user_id", user["id"])
        .order("created_at", desc=True)
        .execute()
    )

    return response.data


@router.post("", status_code=201)
async def save_sneaker(
    payload: SavedAdd,
    user: dict = Depends(get_current_user)
):
    """Save a sneaker. Idempotent — saving twice is a no-op."""
    supabase = get_supabase()

    existing = (
        supabase.table("sneakers")
        .select("id")
        .eq("id", payload.sneaker_id)
        .eq("status", "active")
        .execute()
    )

    if not existing.data:
        raise HTTPException(404, "Sneaker not available.")

    try:
        response = (
            supabase.table("saved_sneakers")
            .insert({
                "user_id": user["id"],
                "sneaker_id": payload.sneaker_id
            })
            .execute()
        )

    except Exception as e:
        if "duplicate" in str(e).lower() or "unique" in str(e).lower():
            return {"status": "already_saved"}

        raise HTTPException(400, f"Could not save: {e}")

    return response.data[0]


@router.delete("/{sneaker_id}", status_code=204)
async def unsave_sneaker(
    sneaker_id: str,
    user: dict = Depends(get_current_user)
):
    supabase = get_supabase()

    supabase.table("saved_sneakers").delete().eq(
        "user_id", user["id"]
    ).eq(
        "sneaker_id", sneaker_id
    ).execute()

    return None
