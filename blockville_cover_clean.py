#!/usr/bin/env python3
"""Watch Block Ville "clean poster" cover — the owner-approved reference style.

Design contract (owner instruction, 2026-12-01)::

    الصورة الحقيقية + الإطار الرقيق + الاسم الكبير فقط

* the real 3D still is the poster (no comic badges, pills, stamps or emoji);
* one thin inset hairline frame holds the composition;
* one very large name, nothing else — a tiny brand line above it and a tiny
  ``S1 • EP 04`` microline below it.

The house look is the violet/neon reference set: deep violet grade, soft purple
light behind the title, crisp white and violet type.  Every episode still gets a
*different* poster: anchor position, alignment, glow hue, hero framing and grade
strength rotate deterministically, so the fail-closed uniqueness gate in
:mod:`blockville_social_policy` keeps passing episode after episode.
"""
from __future__ import annotations

import colorsys
import hashlib
import re
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

BASE_DIR = Path(__file__).resolve().parent
FONT_BLACK = str(BASE_DIR / "fonts" / "Montserrat-Black.ttf")
FONT_BOLD = str(BASE_DIR / "fonts" / "Montserrat-Bold.ttf")

CLEAN_COVER_VERSION = "clean-poster-v1"
WIDTH, HEIGHT = 1080, 1920

ANCHORS = ("lower", "upper", "middle")
ALIGNS = ("left", "center")
STRENGTHS = ("soft", "medium", "deep")
VARIANTS = ("frame_only", "band", "ghost")


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size)
    except Exception:  # pragma: no cover - font fallback
        return ImageFont.load_default()


def _clean(text: str) -> str:
    text = re.sub(r"[^A-Za-z0-9$%!?&'.,/•\- ]+", " ", str(text or "")).strip()
    return re.sub(r"\s+", " ", text).upper()


