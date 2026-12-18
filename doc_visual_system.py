#!/usr/bin/env python3
"""BLOCKVILLE DOCUMENTARY — doc_visual_system.py

Stage ③: the design system. Six type sizes, six colours, one grid, three easing
curves — and nothing else. A documentary looks expensive when the rules are few
and never broken, not when there are five hundred fonts and a glow effect.

Editorial references: archival print, Swiss grid, museum wall label, letterpress
stamp. Everything here is drawn with Pillow so a frame costs milliseconds and the
same code runs on a laptop and on a GitHub runner.

    python3 doc_visual_system.py --preview out/doc_preview     # 5 sample frames
    python3 doc_visual_system.py --tokens                     # the design tokens

Placeholder images: until `doc_assets.py` has downloaded a real archival scan,
image areas are drawn as a "plate" with a visible label — never a black box,
never a stock photo pretending to be evidence.
"""
from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

WIDTH, HEIGHT = 1920, 1080

TOKENS = {
    "color": {
        "paper": "#EDE6D6",     # warm archival paper
        "ink": "#14110F",       # near-black, never pure black
        "stamp": "#B3261E",     # vermilion stamp / warning
        "archive": "#1F3A5F",   # institutional blue
        "brass": "#C8A24B",     # rule lines, numerals
        "ash": "#6A655D",       # captions, credits (4.5:1 on paper)
    },
    "type": {
        "display": 148,
        "title": 96,
        "h1": 64,
        "h2": 40,
        "body": 28,
        "caption": 20,
    },
    "grid": {
        "columns": 12,
        "gutter": 24,
        "margin_x": 96,
        "margin_y": 78,
        "width": WIDTH,
        "height": HEIGHT,
    },
    "motion": {
        "enter": "cubic-bezier(.16,1,.3,1)",   # ease-out-expo, 0.25 s
        "move": "cubic-bezier(.65,0,.35,1)",   # ease-in-out, 0.6 s
        "punch": "cubic-bezier(.2,.8,.2,1)",   # stamp hit, 0.18 s
    },
    "texture": {
        "grain": 0.045,
        "vignette": 0.12,
        "safe_area_pct": 0.05,
    },
}

FONT_DIR = Path(__file__).resolve().parent / "fonts"
SYSTEM_SERIF = Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf")
SYSTEM_SERIF_BOLD = Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf")
SYSTEM_MONO = Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf")

_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def hex_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _color(value: str) -> tuple[int, int, int]:
    """Accept a palette name (``"stamp"``) or a literal hex colour."""
    return hex_rgb(TOKENS["color"].get(value, value))


def _first_existing(candidates: list[Path]) -> Path | None:
    for path in candidates:
        if path.exists():
            return path
    return None


