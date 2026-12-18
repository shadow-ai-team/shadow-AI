"""Test setup: every test gets a fresh in-memory database."""
import os

os.environ.setdefault("SERVER_PEPPER", "test-pepper-not-secret")
# v2 (C14): console tokens for the tests (fake, only used here)
ADMIN = "test-admin-token-0123456789abcdefghijklmn"
VIEWER = "test-viewer-token-0123456789abcdefghijklm"
os.environ["ADMIN_TOKEN"] = ADMIN
os.environ["VIEWER_TOKEN"] = VIEWER

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app import models  # noqa: F401
from app.db import get_session
from app.main import app
from app.ratelimit import limiter


@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    app.state.test_engine = engine

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[get_session] = override
    limiter.reset()
    # Every test client logs in as a viewer by default (C14).
    with TestClient(app, headers={"Authorization": f"Bearer {VIEWER}"}) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def device(client):
    r = client.post("/register", json={"email": "Demo.User@Company.test", "extension_version": "0.3.0"})
    return r.json()
