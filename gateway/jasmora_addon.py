"""Jasmora gateway: a mitmproxy add-on.

Run (from the gateway folder):
    mitmdump -s jasmora_addon.py --listen-port 8080

Then point a browser / laptop / agent at proxy 127.0.0.1:8080 and trust the
mitmproxy certificate (http://mitm.it). In a company this is the existing
secure web gateway / proxy, and the company certificate is already trusted.

Only AI traffic is inspected (see engine.py); everything else passes untouched.
Prompt text and images are never logged or stored: only the data TYPES found.
"""
import html

from mitmproxy import ctx, http

from engine import inspect
from policy import load_catalog
from reporter import Reporter

BLOCK_PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Blocked by Jasmora</title>
<style>body{{margin:0;background:#000;color:#FFD1EC;font-family:Arial,sans-serif;display:flex;
align-items:center;justify-content:center;height:100vh}}.c{{max-width:560px;padding:40px;
border:1px solid #4A1D3A;border-radius:16px;background:#140810}}h1{{color:#FF3EB5;margin:0 0 12px}}
p{{line-height:1.5}}small{{color:#E07BC0}}</style></head><body><div class="c">
<h1>Jasmora stopped this</h1><p>{message}</p>
<p>{advice}</p>
<small>Use AI freely. Leak nothing.</small></div></body></html>"""

# headers that would make the server reject a body we changed
CHECKSUM_HEADERS = ("content-md5", "x-ms-blob-content-md5", "x-goog-hash", "x-amz-content-sha256")


class Jasmora:
    def __init__(self):
        self.catalog = load_catalog()
        self.reporter = Reporter()

    def request(self, flow: http.HTTPFlow) -> None:
        req = flow.request
        try:
            body = req.get_content(strict=False) or b""
        except Exception:
            body = req.raw_content or b""
        decision = inspect(req.method, req.pretty_host, req.path, dict(req.headers), body,
                           flow.client_conn.peername[0] if flow.client_conn.peername else "unknown",
                           self.reporter.policy, self.catalog,
                           user=(flow.metadata.get("proxyauth") or (None,))[0])

        for event in decision.events:
            self.reporter.report(**event)
            if event["type"] != "visit":
                ctx.log.info(f"jasmora: {event['type']} {event.get('ai_tool')} "
                             f"{event.get('categories', [])} -> {event.get('action')} "
                             f"[{event.get('channel', '')} via {req.pretty_host}, "
                             f"{len(body)} -> {len(decision.body) if decision.body else len(body)} bytes]")

        if decision.action == "block":
            wants_html = "text/html" in req.headers.get("accept", "")
            if wants_html:
                tool_blocked = "blocked by your company" in decision.message
                advice = ("Ask your security team if you need this tool for your work."
                          if tool_blocked else
                          "Nothing was sent. Remove the sensitive data and try again, "
                          "or ask your security team.")
                flow.response = http.Response.make(
                    403, BLOCK_PAGE.format(message=html.escape(decision.message), advice=advice),
                    {"Content-Type": "text/html; charset=utf-8"})
            else:
                flow.response = http.Response.make(
                    403, '{"error":{"message":"%s","type":"blocked_by_jasmora"}}'
                    % decision.message.replace('"', "'"),
                    {"Content-Type": "application/json"})
        elif decision.action == "replace":
            for h in CHECKSUM_HEADERS:
                if h in req.headers:
                    del req.headers[h]
            req.content = decision.body          # mitmproxy fixes Content-Length / encoding


addons = [Jasmora()]
