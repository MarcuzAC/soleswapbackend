from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr
from app.supabase_client import get_supabase

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    name: str
    email: EmailStr
    phone: str
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


@router.post("/register", status_code=201)
async def register(payload: RegisterRequest):
    supabase = get_supabase()

    try:
        response = supabase.auth.sign_up(
            {
                "email": payload.email,
                "password": payload.password,
                "options": {
                    "data": {"name": payload.name, "phone": payload.phone}
                },
            }
        )
    except Exception as e:
        print(f"[REGISTER ERROR] {type(e).__name__}: {e}")
        msg = str(e).lower()
        if "already" in msg or "exists" in msg:
            raise HTTPException(400, "An account with this email already exists.")
        if "password" in msg:
            raise HTTPException(400, "Password does not meet requirements.")
        raise HTTPException(400, f"Registration failed: {e}")

    if response.user is None:
        raise HTTPException(400, "Registration failed.")

    if response.session is None:
        raise HTTPException(
            201,
            "Account created. Please confirm your email before signing in.",
        )

    return {
        "access_token": response.session.access_token,
        "refresh_token": response.session.refresh_token,
        "user": {
            "id": response.user.id,
            "email": response.user.email,
            "name": payload.name,
        },
    }


@router.post("/login")
async def login(payload: LoginRequest):
    supabase = get_supabase()

    try:
        response = supabase.auth.sign_in_with_password(
            {"email": payload.email, "password": payload.password}
        )
    except Exception as e:
        print(f"[LOGIN ERROR] {type(e).__name__}: {e}")
        raise HTTPException(401, "Invalid email or password.")

    if response.session is None or response.user is None:
        raise HTTPException(401, "Invalid email or password.")

    meta = response.user.user_metadata or {}
    return {
        "access_token": response.session.access_token,
        "refresh_token": response.session.refresh_token,
        "user": {
            "id": response.user.id,
            "email": response.user.email,
            "name": meta.get("name", ""),
        },
    }


@router.post("/refresh")
async def refresh(payload: RefreshRequest):
    supabase = get_supabase()
    try:
        response = supabase.auth.refresh_session(payload.refresh_token)
    except Exception as e:
        print(f"[REFRESH ERROR] {type(e).__name__}: {e}")
        raise HTTPException(401, "Invalid refresh token.")

    if response.session is None:
        raise HTTPException(401, "Invalid refresh token.")

    return {
        "access_token": response.session.access_token,
        "refresh_token": response.session.refresh_token,
    }