def font(family: str, size: int) -> ImageFont.FreeTypeFont:
    """Montserrat for the voice of the film, DejaVu Serif for quotations."""
    key = (family, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    lookup = {
        "black": [FONT_DIR / "Montserrat-Black.ttf", FONT_DIR / "Montserrat-ExtraBold.ttf"],
        "bold": [FONT_DIR / "Montserrat-Bold.ttf", FONT_DIR / "Montserrat-ExtraBold.ttf"],
        "serif": [SYSTEM_SERIF_BOLD, SYSTEM_SERIF, FONT_DIR / "Montserrat-Bold.ttf"],
        "serif-light": [SYSTEM_SERIF, FONT_DIR / "Montserrat-Bold.ttf"],
        "mono": [SYSTEM_MONO, FONT_DIR / "Montserrat-Bold.ttf"],
    }[family]
    path = _first_existing(lookup)
    loaded = ImageFont.truetype(str(path), size) if path else ImageFont.load_default(size)
    _FONT_CACHE[key] = loaded
    return loaded


# --------------------------------------------------------------------------- #
# texture
# --------------------------------------------------------------------------- #
def paper(width: int = WIDTH, height: int = HEIGHT, seed: int = 7) -> Image.Image:
    """Paper stock: flat tone, fine grain, soft vignette. Deterministic."""
    base = Image.new("RGB", (width, height), hex_rgb(TOKENS["color"]["paper"]))
    # grain as a gentle multiply, so the paper keeps its warmth instead of
    # drifting grey (blending noise over the base desaturates it)
    rng = random.Random(seed)
    tile = Image.new("L", (96, 96))
    tile.putdata([rng.randint(0, 255) for _ in range(96 * 96)])
    noise = Image.new("L", (width, height))
    for top in range(0, height, 96):
        for left in range(0, width, 96):
            noise.paste(tile, (left, top))
    levels = noise.point(lambda v: 255 - int((255 - v) * TOKENS["texture"]["grain"] * 4))
    grain = Image.merge("RGB", (levels, levels, levels))
    base = ImageChops.multiply(base, grain)

    # vignette: darker toward the corners, never a spotlight
    vignette = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(vignette)
    steps = 90
    for step in range(steps):
        alpha = int(255 * TOKENS["texture"]["vignette"] * (step / steps) ** 2)
        inset = int((1 - step / steps) * min(width, height) * 0.5)
        draw.ellipse([inset, inset, width - inset, height - inset], fill=alpha)
    vignette = vignette.filter(ImageFilter.GaussianBlur(60))
    dark = Image.new("RGB", (width, height), hex_rgb(TOKENS["color"]["ink"]))
    return Image.composite(dark, base, vignette)


def _tracked_width(text: str, face: ImageFont.FreeTypeFont, tracking: float) -> float:
    return sum(face.getlength(ch) + tracking for ch in text)


def draw_tracked(draw, xy, text: str, face, fill, tracking: float = 0.0):
    """Letter-spaced text — the single strongest 'editorial' cue available."""
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=face, fill=fill)
        x += face.getlength(ch) + tracking
    return x


def wrap(text: str, face, max_width: int) -> list[str]:
    lines, current = [], ""
    for word in str(text).split():
        trial = f"{current} {word}".strip()
        if face.getlength(trial) <= max_width or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def draw_paragraph(draw, xy, text: str, face, fill, max_width: int, leading: float = 1.35):
    x, y = xy
    line_height = int(face.size * leading)
    for line in wrap(text, face, max_width):
        draw.text((x, y), line, font=face, fill=fill)
        y += line_height
    return y


def rule(draw, xy, width: int, color: str, thickness: int = 3):
    x, y = xy
    draw.rectangle([x, y, x + width, y + thickness], fill=_color(color))


def stamp(label: str, color: str = "stamp", angle: float = -6.0) -> Image.Image:
    """A letterpress stamp: rotated box, hairline frame, tracked caps."""
    face = font("bold", TOKENS["type"]["caption"] + 4)
    tracking = 3.0
    width = int(_tracked_width(label.upper(), face, tracking)) + 44
    height = face.size + 30
    plate = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    plate_draw = ImageDraw.Draw(plate)
    rgb = _color(color)
    plate_draw.rectangle([0, 0, width - 1, height - 1], outline=rgb + (235,), width=3)
    draw_tracked(plate_draw, (22, 15), label.upper(), face, rgb + (255,), tracking)
    return plate.rotate(angle, expand=True, resample=Image.BICUBIC)


# --------------------------------------------------------------------------- #
# frames
# --------------------------------------------------------------------------- #
def _canvas(width: int = WIDTH, height: int = HEIGHT) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = paper(width, height)
    return image, ImageDraw.Draw(image)


def _footer(draw, left: str, right: str):
    color = hex_rgb(TOKENS["color"]["ash"])
    face = font("bold", TOKENS["type"]["caption"])
    margin = TOKENS["grid"]["margin_x"]
    baseline = HEIGHT - TOKENS["grid"]["margin_y"]
    draw_tracked(draw, (margin, baseline), left.upper(), face, color, 2.4)
    width = _tracked_width(right.upper(), face, 2.4)
    draw_tracked(draw, (WIDTH - margin - width, baseline), right.upper(), face, color, 2.4)
    rule(draw, (margin, baseline - 26), WIDTH - margin * 2, "ash", 1)


