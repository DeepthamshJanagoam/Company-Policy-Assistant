"""ASGI entry point:  uvicorn app.main:app --port 8000
The application factory lives in app/factory.py so tests can build apps with their own settings."""
from app.factory import create_app

app = create_app()
