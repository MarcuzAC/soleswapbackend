from supabase import create_client, Client
from app.config import settings

_public_client: Client | None = None
_admin_client: Client | None = None


def get_supabase() -> Client:
    """Public client — respects Row Level Security."""
    global _public_client
    if _public_client is None:
        _public_client = create_client(
            settings.SUPABASE_URL, settings.SUPABASE_PUBLISHABLE_KEY
        )
    return _public_client


def get_supabase_admin() -> Client:
    """Admin client — bypasses RLS. Never send this key to clients."""
    global _admin_client
    if _admin_client is None:
        _admin_client = create_client(
            settings.SUPABASE_URL, settings.SUPABASE_SECRET_KEY
        )
    return _admin_client