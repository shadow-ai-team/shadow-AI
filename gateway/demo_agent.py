"""A pretend AI agent, for the demo (FAKE data only).

It calls the OpenAI API the way a company script or bot would, THROUGH the Jasmora
gateway. It has no real API key, so OpenAI answers 401 - that's fine: what we want
to see is what the gateway did BEFORE the request left the laptop.

Run (gateway running on 127.0.0.1:8080):
    python demo_agent.py
"""
import json
import os
from pathlib import Path

import httpx

PROXY = os.getenv("GATEWAY_PROXY", "http://127.0.0.1:8080")
CA = Path.home() / ".mitmproxy" / "mitmproxy-ca-cert.pem"     # the gateway's certificate
HEADERS = {"Authorization": "Bearer sk-demo-not-a-real-key",
           "User-Agent": "OpenAI/Python 1.54.0", "x-stainless-lang": "python",
           "Content-Type": "application/json"}

CALLS = [
    ("support bot sends a customer's Aadhaar",
     "Customer with Aadhaar 2345 6789 0124 wants a refund. Draft a reply."),
    ("debug bot sends an AWS key",
     "Why does this key fail: AKIAIOSFODNN7EXAMPLE"),
    ("FAQ bot sends nothing sensitive",
     "Write a two-line holiday notice for the office."),
]

with httpx.Client(proxy=PROXY, verify=str(CA), timeout=20) as client:
    for label, prompt in CALLS:
        body = {"model": "gpt-4o-mini", "messages": [{"role": "user", "content": prompt}]}
        r = client.post("https://api.openai.com/v1/chat/completions", headers=HEADERS,
                        content=json.dumps(body))
        who = "Jasmora BLOCKED it" if "blocked_by_jasmora" in r.text else \
              f"reached OpenAI (HTTP {r.status_code}; 401 = no real key, expected)"
        print(f"- {label}: {who}")
print("\nNow look for the 'jasmora: agent_call' lines in the gateway window.")
