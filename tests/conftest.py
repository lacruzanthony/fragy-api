import os

# Importing the app creates the Supabase and AI clients from the settings.
# Environment variables take priority over .env, so tests never see real
# credentials, and nothing here can reach the real services.
os.environ.update(
    {
        "SUPABASE_URL": "http://supabase.test",
        "SUPABASE_KEY": "test-supabase-key",
        "AI_PROVIDER": "openrouter",
        "AI_API_KEY": "test-gemini-key",
        "OPENROUTER_API_KEY": "test-openrouter-key",
    }
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.api.routes import perfumes as perfumes_route  # noqa: E402
from app.main import app  # noqa: E402
from app.services import recognition  # noqa: E402

from .fakes import FakeSupabase, FakeVision  # noqa: E402


@pytest.fixture
def db(monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr(recognition, "supabase_client", fake)
    monkeypatch.setattr(perfumes_route, "supabase_client", fake)
    return fake


@pytest.fixture
def vision(monkeypatch):
    fake = FakeVision()
    monkeypatch.setattr(recognition, "_vision", fake)
    return fake


@pytest.fixture
def client(db, vision):
    return TestClient(app)
