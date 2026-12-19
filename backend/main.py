"""Vercel FastAPI entrypoint. Local development uses app.main:app."""

from app.main import app

__all__ = ["app"]
