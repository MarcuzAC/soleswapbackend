from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from app.deps import get_current_user
from app.supabase_client import get_supabase

router = APIRouter(prefix="/orders", tags=["orders"])


class OrderItemIn(BaseModel):
    sneaker_id: str


class OrderCreate(BaseModel):
    items: list[OrderItemIn]


@router.get("")
async def list_orders(user: dict = Depends(get_current_user)):
    """Return the signed-in user's orders with their items."""
    supabase = get_supabase()
    response = (
        supabase.table("orders")
        .select(
            "id, total_mwk, status, created_at, "
            "items:order_items(*, sneaker:sneakers(*))"
        )
        .eq("buyer_id", user["id"])
        .order("created_at", desc=True)
        .execute()
    )
    return response.data


@router.get("/{order_id}")
async def get_order(order_id: str, user: dict = Depends(get_current_user)):
    supabase = get_supabase()
    response = (
        supabase.table("orders")
        .select(
            "id, total_mwk, status, created_at, "
            "items:order_items(*, sneaker:sneakers(*))"
        )
        .eq("id", order_id)
        .eq("buyer_id", user["id"])
        .execute()
    )
    if not response.data:
        raise HTTPException(404, "Order not found.")
    return response.data[0]


@router.post("", status_code=201)
async def create_order(payload: OrderCreate, user: dict = Depends(get_current_user)):
    """
    Create an order for the given sneakers.

    Validates that each sneaker is active, computes total from current
    prices, inserts the order and its items, then clears the cart.
    Cash-on-delivery model — order starts at 'pending'.
    """
    if not payload.items:
        raise HTTPException(400, "Order must contain at least one item.")

    supabase = get_supabase()

    sneaker_ids = [item.sneaker_id for item in payload.items]
    sneakers_resp = (
        supabase.table("sneakers")
        .select("id, price_mwk, status")
        .in_("id", sneaker_ids)
        .execute()
    )
    sneakers = {row["id"]: row for row in sneakers_resp.data}

    for sid in sneaker_ids:
        if sid not in sneakers:
            raise HTTPException(404, f"Sneaker {sid} not found.")
        if sneakers[sid]["status"] != "active":
            raise HTTPException(400, f"Sneaker {sid} is no longer available.")

    total_mwk = sum(sneakers[sid]["price_mwk"] for sid in sneaker_ids)

    order_resp = (
        supabase.table("orders")
        .insert(
            {
                "buyer_id": user["id"],
                "total_mwk": total_mwk,
                "status": "pending",
            }
        )
        .execute()
    )
    if not order_resp.data:
        raise HTTPException(500, "Failed to create order.")

    order_id = order_resp.data[0]["id"]

    item_rows = [
        {
            "order_id": order_id,
            "sneaker_id": sid,
            "price_mwk": sneakers[sid]["price_mwk"],
        }
        for sid in sneaker_ids
    ]
    supabase.table("order_items").insert(item_rows).execute()

    supabase.table("cart_items").delete().eq("user_id", user["id"]).execute()

    return {
        "id": order_id,
        "total_mwk": total_mwk,
        "status": "pending",
        "item_count": len(sneaker_ids),
    }