"""v2 (C14): console login on every read endpoint."""
import pytest

from tests.conftest import ADMIN, VIEWER

READ_ENDPOINTS = ["/inventory", "/incidents", "/stats", "/devices",
                  "/catalog", "/audit/verify", "/extensions", "/auth/whoami"]


@pytest.mark.parametrize("path", READ_ENDPOINTS)
def test_no_token_is_401(client, path):
    r = client.get(path, headers={"Authorization": ""})
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("path", READ_ENDPOINTS)
def test_viewer_can_read(client, path):
    assert client.get(path).status_code == 200


def test_wrong_token_is_401(client):
    one_char_changed = VIEWER[:-1] + ("x" if VIEWER[-1] != "x" else "y")
    r = client.get("/stats", headers={"Authorization": f"Bearer {one_char_changed}"})
    assert r.status_code == 401


def test_not_bearer_is_401(client):
    assert client.get("/stats", headers={"Authorization": VIEWER}).status_code == 401


def test_whoami(client):
    assert client.get("/auth/whoami").json() == {"role": "viewer"}
    r = client.get("/auth/whoami", headers={"Authorization": f"Bearer {ADMIN}"})
    assert r.json() == {"role": "admin"}


def test_health_needs_no_token(client):
    assert client.get("/health", headers={"Authorization": ""}).status_code == 200


def test_devices_still_post_without_console_token(client, device):
    """The extension signs its POSTs; it never needs a console token."""
    from tests.helpers import incident, signed_post
    client.headers.pop("Authorization")
    assert signed_post(client, device, "/events", incident()).status_code == 200


def test_backend_refuses_to_start_without_tokens(monkeypatch):
    from app.auth import check_tokens
    monkeypatch.setenv("ADMIN_TOKEN", "short")
    with pytest.raises(RuntimeError):
        check_tokens()
