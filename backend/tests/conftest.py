"""Test setup: every test gets a fresh in-memory database."""
import os

os.environ.setdefault("SERVER_PEPPER", "test-pepper-not-secret")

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
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def device(client):
    r = client.post("/register", json={"email": "Demo.User@Company.test", "extension_version": "0.3.0"})
    return r.json()
