import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Application configuration loaded from environment variables."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-in-production")
    FLASK_ENV = os.getenv("FLASK_ENV", "production")

    # Upload validation limits
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_UPLOAD_MB", "5")) * 1024 * 1024
    ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
    ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}

    # External service keys (server-side only, never exposed to frontend)
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()

    SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
    SUPABASE_KEY = os.getenv("SUPABASE_KEY", "").strip()

    # Store API mode: strictly demo unless authorized live access is configured
    USE_LIVE_STORE_APIS = os.getenv("USE_LIVE_STORE_APIS", "false").lower() == "true"

    @classmethod
    def service_status(cls) -> dict:
        """Return non-sensitive readiness flags for the UI and health endpoint."""
        return {
            "gemini_configured": bool(cls.GEMINI_API_KEY),
            "supabase_configured": bool(cls.SUPABASE_URL and cls.SUPABASE_KEY),
            "live_store_apis_enabled": cls.USE_LIVE_STORE_APIS,
            "mode": "live" if cls.USE_LIVE_STORE_APIS else "demo",
        }
