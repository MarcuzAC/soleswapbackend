from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from app.deps import get_current_user
from app.supabase_client import get_supabase_admin

router = APIRouter(prefix="/uploads", tags=["uploads"])

MAX_BYTES = 5 * 1024 * 1024


@router.post("/sneaker-photo")
async def upload_sneaker_photo(
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(400, "File must be an image.")

    contents = await file.read()
    if len(contents) > MAX_BYTES:
        raise HTTPException(400, "Image must be under 5MB.")

    path = f"{user['id']}/{file.filename}"
    admin = get_supabase_admin()

    try:
        admin.storage.from_("sneaker-photos").upload(
            path=path,
            file=contents,
            file_options={
                "content-type": file.content_type,
                "upsert": "true",
            },
        )
    except Exception as e:
        raise HTTPException(500, f"Upload failed: {str(e)}")

    public_url = admin.storage.from_("sneaker-photos").get_public_url(path)
    return {"path": path, "url": public_url}