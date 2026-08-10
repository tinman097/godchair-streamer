"""Legacy entrypoint kept so `uvicorn api:app` keeps working."""

from app.main import app

__all__ = ["app"]
