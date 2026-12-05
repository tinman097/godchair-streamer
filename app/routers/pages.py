from pathlib import Path

from fastapi import APIRouter, Cookie, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse

from app.config import VAULT_ENABLED, VAULT_KEY_CODE

router = APIRouter(tags=["pages"])

TEMPLATES_DIR = Path(__file__).resolve().parent.parent.parent / "templates"


def render(name: str) -> str:
    path = TEMPLATES_DIR / name
    if not path.exists():
        raise HTTPException(status_code=404, detail="Page not found")
    return path.read_text(encoding="utf-8")


@router.get("/", response_class=HTMLResponse)
async def home_page() -> str:
    return render("index.html")


@router.get("/browse", response_class=HTMLResponse)
@router.get("/search", response_class=HTMLResponse)
@router.get("/watchlist", response_class=HTMLResponse)
async def spa_page() -> str:
    return render("index.html")


@router.get("/category/{media_type}", response_class=HTMLResponse)
async def category_page(media_type: str) -> str:
    if media_type not in {"anime", "movie", "tv"}:
        raise HTTPException(status_code=404, detail="Unknown media type")
    return render("index.html")


@router.get("/title/{media_type}/{media_id}", response_class=HTMLResponse)
async def title_page(media_type: str, media_id: str) -> str:
    return render("index.html")


@router.get("/gate/unlock/{secret_pass}")
async def unlock_vault(secret_pass: str) -> RedirectResponse:
    if not VAULT_ENABLED or secret_pass != VAULT_KEY_CODE:
        raise HTTPException(status_code=404, detail="Not Found")
    response = RedirectResponse(url="/", status_code=303)
    response.set_cookie(
        key="godchair_adult",
        value="1",
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=60 * 60 * 24 * 30,
    )
    return response


@router.get("/gate/lock")
async def lock_vault() -> RedirectResponse:
    response = RedirectResponse(url="/", status_code=303)
    response.delete_cookie("godchair_adult")
    return response


@router.get("/api/session")
async def session_state(godchair_adult: str | None = Cookie(None)) -> dict[str, bool]:
    return {"adult_unlocked": VAULT_ENABLED and godchair_adult == "1"}
