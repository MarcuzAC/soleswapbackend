from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from app.deps import get_current_user
from app.supabase_client import get_supabase

router = APIRouter(prefix="/sneakers", tags=["sneakers"])


class SneakerCreate(BaseModel):
    name: str
    brand: str
    size: str
    condition: str
    price_mwk: int
    image_path: str | None = None


def _shape(row: dict) -> dict:
    """Normalise a sneakers row (with joined images) into the shape the app expects."""
    images = row.get("images") or []
    images_sorted = sorted(images, key=lambda i: i.get("sort_order", 0))
    return {
        "id": row["id"],
        "seller_id": row["seller_id"],
        "name": row["name"],
        "brand": row["brand"],
        "size": row["size"],
        "condition": row["condition"],
        "price_mwk": row["price_mwk"],
        "status": row["status"],
        "created_at": row.get("created_at"),
        "image_path": row.get("image_path"),
        "images": [
            {"path": img["image_path"], "sort_order": img.get("sort_order", 0)}
            for img in images_sorted
        ],
    }


@router.get("")
async def list_sneakers():
    supabase = get_supabase()
    response = (
        supabase.table("sneakers")
        .select("*, images:sneaker_images(image_path, sort_order)")
        .eq("status", "active")
        .order("created_at", desc=True)
        .execute()
    )
    return [_shape(row) for row in response.data]


@router.get("/{sneaker_id}")
async def get_sneaker(sneaker_id: str):
    supabase = get_supabase()
    response = (
        supabase.table("sneakers")
        .select("*, images:sneaker_images(image_path, sort_order)")
        .eq("id", sneaker_id)
        .execute()
    )
    if not response.data:
        raise HTTPException(404, "Sneaker not found")
    return _shape(response.data[0])


@router.post("", status_code=201)
async def create_sneaker(
    payload: SneakerCreate,
    user: dict = Depends(get_current_user),
):
    supabase = get_supabase()
    response = (
        supabase.table("sneakers")
        .insert(
            {
                "name": payload.name,
                "brand": payload.brand,
                "size": payload.size,
                "condition": payload.condition,
                "price_mwk": payload.price_mwk,
                "image_path": payload.image_path,
                "seller_id": user["id"],
                "status": "pending_verification",
            }
        )
        .execute()
    )
    return response.data[0]