#!/usr/bin/env python3
"""Watch Block Ville "clean poster" cover — generative, never a rotating template.

Owner instruction (2026-12-01)::

    بلا تناوب — كل miniature ما يشبهش إلى أخوه، إلى ما لا نهاية
    (اعرف واش من saison و ep و اكتب ذلك)

So there is **no template cycle** any more.  Every cover is generated from the
episode identity (season, episode, slug) plus a *nonce*: the design genome is a
continuous parameter set (structure, title position, alignment, hue, grading,
zoom, framing, inset, type scale, decorations) that never repeats, and the
publisher keeps re-generating with a new nonce until the perceptual fingerprint of
the result is different from every cover ever published.  The search space is
effectively infinite, so "no resemblance to its siblings" holds forever.

Every poster still states which season and episode it is, in a dedicated marker,
and the same label is written into the ledger, receipt and caption.
"""
from __future__ import annotations

import colorsys
import hashlib
import math
import re
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

BASE_DIR = Path(__file__).resolve().parent
FONT_BLACK = str(BASE_DIR / "fonts" / "Montserrat-Black.ttf")
FONT_BOLD = str(BASE_DIR / "fonts" / "Montserrat-Bold.ttf")

CLEAN_COVER_VERSION = "clean-poster-v2"
WIDTH, HEIGHT = 1080, 1920

STRUCTURES = ("frame", "band", "ghost", "split", "rail")
ALIGNS = ("left", "center", "right")
ACCENT_LINES = ("last", "first", "none")
DECORATIONS = ("double_frame", "brackets", "streak", "grain", "tick_rail", "corner_blocks")


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, max(8, int(size)))
    except Exception:  # pragma: no cover - font fallback
        return ImageFont.load_default()


def _clean(text: str) -> str:
    text = re.sub(r"[^A-Za-z0-9$%!?&'.,/•\- ]+", " ", str(text or "")).strip()
    return re.sub(r"\s+", " ", text).upper()


def _unit(seed: bytes, index: int) -> float:
    """A stable float in [0, 1) from one byte of the genome seed."""
    return seed[index % len(seed)] / 256.0


def _lerp(low: float, high: float, unit: float) -> float:
    return low + (high - low) * unit


