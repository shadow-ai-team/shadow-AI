"""Screenshot black-out evaluation (brief 6.4). All data is FAKE and made on the fly.

    python eval/screenshot_eval.py                 # 50 images, writes results/screenshot_eval.json
    python eval/screenshot_eval.py --save out_dir  # also keep the images (do NOT commit them)

For every image we KNOW where each fake sensitive value and each clean word was drawn, so we can
measure the output picture directly (no second OCR, no guessing):
  * value blacked out  = every part of it is one flat colour afterwards (the text is gone)
  * clean word readable = its box is unchanged (at most 2% of pixels differ)
  * time               = seconds for gateway/image_redact.redact_image() per image
Needs Tesseract (the gateway's OCR). Images are never committed: fake keys inside would trip
GitHub push protection.
"""
import argparse
import io
import json
import random
import statistics
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gateway"))
from detect import luhn, verhoeff_check_digit            # noqa: E402
from image_redact import ocr_available, redact_image     # noqa: E402
from policy import DEFAULT_POLICY                        # noqa: E402

FONTS = ["DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "arial.ttf",
         "C:/Windows/Fonts/arial.ttf", "Arial.ttf"]
THEMES = {"light": ((255, 255, 255), (30, 30, 30)), "dark": ((24, 24, 30), (232, 232, 240))}
SIZES = [16, 22, 30]
CLEAN = ["Please summarise the quarterly report for the team", "Draft a polite reply to the vendor about the delay",
         "Here are the notes from yesterday's planning meeting", "Translate this paragraph into simple English",
         "Can you check the tone of this announcement", "List three risks in the rollout plan"]


def font(size):
    for name in FONTS:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


