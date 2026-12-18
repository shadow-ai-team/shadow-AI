"""v2 (C11): desktop agent events, inventories and /endpoints."""
from tests.helpers import incident, signed_post


def desk(**extra):
    body = incident(surface="desktop", channel="clipboard", ai_tool="desktop:chatgpt", action="redacted")
    body.pop("extension_version")
    body.update(extra)
    return body


def inv(kind, **extra):
    body = {"type": kind, "surface": "desktop", "timestamp": incident()["timestamp"],
            "nonce": incident()["nonce"]}
    body.update(extra)
    return body


def test_desktop_incident(client, device):
    assert signed_post(client, device, "/events", desk()).status_code == 200
    row = client.get("/incidents").json()[0]
    assert row["ai_tool"] == "desktop:chatgpt" and row["channel"] == "clipboard"
    inv_row = client.get("/inventory").json()[0]
    assert inv_row["name"] == "ChatGPT" and inv_row["status"] == "approved"


def test_unknown_desktop_app_rejected(client, device):
    assert signed_post(client, device, "/events", desk(ai_tool="desktop:evilapp")).status_code == 422
    assert signed_post(client, device, "/events", desk(surface="browser")).status_code == 422


def test_inventories_replace_and_show_on_endpoints(client, device):
    apps = [{"id": "chatgpt", "name": "ChatGPT", "running": True}, {"id": "ollama", "name": "Ollama"}]
    agents = [{"source": "claude_desktop_mcp", "kind": "mcp_server", "name": "filesystem", "command": "npx"},
              {"source": "ollama", "kind": "local_model", "name": "llama3.2:3b", "command": "llama3.2:3b"}]
    assert signed_post(client, device, "/events", inv("app_inventory", apps=apps)).status_code == 200
    assert signed_post(client, device, "/events", inv("agent_inventory", agents=agents)).status_code == 200
    ep = client.get("/endpoints").json()[0]
    assert {a["id"] for a in ep["apps"]} == {"chatgpt", "ollama"}
    assert len(ep["agents"]) == 2
    ollama = next(a for a in ep["apps"] if a["id"] == "ollama")
    assert ollama["risk"] >= 4                                   # not approved, unknown vendor facts
    # a second report replaces the first
    signed_post(client, device, "/events", inv("app_inventory", apps=apps[:1]))
    assert [a["id"] for a in client.get("/endpoints").json()[0]["apps"]] == ["chatgpt"]


def test_agent_inventory_cannot_carry_secrets(client, device):
    env = [{"source": "cursor_mcp", "kind": "mcp_server", "name": "db", "command": "npx",
            "env": {"API_KEY": "sk-secret"}}]
    assert signed_post(client, device, "/events", inv("agent_inventory", agents=env)).status_code == 422
    args = [{"source": "cursor_mcp", "kind": "mcp_server", "name": "db", "command": "npx -y secret"}]
    assert signed_post(client, device, "/events", inv("agent_inventory", agents=args)).status_code == 422


def test_limits(client, device):
    many = [{"id": "chatgpt", "name": "x"}] * 51
    assert signed_post(client, device, "/events", inv("app_inventory", apps=many)).status_code == 422
    bad = [{"id": "not-in-catalog", "name": "x"}]
    assert signed_post(client, device, "/events", inv("app_inventory", apps=bad)).status_code == 422