# ---------------------------------------------------------------------------
# genome
# ---------------------------------------------------------------------------
def clean_cover_direction(episode: dict, nonce: int = 0) -> dict:
    """Generate one episode's poster genome (no rotation, no fixed cycle)."""
    season_num = int(episode.get("season_num") or 1)
    ep_num = int(episode.get("ep_num") or 1)
    episode_id = str(episode.get("episode_id") or episode.get("ep_slug") or f"s{season_num}e{ep_num}")
    seed_text = f"{CLEAN_COVER_VERSION}:{season_num}:{ep_num}:{episode_id}:{nonce}"
    seed = hashlib.sha256(seed_text.encode()).digest()

    structure = STRUCTURES[seed[0] % len(STRUCTURES)]
    align = ALIGNS[seed[1] % len(ALIGNS)]
    anchor_y = _lerp(0.30, 0.74, _unit(seed, 2))
    hue = _lerp(196.0, 332.0, _unit(seed, 3))
    saturation = _lerp(0.58, 0.88, _unit(seed, 4))
    glow_value = _lerp(0.80, 1.0, _unit(seed, 5))
    zoom = _lerp(1.0, 1.12, _unit(seed, 6))
    x_bias = _lerp(-0.16, 0.16, _unit(seed, 7))
    y_bias = _lerp(-0.16, 0.16, _unit(seed, 8))
    inset = int(round(_lerp(30.0, 76.0, _unit(seed, 9))))
    type_scale = _lerp(0.86, 1.16, _unit(seed, 10))
    grade = _lerp(0.40, 0.74, _unit(seed, 11))
    accent_line = ACCENT_LINES[seed[12] % len(ACCENT_LINES)]
    tilt = _lerp(-7.0, 7.0, _unit(seed, 13))
    # Two or three decorative layers, chosen from a six-element pool.
    wanted = 2 + (seed[14] % 2)
    decor = [DECORATIONS[i] for i in range(len(DECORATIONS)) if _unit(seed, 15 + i) > 0.55][:wanted]

    def _rgb(h: float, s: float, v: float) -> list[int]:
        return [int(round(c * 255)) for c in colorsys.hsv_to_rgb((h % 360.0) / 360.0, s, v)]

    accent = _rgb(hue, saturation, 1.0)
    glow = _rgb(hue + 10, min(1.0, saturation + 0.12), glow_value)
    tint = _rgb(hue - 8, min(0.95, saturation + 0.10), _lerp(0.12, 0.26, _unit(seed, 16)))
    label = f"S{season_num} · EP {ep_num:02d}"

    recipe = (
        f"{CLEAN_COVER_VERSION}:{structure}:{align}:{accent_line}:"
        f"y{int(round(anchor_y * 100)):02d}:h{int(round(hue)):03d}:"
        f"s{int(round(saturation * 100)):02d}:z{int(round(zoom * 100)):03d}:"
        f"x{int(round((x_bias + 0.2) * 100)):02d}:y{int(round((y_bias + 0.2) * 100)):02d}:"
        f"i{inset:02d}:t{int(round(type_scale * 100)):03d}:g{int(round(grade * 100)):02d}:"
        f"n{nonce:02d}"
    )
    return {
        "version": CLEAN_COVER_VERSION,
        "episode_id": episode_id,
        "season_num": season_num,
        "ep_num": ep_num,
        "label": label,
        "nonce": nonce,
        "structure": structure,
        "align": align,
        "accent_line": accent_line,
        "anchor_y": round(anchor_y, 4),
        "hue": int(round(hue)),
        "accent_rgb": accent,
        "glow_rgb": glow,
        "tint_rgb": tint,
        "hero_zoom": round(zoom, 4),
        "hero_x_bias": round(x_bias, 4),
        "hero_y_bias": round(y_bias, 4),
        "frame_inset": inset,
        "type_scale": round(type_scale, 4),
        "grade_strength": round(grade, 4),
        "tilt": round(tilt, 2),
        "decoration": decor,
        "recipe": recipe,
        "id": hashlib.sha256(recipe.encode()).hexdigest()[:16],
    }


# ---------------------------------------------------------------------------
# plate
# ---------------------------------------------------------------------------
def _cover_fill(shot: Image.Image, direction: dict) -> Image.Image:
    """Crop the real still to a native 1080x1920 plate around the hero."""
    shot = shot.convert("RGB")
    zoom = float(direction["hero_zoom"])
    target_ratio = WIDTH / float(HEIGHT)
    width, height = shot.size
    ratio = width / float(max(1, height))

    if ratio > target_ratio:
        crop_h = height
        crop_w = int(round(height * target_ratio))
        left = (width - crop_w) // 2 + int(direction["hero_x_bias"] * (width - crop_w) / 2.0)
        top = 0
    else:
        crop_w = width
        crop_h = int(round(width / target_ratio))
        top = (height - crop_h) // 2 + int(direction["hero_y_bias"] * (height - crop_h) / 2.0)
        left = 0
    if zoom > 1.0:
        crop_w = max(64, int(round(crop_w / zoom)))
        crop_h = max(64, int(round(crop_h / zoom)))
    left = max(0, min(width - crop_w, left))
    top = max(0, min(height - crop_h, top))
    return shot.crop((left, top, left + crop_w, top + crop_h)).resize(
        (WIDTH, HEIGHT), Image.LANCZOS
    )