# ---- fake values (right format, never real) ----
def fake_pan(r): return "".join(r.choice("ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(3)) + r.choice("PCHFATBGJL") + \
    r.choice("ABCDEFGHJKLMNPQRSTUVWXYZ") + f"{r.randint(0, 9999):04d}" + r.choice("ABCDEFGHJKLMNPQRSTUVWXYZ")


def fake_aadhaar(r):
    while True:
        d = str(r.randint(2, 9)) + "".join(str(r.randint(0, 9)) for _ in range(10))
        full = d + str(verhoeff_check_digit(d))
        return f"{full[:4]} {full[4:8]} {full[8:]}"


def fake_card(r):
    while True:
        d = "4" + "".join(str(r.randint(0, 9)) for _ in range(14))
        for c in range(10):
            if luhn(d + str(c)):
                full = d + str(c)
                return " ".join(full[i:i + 4] for i in range(0, 16, 4))


def fake_aws(r): return "AKIA" + "".join(r.choice("ABCDEFGHJKLMNPQRSTUVWXYZ234567") for _ in range(16))


def fake_openai(r): return "sk-proj-" + "".join(r.choice("abcdefghijklmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ0123456789") for _ in range(32))


KINDS = {"PAN": ("PAN:", fake_pan), "AADHAAR": ("Aadhaar:", fake_aadhaar), "CREDIT_CARD": ("Card number:", fake_card),
         "AWS_KEY": ("Access key:", fake_aws), "OPENAI_KEY": ("API key:", fake_openai)}


def build(i, r):
    """One fake screenshot -> (png bytes, truth) where truth lists every word's box and whether it is sensitive."""
    theme = ["light", "dark"][i % 2]
    size = SIZES[(i // 2) % 3]
    bg, fg = THEMES[theme]
    f = font(size)
    kinds = r.sample(list(KINDS), r.choice([2, 3]))
    lines = []                                   # each: list of (token, sensitive_kind or None)
    for k in kinds:
        label, gen = KINDS[k]
        lines.append([(label, None)] + [(t, k) for t in gen(r).split(" ")])
    for _ in range(r.choice([2, 3])):
        lines.append([(w, None) for w in r.choice(CLEAN).split(" ")])
    r.shuffle(lines)
    gap = size + 18
    width = max(int(f.getlength(" ".join(t for t, _ in ln))) for ln in lines) + 70
    img = Image.new("RGB", (max(width, 420), 40 + gap * len(lines)), bg)
    d = ImageDraw.Draw(img)
    spans = []                                   # (box, kind or None)
    for li, ln in enumerate(lines):
        y, x = 20 + gap * li, 30
        for tok, kind in ln:
            w = int(f.getlength(tok))
            d.text((x, y), tok, fill=fg, font=f)
            l, t, rr, b = f.getbbox(tok)            # the tight box around the ink of this word
            spans.append(((x + l, y + t, x + rr, y + b), kind))
            x += w + int(f.getlength(" "))
    # one entry per sensitive VALUE; a value is a list of token boxes (e.g. 3 groups of an Aadhaar number)
    values, clean = [], []
    cur = None
    for box, kind in spans:
        if kind is None:
            cur = None
            clean.append(box)
        elif cur and cur[0] == kind and abs(cur[1][-1][1] - box[1]) < size and box[0] - cur[1][-1][2] < size:
            cur[1].append(box)
        else:
            cur = [kind, [box]]
            values.append(cur)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue(), {"theme": theme, "size": size, "values": values, "clean": clean}


def region(img, box):
    return img.crop(box).convert("L")


def is_flat(img, box):
    """True if the box is one flat colour (the text was painted over)."""
    px = list(region(img, box).getdata())
    med = statistics.median(px)
    return sum(1 for p in px if abs(p - med) <= 12) / len(px) >= 0.97


def unchanged(a, b, box):
    pa, pb = region(a, box).getdata(), region(b, box).getdata()
    return sum(1 for x, y in zip(pa, pb) if abs(x - y) > 40) / len(pa) <= 0.02


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--save")
    ap.add_argument("--out", default=str(ROOT / "results" / "screenshot_eval.json"))
    a = ap.parse_args()
    if not ocr_available():
        sys.exit("Tesseract OCR not found. Install it, or set TESSERACT_CMD to tesseract.exe (see gateway/README.md).")
    r = random.Random(a.seed)
    tot = {"values": 0, "hidden": 0, "clean": 0, "readable": 0}
    by_kind, by_group, times, misses = {}, {}, [], []
    for i in range(a.n):
        png, truth = build(i, r)
        t0 = time.perf_counter()
        res = redact_image(png, DEFAULT_POLICY)
        times.append(time.perf_counter() - t0)
        before, after = Image.open(io.BytesIO(png)).convert("RGB"), Image.open(io.BytesIO(res.data)).convert("RGB")
        if a.save:
            Path(a.save).mkdir(parents=True, exist_ok=True)
            Path(a.save, f"shot_{i:02d}_{truth['theme']}_{truth['size']}_clean.png").write_bytes(res.data)
        g = by_group.setdefault(f"{truth['theme']} {truth['size']}px", {"values": 0, "hidden": 0})
        for kind, boxes in truth["values"]:
            # blacked out = EVERY part of the value is one flat colour now (and was readable text before)
            ok = all(is_flat(after, b) and not is_flat(before, b) for b in boxes)
            tot["values"] += 1; tot["hidden"] += ok
            k = by_kind.setdefault(kind, {"values": 0, "hidden": 0}); k["values"] += 1; k["hidden"] += ok
            g["values"] += 1; g["hidden"] += ok
            if not ok:
                misses.append({"image": i, "kind": kind, "theme": truth["theme"], "size": truth["size"]})
        for box in truth["clean"]:
            tot["clean"] += 1; tot["readable"] += unchanged(before, after, box)
    out = {
        "images": a.n, "seed": a.seed, "sensitive_values": tot["values"],
        "pct_sensitive_blacked_out": round(100 * tot["hidden"] / tot["values"], 1),
        "clean_words": tot["clean"], "pct_clean_words_readable": round(100 * tot["readable"] / tot["clean"], 1),
        "avg_seconds_per_image": round(statistics.mean(times), 3),
        "p95_seconds_per_image": round(sorted(times)[int(0.95 * (len(times) - 1))], 3),
        "by_data_type": {k: f"{v['hidden']}/{v['values']}" for k, v in by_kind.items()},
        "by_theme_and_font": {k: f"{v['hidden']}/{v['values']}" for k, v in sorted(by_group.items())},
        "missed": misses,
        "note": "All screenshots are fake and generated on the fly (fake PAN, Aadhaar, card, AWS and OpenAI keys). "
                "Black-out is measured on the output pixels; clean words count as readable if their pixels are unchanged.",
    }
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "note"}, indent=2))


if __name__ == "__main__":
    main()
