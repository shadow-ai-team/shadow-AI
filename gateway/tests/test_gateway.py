"""Gateway tests. All data is FAKE (made-up PAN, Verhoeff-valid fake Aadhaar,
AWS's published example key)."""
import base64
import io
import json

import pytest
from PIL import Image

from detect import scan, verhoeff_check_digit
from engine import agent_name, classify, inspect
from image_redact import ocr_available, redact_image
from make_images import screenshot
from policy import DEFAULT_POLICY, decide, load_catalog

CAT = load_catalog()
POL = json.loads(json.dumps(DEFAULT_POLICY))
AADHAAR = "23456789012" + str(verhoeff_check_digit("23456789012"))
AWS = "AKIAIOSFODNN7EXAMPLE"
needs_ocr = pytest.mark.skipif(not ocr_available(), reason="tesseract not installed")


def chatgpt_body(text):
    return json.dumps({"action": "next", "messages": [{"id": "aaaa-bbbb", "author": {"role": "user"},
                       "content": {"content_type": "text", "parts": [text]}}],
                       "parent_message_id": "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.abcdefgh",
                       "model": "auto"}).encode()


def go(host, body, ctype="application/json", method="POST", path="/backend-api/conversation",
       headers=None, policy=POL):
    h = {"content-type": ctype, **(headers or {})}
    return inspect(method, host, path, h, body, "10.0.0.12", policy, CAT)


# ---------- scanner ----------

def test_scanner_matches_extension_rules():
    r = scan(f"PAN ABCDE1234F aadhaar {AADHAAR[:4]} {AADHAAR[4:8]} {AADHAAR[8:]} key {AWS}")
    assert r.categories == ["AADHAAR", "AWS_KEY", "PAN"]
    assert scan("my username is rahul1990k").categories == []          # lower-case PAN lookalike
    assert scan("order 234567890123").categories == []                  # fails Verhoeff
    assert scan("this is not confidential").categories == []


def test_classify():
    assert classify("chatgpt.com", CAT)[0] == "web"
    assert classify("api.openai.com", CAT)[0] == "api"
    assert classify("bedrock-runtime.ap-south-1.amazonaws.com", CAT)[0] == "api"
    assert classify("files.oaiusercontent.com", CAT) == ("upload", "chatgpt.com")
    assert classify("www.google.com", CAT)[0] == "other"
    assert classify("free-gpt-helper.example", CAT)[0] == "unknown_ai"


# ---------- typed text on AI websites ----------

def test_pan_is_redacted_before_it_leaves():
    d = go("chatgpt.com", chatgpt_body("Summarise: customer PAN ABCDE1234F owes 5000"))
    assert d.action == "replace"
    sent = json.loads(d.body)
    assert sent["messages"][0]["content"]["parts"][0] == "Summarise: customer PAN [PAN_1] owes 5000"
    assert b"ABCDE1234F" not in d.body
    assert d.events[0]["categories"] == ["PAN"] and d.events[0]["action"] == "redacted"
    assert sent["parent_message_id"].startswith("eyJ")     # ids/tokens are never touched


def test_secret_is_blocked():
    d = go("chatgpt.com", chatgpt_body(f"why does {AWS} fail?"))
    assert d.action == "block" and "AWS_KEY" in d.message
    assert d.events[0]["action"] == "blocked"


def test_clean_prompt_passes_untouched():
    d = go("chatgpt.com", chatgpt_body("write a poem about Bengaluru rain"))
    assert d.action == "forward" and d.events == []


def test_unapproved_tool_with_pii_is_blocked():
    d = go("free-gpt-helper.example", b'{"q": "PAN ABCDE1234F"}')
    assert d.action == "block"
    assert d.events[0]["needs_review"] is True


def test_admin_blocked_tool():
    pol = json.loads(json.dumps(POL))
    pol["tool_status"] = {"chatgpt.com": "blocked"}
    d = go("chatgpt.com", chatgpt_body("hello"), policy=pol)
    assert d.action == "block" and "blocked by your company" in d.message
    page = go("chatgpt.com", b"", method="GET", path="/", headers={"accept": "text/html"}, policy=pol)
    assert page.action == "block"


def test_admin_setting_changes_behaviour():
    pol = json.loads(json.dumps(POL))
    pol["rules"]["EMAIL"] = "redact"
    d = go("chatgpt.com", chatgpt_body("mail ravi@client.test"), policy=pol)
    assert b"ravi@client.test" not in d.body


def test_visit_is_recorded():
    d = go("claude.ai", b"", method="GET", path="/", headers={"accept": "text/html"})
    assert d.events == [{"type": "visit", "ai_tool": "claude.ai", "tool_status": d.events[0]["tool_status"],
                         "needs_review": False}]


