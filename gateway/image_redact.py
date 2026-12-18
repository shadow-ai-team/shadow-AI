"""Screenshot redaction: read the text in an image (OCR), find sensitive data,
and paint over exactly those words before the image leaves the company.

    redact_image(image_bytes, policy) -> ImageResult

How it works:
1. Tesseract OCR gives every word with its box (x, y, width, height).
2. We rebuild the text line by line and remember where each word starts and ends.
3. The same scanner as for typed text runs on that text.
4. Every word that is part of a hidden value gets a black box (or a blur).
5. The image is saved again in its own format (PNG stays PNG, JPEG stays JPEG).

Small images are enlarged 2x before OCR (OCR reads small screen text badly);
the boxes are scaled back to the original size.
"""
import io
import os
import re
from dataclasses import dataclass, field

from PIL import Image, ImageDraw, ImageFilter

from detect import Match, scan
from policy import hidden_categories

try:
    import pytesseract
    if os.getenv("TESSERACT_CMD"):
        pytesseract.pytesseract.tesseract_cmd = os.environ["TESSERACT_CMD"]
except ImportError:            # the gateway still runs, it just cannot read images
    pytesseract = None

MODE = os.getenv("GATEWAY_IMAGE_MODE", "black")   # black | blur
PAD = 3                                           # pixels around each box
MAX_PIXELS = 25_000_000                            # refuse decompression bombs


@dataclass
class ImageResult:
    data: bytes                     # the (possibly changed) image
    categories: list = field(default_factory=list)   # everything found
    hidden: list = field(default_factory=list)       # what we painted over
    boxes: int = 0
    ocr_ok: bool = True
    changed: bool = False


