
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.deps import get_current_user
from app.supabase_client import get_supabase

router = APIRouter(prefix="/cart", tags=["cart"])


class CartAdd(BaseModel):
    sneaker_id: str


@router.get("")
async def list_cart(user: dict = Depends(get_current_user)):
    """Return the cart items for the signed-in user, each with the full sneaker."""
    supabase = get_supabase()

    response = (
        supabase.table("cart_items")
        .select(
            "id, created_at, "
            "sneaker:sneakers!cart_items_sneaker_fk(*)"
        )
        .eq("user_id", user["id"])
        .order("created_at", desc=True)
        .execute()
    )

    return response.data


@router.post("", status_code=201)
async def add_to_cart(
    payload: CartAdd,
    user: dict = Depends(get_current_user)
):
    """Add a sneaker to the cart. Idempotent — adding twice is a no-op."""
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
            supabase.table("cart_items")
            .insert({
                "user_id": user["id"],
                "sneaker_id": payload.sneaker_id
            })
            .execute()
        )

    except Exception as e:
        if "duplicate" in str(e).lower() or "unique" in str(e).lower():
            return {"status": "already_in_cart"}

        raise HTTPException(400, f"Could not add to cart: {e}")

    return response.data[0]


@router.delete("/{sneaker_id}", status_code=204)
async def remove_from_cart(
    sneaker_id: str,
    user: dict = Depends(get_current_user)
):
    """Remove a sneaker from the signed-in user's cart."""
    supabase = get_supabase()

    supabase.table("cart_items").delete().eq(
        "user_id", user["id"]
    ).eq(
        "sneaker_id", sneaker_id
    ).execute()

    return None
