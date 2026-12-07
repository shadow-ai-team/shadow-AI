"""Shadow AI backend.

Day 1: only a health check. Days 3-4 add the database, the endpoints in
contract C8 and the security checks (signatures, nonces, keyed user IDs).
"""
from fastapi import FastAPI

app = FastAPI(title="Shadow AI backend", version="0.1.0")


@app.get("/health")
def health() -> dict:
    """Used by the team and the dashboard to check the backend is running."""
    return {"ok": True}