def _violet_grade(plate: Image.Image, direction: dict) -> Image.Image:
    """Push the still into the neon house mood without losing the real photo."""
    strength = float(direction["grade_strength"])
    plate = ImageEnhance.Color(plate).enhance(1.12)
    plate = ImageEnhance.Contrast(plate).enhance(1.20)
    plate = ImageEnhance.Brightness(plate).enhance(0.90)

    luminance = plate.convert("L")
    tint = Image.new("RGB", plate.size, tuple(direction["tint_rgb"]))
    lit = Image.new("RGB", plate.size, tuple(direction["accent_rgb"]))
    duotone = Image.composite(lit, tint, luminance)
    plate = ImageChops.blend(plate, ImageChops.blend(duotone, plate, 0.30), strength)
    plate = ImageChops.blend(
        plate, Image.new("RGB", plate.size, tuple(direction["tint_rgb"])), 0.12
    )

    # Soft neon light behind the hero.
    glow_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow_layer)
    cx = WIDTH // 2 + int(direction["hero_x_bias"] * 260)
    cy = int(HEIGHT * direction["anchor_y"])
    for step in range(7, 0, -1):
        radius = int(380 * step / 7.0)
        alpha = int(26 * (1.0 - step / 7.0) + 8)
        gdraw.ellipse(
            [cx - radius, cy - radius, cx + radius * 2 // 3, cy + radius * 2 // 3],
            fill=(*direction["glow_rgb"], alpha),
        )
    plate = Image.alpha_composite(
        plate.convert("RGBA"), glow_layer.filter(ImageFilter.GaussianBlur(90))
    ).convert("RGB")

    vignette = Image.new("L", (WIDTH, HEIGHT), 0)
    ImageDraw.Draw(vignette).ellipse([-120, -120, WIDTH + 120, HEIGHT + 120], fill=255)
    vignette = vignette.filter(ImageFilter.GaussianBlur(210))
    dark = Image.new(
        "RGB", (WIDTH, HEIGHT), tuple(max(0, c - 6) for c in direction["tint_rgb"])
    )
    return Image.composite(plate, dark, vignette)


# ---------------------------------------------------------------------------
# typography
# ---------------------------------------------------------------------------
def _text_block(episode: dict) -> tuple[str, str]:
    top = _clean(episode.get("thumb_top") or "")
    bottom = _clean(episode.get("thumb_bottom") or "")
    if not top or not bottom:
        title = _clean(episode.get("title", "NEW BLOCKVILLE LAW"))
        title = re.sub(
            r"\b(S[0-9]+|EP[0-9]+|BLOCKVILLE|THE|A|AN|TO|OF|FOR|AND|WITH)\b", " ", title
        )
        words = [word for word in title.split() if len(word) >= 2]
        top = top or (" ".join(words[:2]) or "NEW LAW")
        bottom = bottom or (" ".join(words[2:4]) or "IN TOWN!")
    return top[:18].strip(), bottom[:16].strip()


def _wrap(draw: ImageDraw.ImageDraw, words: list[str], font, max_w: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        if draw.textlength(trial, font=font) <= max_w or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _fit_title(draw: ImageDraw.ImageDraw, top: str, bottom: str, max_w: int, max_h: int):
    for size in range(210, 60, -2):
        font = _font(FONT_BLACK, size)
        candidates = [
            [top, bottom],
            _wrap(draw, top.split(), font, max_w) + _wrap(draw, bottom.split(), font, max_w),
        ]
        for lines in candidates:
            if not lines or len(lines) > 3:
                continue
            if max(draw.textlength(line, font=font) for line in lines) > max_w:
                continue
            if size * 1.08 * len(lines) > max_h:
                continue
            return font, lines, size
    return _font(FONT_BLACK, 60), [top, bottom], 60


def _draw_tracked(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill,
    y: int,
    tracking: int,
    align: str,
    margin: int,
) -> float:
    widths = [draw.textlength(char, font=font) for char in text]
    total = sum(widths) + tracking * max(0, len(text) - 1)
    if align == "center":
        x = (WIDTH - total) / 2.0
    elif align == "right":
        x = WIDTH - margin - total
    else:
        x = float(margin)
    for char, width in zip(text, widths):
        draw.text((x, y), char, font=font, fill=fill)
        x += width + tracking
    return total


def _draw_glow_text(
    canvas: Image.Image,
    text: str,
    font,
    position,
    fill,
    glow_rgb,
    anchor: str,
) -> None:
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).text(position, text, font=font, fill=(*glow_rgb, 255), anchor=anchor)
    canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(24)))
    ImageDraw.Draw(canvas).text(position, text, font=font, fill=fill, anchor=anchor)