def ocr_available() -> bool:
    if pytesseract is None:
        return False
    try:
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def _words(img: Image.Image, scale: int = 0, threshold: bool = False):
    """OCR -> list of (text, (left, top, right, bottom)), grouped into lines."""
    scale = scale or (2 if max(img.size) < 1600 else 1)
    work = img.convert("L")
    from PIL import ImageOps, ImageStat
    if ImageStat.Stat(work).mean[0] < 110:      # dark mode: light text on dark -> invert
        work = ImageOps.invert(work)
    if scale > 1:
        work = work.resize((img.width * scale, img.height * scale), Image.LANCZOS)
    if threshold:                               # pure black/white: helps thin screen fonts
        work = work.point(lambda v: 255 if v > 140 else 0)
    d = pytesseract.image_to_data(work, output_type=pytesseract.Output.DICT, config="--psm 6")
    lines: dict[tuple, list] = {}
    for i, word in enumerate(d["text"]):
        word = (word or "").strip()
        if not word:
            continue
        box = (d["left"][i] // scale, d["top"][i] // scale,
               (d["left"][i] + d["width"][i]) // scale, (d["top"][i] + d["height"][i]) // scale)
        key = (d["block_num"][i], d["par_num"][i], d["line_num"][i])
        lines.setdefault(key, []).append((word, box))
    return [lines[k] for k in sorted(lines)]


# A long code right after "key", "secret", "token" or "password" in a screenshot is hidden
# even if OCR misread a character and no exact pattern matched.
ALWAYS_HIDE_IN_IMAGES = {"HIGH_ENTROPY_SECRET"}
KEY_WORDS = re.compile(r"(key|secret|token|password|passwd|pwd|credential|access[_ ]?id)", re.I)
OCR_FIX = str.maketrans({"l": "I", "|": "I", "!": "I", "i": "I", "o": "O", "s": "S", "z": "Z",
                         "b": "B", "g": "G", "q": "Q", "t": "T", "e": "E", "a": "A"})


def _text_and_spans(lines):
    parts, spans, pos = [], [], 0
    for line in lines:
        for j, (word, box) in enumerate(line):
            if j:
                parts.append(" ")
                pos += 1
            spans.append((pos, pos + len(word), box))
            parts.append(word)
            pos += len(word)
        parts.append("\n")
        pos += 1
    return "".join(parts), spans


def ocr_tolerant_secrets(text: str):
    """Secrets that OCR slightly misread. Same positions as the text (char-for-char)."""
    out = []
    for line_m in re.finditer(r"[^\n]+", text):
        line, base = line_m.group(0), line_m.start()
        # join pieces OCR split with a space: "AKIAIOSFOD NN7EXAMPLE"
        for m in re.finditer(r"[A-Za-z0-9|!/+=_-]{4,}(?: [A-Za-z0-9|!/+=_-]{2,}){0,2}", line):
            raw = m.group(0)
            joined = raw.replace(" ", "")
            fixed = joined.translate(OCR_FIX).upper()
            s, e = base + m.start(), base + m.end()
            if re.fullmatch(r"A[KS]IA[A-Z0-9]{16}", fixed[:20]) and len(fixed) in (20, 21):
                out.append(Match("AWS_KEY", s, e, "high"))
                continue
            if len(joined) >= 16 and " " not in raw and KEY_WORDS.search(line[:m.start()][-30:]) \
                    and sum(ch.isdigit() or ch.isupper() for ch in joined) >= len(joined) * 0.5:
                out.append(Match("HIGH_ENTROPY_SECRET", s, e, "medium"))
    return out


def _demo_copy(data: bytes, fmt: str) -> None:
    """DEMO ONLY (off by default): keep a copy of the CLEANED image - the exact picture
    that went to the AI - in gateway/demo_out/, to show that it left already blacked out.
    Turn on with GATEWAY_DEMO_SAVE=1. Never use with real data."""
    if os.getenv("GATEWAY_DEMO_SAVE") != "1":
        return
    from datetime import datetime
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo_out")
    os.makedirs(folder, exist_ok=True)
    name = datetime.now().strftime("sent_to_ai_%H%M%S.") + ("jpg" if fmt.upper() in ("JPEG", "JPG") else fmt.lower())
    with open(os.path.join(folder, name), "wb") as f:
        f.write(data)


def redact_image(data: bytes, policy: dict) -> ImageResult:
    if not ocr_available():
        return ImageResult(data, ocr_ok=False)
    try:
        img = Image.open(io.BytesIO(data))
        if img.width * img.height > MAX_PIXELS:
            return ImageResult(data, ocr_ok=False)
        fmt = img.format or "PNG"
        img.load()
    except Exception:
        return ImageResult(data, ocr_ok=False)

    # Read the image twice (2x, then 3x in pure black/white): OCR often misreads one
    # character in a key ("AKlA..." for "AKIA..."), and a second look catches it.
    passes = [(0, False)] + ([(3, True)] if max(img.size) < 2000 else [])
    found, boxes = set(), []
    for scale, threshold in passes:
        lines = _words(img, scale, threshold)
        text, spans = _text_and_spans(lines)
        result = scan(text)
        matches = list(result.matches) + ocr_tolerant_secrets(text)
        cats = {m.category for m in matches}
        found |= cats
        hide = hidden_categories(cats, policy) | (cats & ALWAYS_HIDE_IN_IMAGES)
        boxes += [box for s, e, box in spans
                  if any(m.category in hide and s < m.end and m.start < e for m in matches)]
    hide_all = hidden_categories(found, policy) | (found & ALWAYS_HIDE_IN_IMAGES)
    if not boxes:
        return ImageResult(data, sorted(found), [], 0)

    out = img.convert("RGBA") if img.mode in ("P", "LA") else img.copy()
    draw = ImageDraw.Draw(out)
    for (l, t, r, b) in boxes:
        area = (max(0, l - PAD), max(0, t - PAD), min(out.width, r + PAD), min(out.height, b + PAD))
        if MODE == "blur":
            region = out.crop(area).filter(ImageFilter.GaussianBlur(12))
            out.paste(region, area[:2])
        else:
            draw.rectangle(area, fill="black")
    if fmt.upper() in ("JPEG", "JPG") and out.mode != "RGB":
        out = out.convert("RGB")
    new = same_size(out, fmt, len(data))
    _demo_copy(new, fmt)
    return ImageResult(new, sorted(found), sorted(hide_all), len(boxes), True, True)


# ---------- keep the file size the same ----------
# AI sites (e.g. ChatGPT) first announce "a file of N bytes is coming", then upload it.
# If the cleaned image has a different size the site rejects it ("image could not be
# processed"). So we save the cleaned image to EXACTLY the original number of bytes:
#   smaller -> add harmless padding (a private PNG chunk / a JPEG comment)
#   bigger  -> compress harder (PNG level 9, fewer colours; JPEG lower quality) first.

def _png_pad(png: bytes, extra: int) -> bytes:
    """Insert a private ancillary chunk 'jsPd' (ignored by every viewer) before IEND."""
    import struct
    import zlib
    body = b"\0" * (extra - 12)                       # chunk = 4 len + 4 type + data + 4 crc
    chunk = struct.pack(">I", len(body)) + b"jsPd" + body
    chunk += struct.pack(">I", zlib.crc32(b"jsPd" + body) & 0xFFFFFFFF)
    iend = png.rfind(b"IEND") - 4
    return png[:iend] + chunk + png[iend:]


def _jpeg_pad(jpg: bytes, extra: int) -> bytes:
    """Add a JPEG comment segment (FF FE) after the start marker; 1-3 bytes go after the end."""
    if extra >= 4:
        n = min(extra, 65535 + 2)
        seg = b"\xff\xfe" + (n - 2).to_bytes(2, "big") + b" " * (n - 4)
        jpg = jpg[:2] + seg + jpg[2:]
        extra -= n
    return jpg + b"\0" * extra


def _encodings(img: Image.Image, fmt: str):
    """Ways to save the image, from best quality to smallest."""
    f = fmt.upper()
    if f == "PNG":
        for level in (6, 9, 7, 8, 5, 4, 3):
            yield "PNG", {"compress_level": level}
        pal = img.convert("RGB").quantize(colors=256)
        for level in (9, 6):
            yield "PNG", {"compress_level": level, "_img": pal}
        pal = img.convert("RGB").quantize(colors=64)
        yield "PNG", {"compress_level": 9, "_img": pal}
    elif f in ("JPEG", "JPG"):
        for q in (95, 92, 90, 87, 85, 82, 80, 75, 70, 65, 60, 50, 40):
            yield "JPEG", {"quality": q}
    else:
        yield fmt, {}


def same_size(img: Image.Image, fmt: str, target: int) -> bytes:
    best = None
    for f, opts in _encodings(img, fmt):
        im = opts.pop("_img", img)
        buf = io.BytesIO()
        im.save(buf, format=f, **opts)
        data = buf.getvalue()
        extra = target - len(data)
        if extra == 0:
            return data
        if f == "PNG" and extra >= 12:
            return _png_pad(data, extra)
        if f == "JPEG" and extra > 0:
            return _jpeg_pad(data, extra)
        if best is None or len(data) < len(best):
            best = data
    return best        # could not match: the site may refuse it, but nothing sensitive leaks
