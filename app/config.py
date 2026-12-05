import os

APP_NAME = "Godchair"

# Optional TMDB credentials. Movies/TV endpoints degrade gracefully when unset.
TMDB_API_KEY = os.getenv("TMDB_API_KEY", "").strip()
TMDB_BASE_URL = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p"

ANILIST_URL = "https://graphql.anilist.co"

HTTP_TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "15"))
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "300"))

# Legacy hidden-vault gate. Override in production via environment.
VAULT_KEY_CODE = os.getenv("VAULT_KEY_CODE", "shadow-monarch-access")
VAULT_ENABLED = os.getenv("VAULT_ENABLED", "false").lower() in {"1", "true", "yes"}


def tmdb_enabled() -> bool:
    return bool(TMDB_API_KEY)


def tmdb_image(path: str | None, size: str = "w500") -> str | None:
    if not path:
        return None
    return f"{TMDB_IMAGE_BASE}/{size}{path}"
