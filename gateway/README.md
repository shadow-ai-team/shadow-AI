# Jasmora gateway: AI guardrails with nothing installed on laptops

The Accenture MD's feedback: installing an extension or agent on every laptop is double work.
The gateway puts Jasmora where the company's traffic already goes: its **web proxy**.

```
laptops / servers / AI agents  ──►  Jasmora gateway (proxy)  ──►  ChatGPT, Gemini, OpenAI API, Bedrock ...
                                         │
                                         └── facts only (site, data types, action) ──► Jasmora backend ──► console
```

What it does, only for AI traffic (everything else passes untouched):

| Traffic | What Jasmora does |
|---|---|
| Typed prompt on an AI website | PAN, Aadhaar, card ... become `[PAN_1]` before leaving; keys/secrets are blocked |
| **Screenshot / image upload** | OCR reads the image; sensitive words are **blacked out** in the picture, the rest stays readable |
| **AI agents calling AI APIs** (OpenAI, Anthropic, Bedrock, Azure OpenAI, Gemini API) | records which agent, which model and what data types it sends; redacts/blocks like a person |
| Unknown AI site (shadow AI) | flagged for review; sensitive data to it is blocked |
| Tool the admin marked **blocked** | the request never leaves; a Jasmora page explains why |

The rules come from the admin's **Settings** in the console (fetched every 60 s).
Prompt text and images are **never logged or stored**.

## Run it (demo on one laptop)

1. Backend running on http://localhost:8000 (see main README).
2. Install Tesseract OCR (Windows: the UB Mannheim installer; add it to PATH, or set
   `TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe`).
3. From this folder:
   ```
   python -m venv .venv
   .venv\Scripts\Activate.ps1          (Mac/Linux: source .venv/bin/activate)
   pip install -r requirements.txt
   mitmdump -s jasmora_addon.py --listen-port 8080
   ```
4. Point a browser at proxy `127.0.0.1:8080` (Windows: Settings → Network → Proxy, or a
   separate Chrome profile with `--proxy-server=127.0.0.1:8080`), open http://mitm.it and
   install + trust the certificate. In a company this is the existing proxy and certificate.
5. For an AI agent / script: `set HTTPS_PROXY=http://127.0.0.1:8080` and trust the same certificate
   (`set SSL_CERT_FILE=%USERPROFILE%\.mitmproxy\mitmproxy-ca-cert.pem` for Python).

Demo proof (fake data only): start with `$env:GATEWAY_DEMO_SAVE = "1"` and every cleaned image
that was sent to the AI is also saved in `gateway/demo_out/` (git-ignored), so you can show
that it left the company already blacked out. Off by default: Jasmora never stores images.

Environment (optional): `JASMORA_BACKEND` (default http://localhost:8000), `ENROLL_CODE`,
`GATEWAY_IMAGE_MODE=black|blur`, `TESSERACT_CMD`.

## Per-person identity (who sent it)

1. Backend `.env` and the gateway window both need the same `GATEWAY_CODE` (32+ random characters):
   `$env:GATEWAY_CODE = "<same value as in backend/.env>"` before starting the gateway.
2. Make logins (fake people for the demo): `python make_users.py ravi@company.test` (asks for a password).
3. Start with a login required: `mitmdump -s jasmora_addon.py --listen-port 8080 --proxyauth @users.htpasswd`.
4. Chrome asks for a username and password once. Every incident is then filed under that person's keyed id
   (`u-…`, the same id their extension gets); the backend never stores the email.
`users.htpasswd` holds password hashes: git-ignored, never commit it.

## Tests

```
pip install -r requirements.txt
python -m pytest -q tests
```
21 tests: scanner, policy, text redaction, screenshot black-out (PNG, JPEG, dark mode, multipart,
images inside API calls), AI-agent detection, blocked tools.

## Honest limits

- HTTPS inspection needs the company certificate on devices (normal for Zscaler/Netskope-style gateways).
- Apps with certificate pinning and traffic that avoids the proxy are not seen: the desktop agent
  and an egress firewall cover those.
- OCR misses very small, blurry, rotated or handwritten text.
- Per-person identity uses a proxy login file for the demo; a company would use its proxy's SSO instead.
- Event reporting is capped at 55/min per gateway (backend rate limit); production needs a batch endpoint.