def _plate(image: Image.Image, box, label: str, seed: int = 3):
    """Placeholder for an archival scan until doc_assets.py supplies the real file."""
    x0, y0, x1, y1 = box
    draw = ImageDraw.Draw(image)
    draw.rectangle(box, fill=(38, 34, 30))
    rng = random.Random(seed)
    for _ in range(2200):  # dust / halftone, deterministic
        px = rng.randint(x0 + 2, x1 - 2)
        py = rng.randint(y0 + 2, y1 - 2)
        shade = rng.randint(52, 96)
        draw.point((px, py), fill=(shade, shade - 4, shade - 8))
    face = font("bold", TOKENS["type"]["caption"])
    label_face = font("bold", TOKENS["type"]["caption"] + 2)
    draw_tracked(draw, (x0 + 28, y1 - 46), label.upper(), label_face,
                 hex_rgb(TOKENS["color"]["brass"]), 3.0)
    draw.rectangle(box, outline=hex_rgb(TOKENS["color"]["ash"]), width=1)


def frame_title(topic: dict, episode: str = "EP 01") -> Image.Image:
    image, draw = _canvas()
    margin = TOKENS["grid"]["margin_x"]
    ink = hex_rgb(TOKENS["color"]["ink"])

    face_kicker = font("bold", TOKENS["type"]["caption"])
    draw_tracked(draw, (margin, 132), "BLOCKVILLE DOCUMENTARY", face_kicker,
                 hex_rgb(TOKENS["color"]["stamp"]), 6.0)
    draw_tracked(draw, (margin, 172), f"{episode} · {topic.get('period', '')}".upper(),
                 face_kicker, hex_rgb(TOKENS["color"]["ash"]), 4.0)

    title_face = font("black", TOKENS["type"]["title"])
    lines = wrap(str(topic.get("title") or "Untitled"), title_face, WIDTH - margin * 2 - 120)
    y = 300 if len(lines) <= 2 else 250
    for line in lines[:3]:
        draw.text((margin, y), line, font=title_face, fill=ink)
        y += int(title_face.size * 1.06)

    rule(draw, (margin, y + 26), 210, "stamp", 6)

    thesis_face = font("serif-light", TOKENS["type"]["h2"])
    draw_paragraph(draw, (margin, y + 66), f"“{topic.get('thesis', '')}”",
                   thesis_face, hex_rgb(TOKENS["color"]["archive"]), 1180, 1.45)

    plate = stamp("Reviewed · Sources on file")
    pos = (WIDTH - margin - plate.width, 138)
    image.alpha_composite(plate, pos) if image.mode == "RGBA" else image.paste(plate, pos, plate)

    meta = topic.get("meta") or "12 MIN · 6 ACTS · 40 SOURCES ON FILE"
    face_meta = font("bold", TOKENS["type"]["caption"])
    draw_tracked(draw, (margin, HEIGHT - TOKENS["grid"]["margin_y"] - 96), str(meta).upper(),
                 face_meta, hex_rgb(TOKENS["color"]["ink"]), 4.0)

    _footer(draw, "Long-form · English", "Archival evidence only")
    return image


def act_progress(draw, xy, acts: int = 6, current: int = 1, segment: int = 54, gap: int = 10):
    """Six segments, one per act — the viewer always knows where they are."""
    x, y = xy
    for index in range(1, acts + 1):
        filled = index <= current
        draw.rectangle([x, y, x + segment, y + (7 if filled else 3)],
                       fill=_color("stamp" if filled else "ash"))
        x += segment + gap


