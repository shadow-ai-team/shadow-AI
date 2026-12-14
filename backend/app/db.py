"""Database connection.

SQLite keeps the whole database in one file (shadow_ai.db). Perfect for a demo.
Set DB_URL in .env to use another file or database later.
"""
import os

from dotenv import load_dotenv
from sqlmodel import Session, SQLModel, create_engine

load_dotenv()

DB_URL = os.getenv("DB_URL", "sqlite:///./shadow_ai.db")
engine = create_engine(DB_URL, connect_args={"check_same_thread": False})


def init_db() -> None:
    """Create all tables if they do not exist yet."""
    from app import models  # noqa: F401  (import registers the tables)

    SQLModel.metadata.create_all(engine)


def get_session():
    """FastAPI dependency: one database session per request."""
    with Session(engine) as session:
        yield session