def clean_cover_direction(episode: dict) -> dict:
    """Deterministic, per-episode poster recipe (never a reused template)."""
    season_num = int(episode.get("season_num") or 1)
    ep_num = int(episode.get("ep_num") or 1)
    episode_id = str(episode.get("episode_id") or episode.get("ep_slug") or f"s{season_num}e{ep_num}")
    seed = hashlib.sha256(f"{CLEAN_COVER_VERSION}:{season_num}:{ep_num}:{episode_id}".encode()).digest()

    # Nine distinct poster structures (3 variants x 3 anchors) before any repeat,
    # so every new video really gets a new miniature.
    variant = VARIANTS[(ep_num - 1) % len(VARIANTS)]
    anchor = ANCHORS[(((ep_num - 1) // len(VARIANTS)) + season_num - 1) % len(ANCHORS)]
    align = ALIGNS[(seed[0] + ep_num) % len(ALIGNS)]
    strength = STRENGTHS[((ep_num - 1) // 2 + season_num) % len(STRENGTHS)]
    hue = 258 + (seed[1] % 27)  # 258..284 deg — always the violet house family
    zoom = 1.0 + 0.035 * (seed[2] % 4)  # 1.00..1.105
    x_bias = (-0.10, 0.0, 0.10)[seed[3] % 3]
    y_bias = (-0.06, 0.0, 0.06)[seed[4] % 3]
    inset = 40 + 8 * (seed[5] % 4)  # thin frame inset 40..64 px
    ghost = bool(seed[6] % 3 == 0)  # faint oversized ghost word behind the hero

    def _rgb(h: float, s: float, v: float) -> list[int]:
        return [int(round(c * 255)) for c in colorsys.hsv_to_rgb((h % 360) / 360.0, s, v)]

    accent = _rgb(hue, 0.72, 1.0)
    glow = _rgb(hue + 8, 0.85, 0.92)
    tint = _rgb(hue - 6, 0.78, 0.20)
    recipe = (
        f"{CLEAN_COVER_VERSION}:{variant}:{anchor}:{align}:{strength}:"
        f"h{hue:03d}:z{int(round(zoom * 100)):03d}:"
        f"x{int(round((x_bias + 0.2) * 100)):02d}:y{int(round((y_bias + 0.2) * 100)):02d}:i{inset:02d}"
    )
    return {
        "version": CLEAN_COVER_VERSION,
        "episode_id": episode_id,
        "layout_variant": variant,
        "anchor": anchor,
        "align": align,
        "strength": strength,
        "hue": hue,
        "accent_rgb": accent,
        "glow_rgb": glow,
        "tint_rgb": tint,
        "hero_zoom": round(zoom, 3),
        "hero_x_bias": x_bias,
        "hero_y_bias": y_bias,
        "frame_inset": inset,
        "ghost_word": ghost,
        "recipe": recipe,
        "id": hashlib.sha256(recipe.encode()).hexdigest()[:16],
    }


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
    """Push the still into the violet house mood without losing the real photo."""
    strength = {"soft": 0.46, "medium": 0.58, "deep": 0.70}[direction["strength"]]
    plate = ImageEnhance.Color(plate).enhance(1.16)
    plate = ImageEnhance.Contrast(plate).enhance(1.22)
    plate = ImageEnhance.Brightness(plate).enhance(0.80)

    # Violet duotone blended over the frame.
    luminance = plate.convert("L")
    tint = Image.new("RGB", plate.size, tuple(direction["tint_rgb"]))
    lit = Image.new("RGB", plate.size, tuple(direction["accent_rgb"]))
    duotone = Image.composite(lit, tint, luminance)
    plate = ImageChops.blend(plate, ImageChops.blend(duotone, plate, 0.30), strength)
    # Deep reference-set mood: keep the hero lit, sink the rest into the violet.
    plate = ImageChops.blend(
        plate, Image.new("RGB", plate.size, tuple(direction["tint_rgb"])), 0.18
    )

    # Neon rim light behind the hero position + strong cinema vignette.
    glow_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow_layer)
    cx = WIDTH // 2 + int(direction["hero_x_bias"] * 220)
    cy = int(HEIGHT * (0.30 if direction["anchor"] == "upper" else 0.42))
    for step in range(7, 0, -1):
        radius = int(360 * step / 7.0)
        alpha = int(26 * (1.0 - step / 7.0) + 8)
        gdraw.ellipse([cx - radius, cy - radius, cx + radius * 2 // 3, cy + radius * 2 // 3],
                      fill=(*direction["glow_rgb"], alpha))
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(90))
    plate = Image.alpha_composite(plate.convert("RGBA"), glow_layer).convert("RGB")

    vignette = Image.new("L", (WIDTH, HEIGHT), 0)
    vdraw = ImageDraw.Draw(vignette)
    pad = 120
    vdraw.ellipse([-pad, -pad, WIDTH + pad, HEIGHT + pad], fill=255)
    vignette = vignette.filter(ImageFilter.GaussianBlur(210))
    dark = Image.new("RGB", (WIDTH, HEIGHT), tuple(max(0, c - 6) for c in direction["tint_rgb"]))
    return Image.composite(plate, dark, vignette)


def _text_block(episode: dict) -> tuple[str, str, str]:
    top = _clean(episode.get("thumb_top") or "")
    bottom = _clean(episode.get("thumb_bottom") or "")
    if not top or not bottom:
        title = _clean(episode.get("title", "NEW BLOCKVILLE LAW"))
        title = re.sub(r"\b(S[0-9]+|EP[0-9]+|BLOCKVILLE|THE|A|AN|TO|OF|FOR|AND|WITH)\b", " ", title)
        words = [word for word in title.split() if len(word) >= 2]
        top = top or (" ".join(words[:2]) or "NEW LAW")
        bottom = bottom or (" ".join(words[2:4]) or "IN TOWN!")
    stamp = _clean(episode.get("thumb_stamp") or "")
    if not stamp:
        stamp = f"S{int(episode.get('season_num') or 1)} • EP {int(episode.get('ep_num') or 1):02d}"
    return top[:18].strip(), bottom[:16].strip(), stamp[:18].strip()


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
    """Biggest type that keeps the name on two or three clean lines."""
    for size in range(210, 60, -2):
        font = _font(FONT_BLACK, size)
        # Never break across the semantic top/bottom boundary: the hook line and
        # its punchline stay grouped, each wrapped on its own when needed.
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
    font = _font(FONT_BLACK, 60)
    return font, [top, bottom], 60


def _draw_tracked(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill,
    y: int,
    tracking: int,
    align: str,
    margin: int,
) -> None:
    widths = [draw.textlength(char, font=font) for char in text]
    total = sum(widths) + tracking * max(0, len(text) - 1)
    x = (WIDTH - total) / 2.0 if align == "center" else float(margin)
    for char, width in zip(text, widths):
        draw.text((x, y), char, font=font, fill=fill)
        x += width + tracking


def _draw_glow_text(
    canvas: Image.Image,
    text: str,
    font: ImageFont.FreeTypeFont,
    position: tuple[int, int],
    fill,
    glow_rgb,
    anchor: str,
) -> None:
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).text(position, text, font=font, fill=(*glow_rgb, 255), anchor=anchor)
    glow = glow.filter(ImageFilter.GaussianBlur(26))
    canvas.alpha_composite(glow)
    ImageDraw.Draw(canvas).text(position, text, font=font, fill=fill, anchor=anchor)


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
    inset = int(direction["frame_inset"])
    margin = inset + 36
    align = direction["align"]
    anchor = direction["anchor"]

    top_text, bottom_text, stamp_text = _text_block(episode)
    probe = ImageDraw.Draw(canvas)
    title_font, lines, title_size = _fit_title(probe, top_text, bottom_text, WIDTH - 2 * margin, 470)
    brand_font = _font(FONT_BOLD, 30)
    micro_font = _font(FONT_BOLD, 28)

    line_step = int(title_size * 1.08)
    block_h = line_step * len(lines)
    brand_y = inset + 118
    if anchor == "lower":
        block_top = HEIGHT - 420 - block_h
    elif anchor == "upper":
        block_top = brand_y + 122
    else:
        block_top = int(HEIGHT * 0.47 - block_h / 2.0)

    variant = str(direction.get("layout_variant") or "frame_only")
    micro_y = min(HEIGHT - inset - 96, block_top + block_h + 34)

    # Favicon-grade legibility scrim (variant dependent, never a lazy black bar).
    if variant == "band":
        band_top = max(inset + 60, block_top - 96)
        band_bottom = min(HEIGHT - inset, block_top + block_h + 112)
        band = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        bdraw = ImageDraw.Draw(band)
        bdraw.rectangle([0, band_top, WIDTH, band_bottom],
                        fill=(*direction["tint_rgb"], 244))
        bdraw.rectangle([0, band_top, WIDTH, band_top + 5], fill=(*accent, 235))
        canvas.alpha_composite(band)
        brand_y = band_top + 46 if brand_y > band_top else brand_y
        micro_y = min(band_bottom - 74, block_top + block_h + 26)
    elif variant == "ghost":
        back = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        bdraw = ImageDraw.Draw(back)
        for y in range(0, HEIGHT):
            weight = 1.0 - abs(y - (block_top + block_h / 2)) / (HEIGHT * 0.75)
            alpha = int(max(0.0, weight) * 150)
            if alpha:
                bdraw.line([(0, y), (WIDTH, y)], fill=(8, 5, 22, alpha))
        canvas.alpha_composite(back)
        ghost_font = _font(FONT_BLACK, 300)
        ghost = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        ImageDraw.Draw(ghost).text(
            (-40, block_top + block_h + 40), lines[-1][:9], font=ghost_font,
            fill=(*accent, 54), anchor="la",
        )
        canvas.alpha_composite(ghost.filter(ImageFilter.GaussianBlur(1.5)))
    else:
        scrim = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(scrim)
        scrim_top = max(0, block_top - 260)
        for y in range(scrim_top, HEIGHT):
            progress = (y - scrim_top) / float(max(1, HEIGHT - scrim_top))
            sdraw.line([(0, y), (WIDTH, y)], fill=(6, 4, 18, int(200 * progress ** 1.15)))
        canvas.alpha_composite(scrim)
        if direction["ghost_word"]:
            ghost_font = _font(FONT_BLACK, 300)
            ghost = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
            ImageDraw.Draw(ghost).text(
                (WIDTH // 2, block_top - 60), lines[0][:9], font=ghost_font,
                fill=(*accent, 26), anchor="mm",
            )
            canvas.alpha_composite(ghost.filter(ImageFilter.GaussianBlur(3)))

    # Thin house frame + a whisper of top scrim so the brand line always reads.
    top_scrim = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    tdraw = ImageDraw.Draw(top_scrim)
    for y in range(0, 300):
        tdraw.line([(0, y), (WIDTH, y)], fill=(5, 3, 16, int(150 * (1.0 - y / 300.0) ** 1.3)))
    canvas.alpha_composite(top_scrim)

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

    # Tiny brand line + hairline (always top, outside TikTok's caption rails).
    _draw_tracked(ImageDraw.Draw(canvas), "WATCH BLOCK VILLE", brand_font,
                  (240, 236, 255, 216), brand_y, 9, align, margin)
    hairline = ImageDraw.Draw(canvas)
    line_w = 132
    line_x = (WIDTH - line_w) // 2 if align == "center" else margin
    hairline.rectangle([line_x, brand_y + 52, line_x + line_w, brand_y + 56],
                       fill=(*accent, 210))

    # The name — white first line, violet second line, soft neon bloom.
    for index, line in enumerate(lines):
        fill = (*accent, 255) if index == len(lines) - 1 else (255, 255, 255, 255)
        y = block_top + index * line_step + line_step // 2
        x = WIDTH // 2 if align == "center" else margin
        text_anchor = "mm" if align == "center" else "lm"
        _draw_glow_text(canvas, line, title_font, (x, y), fill, glow_rgb, text_anchor)

    # Micro line under the name.
    _draw_tracked(ImageDraw.Draw(canvas), stamp_text, micro_font,
                  (226, 220, 250, 178), micro_y, 7, align, margin)

    canvas.convert("RGB").save(out_jpg, quality=94, optimize=True)
    print(
        f"[CLEAN COVER] {out_jpg.name} | {direction['layout_variant']}/"
        f"{direction['anchor']}/{direction['align']}/{direction['strength']} "
        f"hue={direction['hue']} size={title_size}px "
        f"| '{' / '.join(lines)}' ({out_jpg.stat().st_size / 1024:.0f} KB)",
        flush=True,
    )
    return out_jpg