def frame_lower_third(beat: dict, source_credit: str, plate_label: str,
                      episode: str = "EP 01") -> Image.Image:
    """The workhorse: archival plate on the right, narration and credit on the left."""
    image, draw = _canvas()
    margin = TOKENS["grid"]["margin_x"]
    ink = hex_rgb(TOKENS["color"]["ink"])

    _plate(image, (1010, 120, 1824, 780), plate_label)

    face_act = font("bold", TOKENS["type"]["caption"])
    draw_tracked(draw, (margin, 170), f"{episode} · ACT {beat.get('act')} · {beat.get('act_name', '')}".upper(),
                 face_act, hex_rgb(TOKENS["color"]["stamp"]), 3.4)

    body = font("black", TOKENS["type"]["h2"])
    y = 232
    for line in wrap(str(beat.get("text") or ""), body, 830)[:5]:
        draw.text((margin, y), line, font=body, fill=ink)
        y += int(body.size * 1.32)

    # the credit sits at the foot of the column, like a wall label
    credit_face = font("bold", TOKENS["type"]["caption"] - 2)
    credit_y = 736
    rule(draw, (margin, credit_y - 30), 120, "brass", 4)
    draw_tracked(draw, (margin, credit_y), "SOURCE", credit_face,
                 hex_rgb(TOKENS["color"]["ash"]), 2.0)
    draw_paragraph(draw, (margin, credit_y + 28), source_credit,
                   font("serif-light", TOKENS["type"]["caption"] + 2),
                   hex_rgb(TOKENS["color"]["archive"]), 800, 1.35)

    act_progress(draw, (margin, HEIGHT - TOKENS["grid"]["margin_y"] - 92), 6, int(beat.get("act") or 1))
    _footer(draw, "Long-form · English", "Archival evidence only")
    return image


def frame_quote(quote: str, attribution: str, source_credit: str) -> Image.Image:
    image, draw = _canvas()
    margin = TOKENS["grid"]["margin_x"]
    face = font("serif", TOKENS["type"]["h1"])
    y = 250
    for line in wrap(f"“{quote}”", face, WIDTH - margin * 2 - 220):
        draw.text((margin, y), line, font=face,
                  fill=hex_rgb(TOKENS["color"]["ink"]))
        y += int(face.size * 1.26)
    rule(draw, (margin, y + 24), 96, "stamp", 5)
    draw_tracked(draw, (margin + 128, y + 20), attribution.upper(),
                 font("bold", TOKENS["type"]["caption"] + 2),
                 hex_rgb(TOKENS["color"]["archive"]), 2.6)
    draw_paragraph(draw, (margin, y + 86), source_credit,
                   font("serif-light", TOKENS["type"]["caption"] + 2),
                   hex_rgb(TOKENS["color"]["ash"]), 1400, 1.4)
    _footer(draw, "Long-form · English", "Quotation verified")
    return image


def frame_stat(value: str, label: str, note: str, series: list[float] | None = None,
               labels: list[str] | None = None) -> Image.Image:
    image, draw = _canvas()
    margin = TOKENS["grid"]["margin_x"]
    face = font("black", TOKENS["type"]["display"])
    draw.text((margin - 6, 250), value, font=face, fill=hex_rgb(TOKENS["color"]["stamp"]))
    draw_tracked(draw, (margin, 424), label.upper(), font("bold", TOKENS["type"]["caption"] + 2),
                 hex_rgb(TOKENS["color"]["ink"]), 4.0)
    draw_paragraph(draw, (margin, 470), note, font("serif-light", TOKENS["type"]["body"]),
                   hex_rgb(TOKENS["color"]["archive"]), 760, 1.45)

    series = series or [18, 26, 31, 44, 58, 71, 84, 96]
    x0, y0, x1, y1 = 1080, 300, 1824, 760
    baseline = hex_rgb(TOKENS["color"]["ash"])
    draw.line([x0, y1, x1, y1], fill=baseline, width=2)
    draw.line([x0, y0, x0, y1], fill=baseline, width=2)
    peak = max(series) or 1
    step = (x1 - x0) / max(1, len(series) - 1)
    points = [(x0 + i * step, y1 - (value_ / peak) * (y1 - y0)) for i, value_ in enumerate(series)]
    draw.line(points, fill=hex_rgb(TOKENS["color"]["archive"]), width=4, joint="curve")
    draw.ellipse([points[-1][0] - 9, points[-1][1] - 9, points[-1][0] + 9, points[-1][1] + 9],
                 fill=hex_rgb(TOKENS["color"]["stamp"]))
    for index, text in enumerate(labels or []):
        if index >= len(points):
            break
        face_tick = font("bold", TOKENS["type"]["caption"] - 4)
        px, _ = points[index]
        width = face_tick.getlength(text)
        draw.text((px - width / 2, y1 + 16), text, font=face_tick,
                  fill=hex_rgb(TOKENS["color"]["ash"]))

    _footer(draw, "Long-form · English", "Figure from the dossier")
    return image