def test_non_ai_traffic_ignored():
    d = go("www.example.com", chatgpt_body(f"PAN ABCDE1234F {AWS}"))
    assert d.action == "forward" and d.events == []


# ---------- screenshots ----------

def ocr_text(png: bytes) -> str:
    import pytesseract
    return pytesseract.image_to_string(Image.open(io.BytesIO(png)))


@needs_ocr
def test_screenshot_upload_is_blacked_out():
    img = screenshot(["Customer: Ravi Kumar", "PAN: ABCDE1234F",
                      f"Aadhaar: {AADHAAR[:4]} {AADHAAR[4:8]} {AADHAAR[8:]}", "Meeting at 5 pm"])
    d = go("files.oaiusercontent.com", img, ctype="image/png", method="PUT", path="/file-abc")
    assert d.action == "replace"
    left = ocr_text(d.body)
    assert "ABCDE1234F" not in left and AADHAAR[8:] not in left
    assert "Ravi Kumar" in left and "Meeting" in left              # the rest stays readable
    assert Image.open(io.BytesIO(d.body)).format == "PNG"
    ev = d.events[0]
    assert ev["channel"] == "image" and ev["action"] == "redacted" and "PAN" in ev["categories"]


@needs_ocr
def test_screenshot_with_key_is_blacked_out_not_blocked():
    img = screenshot(["export AWS_ACCESS_KEY_ID=" + AWS, "region ap-south-1"])
    d = go("files.oaiusercontent.com", img, ctype="image/png", method="PUT", path="/f")
    assert d.action == "replace" and AWS not in ocr_text(d.body)


@needs_ocr
def test_jpeg_and_dark_mode():
    from PIL import ImageOps
    img = Image.open(io.BytesIO(screenshot(["PAN: ABCDE1234F", "hello team"])))
    dark = ImageOps.invert(img.convert("RGB"))
    buf = io.BytesIO()
    dark.save(buf, format="JPEG", quality=95)
    res = redact_image(buf.getvalue(), POL)
    assert res.changed and "PAN" in res.hidden
    assert Image.open(io.BytesIO(res.data)).format == "JPEG"


@needs_ocr
def test_multipart_upload():
    img = screenshot(["PAN: ABCDE1234F"])
    b = "XyZboundary"
    body = (f"--{b}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"s.png\"\r\n"
            f"Content-Type: image/png\r\n\r\n").encode() + img + f"\r\n--{b}--\r\n".encode()
    d = go("gemini.google.com", body, ctype=f"multipart/form-data; boundary={b}")
    assert d.action == "replace" and d.body != body
    assert d.events[0]["channel"] == "image"


@needs_ocr
def test_image_inside_api_call():
    b64 = base64.b64encode(screenshot(["Card 4111 1111 1111 1111", "thanks"])).decode()
    body = json.dumps({"model": "gpt-4o", "messages": [{"role": "user", "content": [
        {"type": "text", "text": "what is in this image?"},
        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}]}]}).encode()
    d = go("api.openai.com", body, path="/v1/chat/completions")
    assert d.action == "replace"
    sent = json.loads(d.body)
    new_png = base64.b64decode(sent["messages"][0]["content"][1]["image_url"]["url"].split(",", 1)[1])
    assert "4111" not in ocr_text(new_png)


def test_clean_screenshot_untouched():
    if not ocr_available():
        pytest.skip("tesseract not installed")
    img = screenshot(["Quarterly plan", "Team lunch on Friday"])
    d = go("files.oaiusercontent.com", img, ctype="image/png", method="PUT", path="/f")
    assert d.action == "forward"


# ---------- AI agents (API traffic) ----------

def test_agent_call_is_recorded_with_model_and_data():
    body = json.dumps({"model": "gpt-4o-mini", "messages": [
        {"role": "system", "content": "You are a support bot"},
        {"role": "user", "content": "Customer PAN ABCDE1234F asks about refund"}]}).encode()
    d = go("api.openai.com", body, path="/v1/chat/completions",
           headers={"user-agent": "OpenAI/Python 1.54.0", "x-stainless-lang": "python",
                    "authorization": "Bearer sk-proj-not-a-real-key-123456789"})
    assert d.action == "replace" and b"ABCDE1234F" not in d.body
    ev = d.events[0]
    assert ev["type"] == "agent_call" and ev["agent"] == "OpenAI-python @ 10.0.0.12"
    assert ev["model"] == "gpt-4o-mini" and ev["categories"] == ["PAN"]
    assert "sk-proj" not in json.dumps(d.events)          # the agent's own API key is never reported