# ---------------------------------------------------------------------------
# render
# ---------------------------------------------------------------------------
def render_clean_cover(
    clean_shot_path: str | Path,
    episode: dict,
    out_jpg: str | Path,
    direction: dict | None = None,
) -> Path:
    """Render the 1080x1920 clean poster for one episode."""
    direction = direction or clean_cover_direction(episode)
    out_jpg = Path(out_jpg)
    out_jpg.parent.mkdir(parents=True, exist_ok=True)

    with Image.open(clean_shot_path) as shot:
        plate = _violet_grade(_cover_fill(shot, direction), direction)

    canvas = plate.convert("RGBA")
    accent = tuple(direction["accent_rgb"])
    glow_rgb = tuple(direction["glow_rgb"])
    tint = tuple(direction["tint_rgb"])
    inset = int(direction["frame_inset"])
    margin = inset + 36
    align = direction["align"]
    structure = direction["structure"]

    top_text, bottom_text = _text_block(episode)
    probe = ImageDraw.Draw(canvas)
    max_h = int(470 * float(direction["type_scale"]))
    title_font, lines, title_size = _fit_title(
        probe, top_text, bottom_text, WIDTH - 2 * margin, max_h
    )
    brand_font = _font(FONT_BOLD, 30)
    micro_font = _font(FONT_BOLD, 26)
    marker_font = _font(FONT_BLACK, 34)

    line_step = int(title_size * 1.08)
    block_h = line_step * len(lines)
    block_top = int(HEIGHT * float(direction["anchor_y"]) - block_h / 2.0)
    block_top = max(inset + 190, min(HEIGHT - inset - 240 - block_h, block_top))

    label = str(direction.get("label") or f"S{direction['season_num']} · EP {direction['ep_num']:02d}")

    # ---------------------------------------------------------------- structure
    if structure in ("band", "split", "rail"):
        panel = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        pdraw = ImageDraw.Draw(panel)
        if structure == "band":
            top = max(inset + 60, block_top - 96)
            bottom = min(HEIGHT - inset, block_top + block_h + 112)
            pdraw.rectangle([0, top, WIDTH, bottom], fill=(*tint, 216))
            pdraw.rectangle([0, top, WIDTH, top + 5], fill=(*accent, 235))
        elif structure == "split":
            # Diagonal hard split: the poster is cut in two neon planes.
            cut = int(HEIGHT * _lerp(0.58, 0.78, _unit(hashlib.sha256(direction["recipe"].encode()).digest(), 0)))
            pdraw.polygon(
                [(0, cut), (WIDTH, cut - 210), (WIDTH, HEIGHT), (0, HEIGHT)],
                fill=(*tint, 218),
            )
            pdraw.line([(0, cut), (WIDTH, cut - 210)], fill=(*accent, 220), width=6)
        else:  # rail — narrow neon spine on one side
            side_right = align != "right"
            x0 = WIDTH - inset - 26 if side_right else inset
            pdraw.rectangle([x0, inset + 120, x0 + 26, HEIGHT - inset - 200],
                            fill=(*accent, 120))
            pdraw.rectangle([x0 + 8, inset + 130, x0 + 18, HEIGHT - inset - 210],
                            fill=(255, 255, 255, 70))
        canvas.alpha_composite(panel)
    elif structure == "ghost":
        back = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        bdraw = ImageDraw.Draw(back)
        for y in range(0, HEIGHT):
            weight = 1.0 - abs(y - (block_top + block_h / 2)) / (HEIGHT * 0.52)
            alpha = int(max(0.0, weight) * 132)
            if alpha:
                bdraw.line([(0, y), (WIDTH, y)], fill=(8, 5, 22, alpha))
        canvas.alpha_composite(back)
        ghost_font = _font(FONT_BLACK, int(_lerp(240, 340, _unit(
            hashlib.sha256(direction["recipe"].encode()).digest(), 3))))
        ghost = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        ImageDraw.Draw(ghost).text(
            (-30, block_top + block_h + 30), lines[-1][:9], font=ghost_font,
            fill=(*accent, 52), anchor="la",
        )
        canvas.alpha_composite(ghost.filter(ImageFilter.GaussianBlur(1.5)))
    else:  # frame only — gentle scrim behind the type
        scrim = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(scrim)
        scrim_top = max(0, block_top - 240)
        for y in range(scrim_top, HEIGHT):
            progress = (y - scrim_top) / float(max(1, HEIGHT - scrim_top))
            sdraw.line([(0, y), (WIDTH, y)], fill=(6, 4, 18, int(190 * progress ** 1.15)))
        canvas.alpha_composite(scrim)

    # ----------------------------------------------------------------- decor
    decor = set(direction.get("decoration") or [])
    if "double_frame" in decor:
        glow_frame = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        ImageDraw.Draw(glow_frame).rectangle(
            [inset - 10, inset - 10, WIDTH - inset + 10, HEIGHT - inset + 10],
            outline=(*accent, 150), width=8,
        )
        canvas.alpha_composite(glow_frame.filter(ImageFilter.GaussianBlur(12)))
    if "streak" in decor:
        streak = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        sd = ImageDraw.Draw(streak)
        y0 = int(HEIGHT * _lerp(0.15, 0.7, _unit(hashlib.sha256(direction["recipe"].encode()).digest(), 5)))
        sd.line([(-200, y0 + 320), (WIDTH + 200, y0 - 120)], fill=(255, 255, 255, 34), width=3)
        sd.line([(-200, y0 + 360), (WIDTH + 200, y0 - 80)], fill=(*accent, 26), width=1)
        canvas.alpha_composite(streak)
    if "corner_blocks" in decor:
        blocks = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        bd = ImageDraw.Draw(blocks)
        for dx in (0, 1):
            for dy in (0, 1):
                x = inset if dx == 0 else WIDTH - inset
                y = inset if dy == 0 else HEIGHT - inset
                bd.rectangle(
                    [min(x, x + (-1 if dx else 1) * 54), min(y, y + (-1 if dy else 1) * 10),
                     max(x, x + (-1 if dx else 1) * 54), max(y, y + (-1 if dy else 1) * 10)],
                    fill=(*accent, 210),
                )
        canvas.alpha_composite(blocks)
    if "tick_rail" in decor:
        ticks = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        td = ImageDraw.Draw(ticks)
        for index in range(9):
            y = inset + 200 + index * 92
            td.rectangle([margin, y, margin + 26, y + 4], fill=(255, 255, 255, 92))
        canvas.alpha_composite(ticks)

    # ------------------------------------------------------------ thin frame
    frame = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    fdraw = ImageDraw.Draw(frame)
    fdraw.rectangle(
        [inset, inset, WIDTH - inset, HEIGHT - inset],
        outline=(255, 255, 255, 118), width=4,
    )
    fdraw.rectangle(
        [inset + 10, inset + 10, WIDTH - inset - 10, HEIGHT - inset - 10],
        outline=(*accent, 54), width=1,
    )
    canvas.alpha_composite(frame)
    if "brackets" in decor:
        brackets = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        bd = ImageDraw.Draw(brackets)
        arm = 74
        for cx, cy, sx, sy in (
            (inset + 26, inset + 26, 1, 1),
            (WIDTH - inset - 26, inset + 26, -1, 1),
            (inset + 26, HEIGHT - inset - 26, 1, -1),
            (WIDTH - inset - 26, HEIGHT - inset - 26, -1, -1),
        ):
            bd.line([(cx, cy), (cx + sx * arm, cy)], fill=(*accent, 190), width=5)
            bd.line([(cx, cy), (cx, cy + sy * arm)], fill=(*accent, 190), width=5)
        canvas.alpha_composite(brackets)

    # ------------------------------------------------------- brand + S/E label
    top_scrim = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    tsd = ImageDraw.Draw(top_scrim)
    for y in range(0, 300):
        tsd.line([(0, y), (WIDTH, y)], fill=(5, 3, 16, int(150 * (1.0 - y / 300.0) ** 1.3)))
    canvas.alpha_composite(top_scrim)

    brand_y = inset + 56
    draw = ImageDraw.Draw(canvas)
    brand_align = "left" if align == "left" else ("right" if align == "right" else "center")
    _draw_tracked(draw, "WATCH BLOCK VILLE", brand_font, (240, 236, 255, 216),
                  brand_y, 8, brand_align, margin)
    # Season + episode marker — always written, on the opposite side of the brand.
    marker = label
    marker_w = draw.textlength(marker, font=marker_font) + 44
    marker_x = (WIDTH - marker_w) / 2.0 if brand_align == "center" else (
        margin if brand_align == "right" else WIDTH - margin - marker_w
    )
    draw.rounded_rectangle(
        [marker_x, brand_y + 52, marker_x + marker_w, brand_y + 52 + 56],
        radius=8, outline=(*accent, 210), width=3,
    )
    draw.text(
        (marker_x + marker_w / 2.0, brand_y + 52 + 28),
        marker, font=marker_font, fill=(255, 255, 255, 240), anchor="mm",
    )

    # ------------------------------------------------------------------- name
    for index, line in enumerate(lines):
        if direction["accent_line"] == "all":
            fill = (*accent, 255)
        elif direction["accent_line"] == "first":
            fill = (*accent, 255) if index == 0 else (255, 255, 255, 255)
        elif direction["accent_line"] == "none":
            fill = (255, 255, 255, 255)
        else:  # "last"
            fill = (*accent, 255) if index == len(lines) - 1 else (255, 255, 255, 255)
        y = block_top + index * line_step + line_step // 2
        if align == "center":
            position, anchor = (WIDTH // 2, y), "mm"
        elif align == "right":
            position, anchor = (WIDTH - margin, y), "rm"
        else:
            position, anchor = (margin, y), "lm"
        _draw_glow_text(canvas, line, title_font, position, fill, glow_rgb, anchor)

    # --------------------------------------------------------------- microline
    micro_align = {"left": "left", "center": "center", "right": "right"}[align]
    _draw_tracked(
        ImageDraw.Draw(canvas),
        f"SEASON {int(direction['season_num'])} • EPISODE {int(direction['ep_num']):02d}",
        micro_font, (226, 220, 250, 170),
        min(HEIGHT - inset - 74, block_top + block_h + 40), 6, micro_align, margin,
    )

    if "grain" in decor:
        noise = Image.effect_noise((WIDTH, HEIGHT), 24).convert("L")
        grain = Image.merge(
            "RGBA", (noise, noise, noise, Image.new("L", (WIDTH, HEIGHT), 20))
        )
        canvas = Image.alpha_composite(canvas, grain)

    canvas.convert("RGB").save(out_jpg, quality=94, optimize=True)
    print(
        f"[CLEAN COVER] {out_jpg.name} | {structure}/{align}/{direction['accent_line']} "
        f"hue={direction['hue']} size={title_size}px nonce={direction['nonce']} "
        f"| {label} | '{' / '.join(lines)}'",
        flush=True,
    )
    return out_jpg