def frame_sources(sources: list[tuple[str, str]], attribution: str = "") -> Image.Image:
    image, draw = _canvas()
    margin = TOKENS["grid"]["margin_x"]
    draw_tracked(draw, (margin, 150), "SOURCES", font("bold", TOKENS["type"]["caption"]),
                 hex_rgb(TOKENS["color"]["stamp"]), 6.0)
    draw.text((margin, 196), "Everything in this episode is on the record.",
              font=font("black", TOKENS["type"]["h2"]), fill=hex_rgb(TOKENS["color"]["ink"]))
    rule(draw, (margin, 268), WIDTH - margin * 2, "brass", 3)

    y = 314
    right = WIDTH - margin
    for name, url in sources[:6]:
        draw.text((margin, y), name, font=font("bold", TOKENS["type"]["body"]),
                  fill=hex_rgb(TOKENS["color"]["ink"]))
        url_face = font("mono", TOKENS["type"]["caption"])
        draw.text((right - url_face.getlength(url), y + 6), url, font=url_face,
                  fill=hex_rgb(TOKENS["color"]["archive"]))
        draw.line([margin, y + 44, right, y + 44], fill=hex_rgb(TOKENS["color"]["ash"]), width=1)
        y += 66
    draw_paragraph(draw, (margin, min(y + 40, 880)),
                   "Archival images: public domain / licensed for monetised use. "
                   "Full dossier, licences and licence URLs are published with the episode.",
                   font("serif-light", TOKENS["type"]["caption"] + 2),
                   hex_rgb(TOKENS["color"]["ash"]), 1200, 1.4)
    _footer(draw, attribution or "Long-form · English", "Evidence over drama")
    return image


PREVIEW_SOURCES = [
    ("United States Holocaust Memorial Museum", "encyclopedia.ushmm.org"),
    ("Bundesarchiv (German Federal Archives)", "bundesarchiv.de"),
    ("Imperial War Museums", "iwm.org.uk"),
    ("National Archives (NARA)", "archives.gov"),
]


def build_previews(outdir: Path) -> list[Path]:
    outdir.mkdir(parents=True, exist_ok=True)
    topic = {
        "title": "How Hitler Took Power in 11 Months",
        "thesis": "A democratic republic dismantled itself from the inside.",
        "period": "1933 · 1934",
    }
    beat = {
        "act": 3,
        "act_name": "the-spark",
        "text": "The Reichstag burned on 27 February. By the next morning, "
                "the republic had signed away its own rights.",
    }
    frames = {
        "01-title.png": frame_title(topic),
        "02-lower-third.png": frame_lower_third(
            beat, "USHMM, “The Reichstag Fire”, encyclopedia.ushmm.org", "Archival plate · document"),
        "03-quote.png": frame_quote(
            "The decree of 28 February 1933 suspended the articles of the constitution.",
            "Reichstag Fire Decree, art. 1",
            "Text: Reichsgesetzblatt I 1933, 83 · via Bundesarchiv"),
        "04-stat.png": frame_stat(
            "44", "Reichstag seats held by the NSDAP, July 1932",
            "The party lost seats in November 1932 — and was invited into government anyway.",
            [12, 24, 30, 107, 196, 230], ["1928", "1930", "Jul 32", "Nov 32", "Mar 33", "Jul 33"]),
        "05-sources.png": frame_sources(PREVIEW_SOURCES),
    }
    paths = []
    for name, frame in frames.items():
        path = outdir / name
        frame.save(path, quality=95)
        paths.append(path)
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Documentary design system")
    parser.add_argument("--preview", metavar="DIR", help="write sample 1920x1080 frames")
    parser.add_argument("--tokens", action="store_true", help="print the design tokens")
    args = parser.parse_args(argv)

    if args.tokens:
        print(json.dumps(TOKENS, indent=2))
        return 0
    if args.preview:
        for path in build_previews(Path(args.preview)):
            print(path)
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