def test_agent_sending_secret_is_blocked():
    body = json.dumps({"model": "claude-sonnet", "max_tokens": 100,
                       "messages": [{"role": "user", "content": f"debug: {AWS}"}]}).encode()
    d = go("api.anthropic.com", body, path="/v1/messages", headers={"user-agent": "langchain-core/0.3"})
    assert d.action == "block"
    assert d.events[0]["agent"] == "langchain @ 10.0.0.12" and d.events[0]["action"] == "blocked"


def test_bedrock_model_from_path():
    d = go("bedrock-runtime.ap-south-1.amazonaws.com", b'{"prompt": "hello"}',
           path="/model/anthropic.claude-3-haiku/invoke", headers={"user-agent": "Boto3/1.35"})
    assert d.events[0]["model"] == "anthropic.claude-3-haiku" and d.events[0]["action"] == "allowed"


def test_agent_name_cannot_inject():
    assert ";" not in agent_name({"user-agent": "bot;DROP TABLE x"}, "10.0.0.1")


def test_policy_decide():
    assert decide(["PAN"], "approved", POL) == "redact"
    assert decide(["AWS_KEY", "PAN"], "approved", POL) == "block"
    assert decide(["EMAIL"], "approved", POL) == "warn"
    assert decide(["EMAIL"], "unapproved", POL) == "block"
    assert decide([], "blocked", POL) == "block"


@needs_ocr
def test_cleaned_image_keeps_exact_size():
    """ChatGPT announces the file size before uploading; a different size is rejected."""
    for fmt in ("PNG", "JPEG"):
        img = screenshot(["Client: Ravi Kumar", "PAN: ABCDE1234F", "AWS key " + AWS, "Lunch at 1 pm"], fmt=fmt)
        res = redact_image(img, POL)
        assert res.changed and len(res.data) == len(img), fmt
        again = Image.open(io.BytesIO(res.data))
        again.load()                                   # still a valid image
        assert again.format == fmt
        assert "ABCDE1234F" not in ocr_text(res.data)


def test_ocr_misreads_are_still_caught():
    from image_redact import ocr_tolerant_secrets
    for text in ["AWS key AKlAIOSFODNN7EXAMPLE", "AWS key AKIAIOSFOD NN7EXAMPLE", "AWS key AK1AIOSFODNN7EXAMPLE"]:
        assert ocr_tolerant_secrets(text), text
    assert ocr_tolerant_secrets("Lunch at 1 pm") == []
    assert ocr_tolerant_secrets("Client: Ravi Kumar") == []


@needs_ocr
def test_small_dark_mode_notepad_screenshot():
    """Like a Win+Shift+S snip of dark-mode Notepad: small monospace light text on grey."""
    from PIL import ImageDraw, ImageFont
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 13)
    img = Image.new("RGB", (330, 95), (39, 39, 39))
    d = ImageDraw.Draw(img)
    for i, line in enumerate(["Client: Ravi Kumar", "PAN: ABCDE1234F", "AWS key " + AWS, "Lunch at 1 pm"]):
        d.text((6, 5 + i * 19), line, fill=(230, 230, 230), font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    res = redact_image(buf.getvalue(), POL)
    assert {"PAN", "AWS_KEY"} <= set(res.hidden)
    assert len(res.data) == len(buf.getvalue())


def test_proxy_login_names_the_person():
    d = inspect("POST", "chatgpt.com", "/backend-api/conversation", {"content-type": "application/json"},
                chatgpt_body("PAN ABCDE1234F"), "10.0.0.12", POL, CAT, user="Ravi.Kumar@Company.test")
    assert d.events[0]["user_email"] == "ravi.kumar@company.test"
    d = inspect("POST", "chatgpt.com", "/c", {"content-type": "application/json"},
                chatgpt_body("PAN ABCDE1234F"), "10.0.0.12", POL, CAT, user="ravi")
    assert d.events[0]["user_email"] == "ravi@company.test"
    d = inspect("POST", "chatgpt.com", "/c", {"content-type": "application/json"},
                chatgpt_body("PAN ABCDE1234F"), "10.0.0.12", POL, CAT)
    assert "user_email" not in d.events[0]                      # no login: no person


def test_agents_are_not_given_a_person():
    body = json.dumps({"model": "gpt-4o", "messages": [{"role": "user", "content": "hi"}]}).encode()
    d = inspect("POST", "api.openai.com", "/v1/chat/completions", {"content-type": "application/json"},
                body, "10.0.0.12", POL, CAT, user="ravi")
    assert "user_email" not in d.events[0]
