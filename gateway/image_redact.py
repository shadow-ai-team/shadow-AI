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
from dataclasses import dataclass, field

from PIL import Image, ImageDraw, ImageFilter

from detect import scan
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


def _words(img: Image.Image):
    """OCR -> list of (text, (left, top, right, bottom)), grouped into lines."""
    scale = 2 if max(img.size) < 1600 else 1
    work = img.convert("L")
    from PIL import ImageOps, ImageStat
    if ImageStat.Stat(work).mean[0] < 110:      # dark mode: light text on dark -> invert
        work = ImageOps.invert(work)
    if scale > 1:
        work = work.resize((img.width * scale, img.height * scale), Image.LANCZOS)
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

    # text of the whole image, one OCR line per text line, with each word's position
    text_parts, spans, pos = [], [], 0
    for line in _words(img):
        for j, (word, box) in enumerate(line):
            if j:
                text_parts.append(" ")
                pos += 1
            spans.append((pos, pos + len(word), box))
            text_parts.append(word)
            pos += len(word)
        text_parts.append("\n")
        pos += 1
    text = "".join(text_parts)

    result = scan(text)
    hide = hidden_categories(result.categories, policy)
    boxes = [box for s, e, box in spans
             if any(m.category in hide and s < m.end and m.start < e for m in result.matches)]
    if not boxes:
        return ImageResult(data, result.categories, [], 0)

    out = img.convert("RGBA") if img.mode in ("P", "LA") else img.copy()
    draw = ImageDraw.Draw(out)
    for (l, t, r, b) in boxes:
        area = (max(0, l - PAD), max(0, t - PAD), min(out.width, r + PAD), min(out.height, b + PAD))
        if MODE == "blur":
            region = out.crop(area).filter(ImageFilter.GaussianBlur(12))
            out.paste(region, area[:2])
        else:
            draw.rectangle(area, fill="black")
    buf = io.BytesIO()
    if fmt.upper() in ("JPEG", "JPG") and out.mode != "RGB":
        out = out.convert("RGB")
    out.save(buf, format=fmt)
    return ImageResult(buf.getvalue(), result.categories, sorted(hide), len(boxes), True, True)
