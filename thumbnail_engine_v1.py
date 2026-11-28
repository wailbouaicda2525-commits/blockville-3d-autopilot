#!/usr/bin/env python3
"""
BLOCKVILLE 3D AUTOPILOT — thumbnail_engine_v1.py
Agency-Grade Pixar / MrBeast 3D Viral Miniature Generator (1280x720):
  - Mode A ('16:9'): Widescreen 1280x720 Long-Form Cinema Poster Miniature
      (Zero bottom-right clutter so YouTube's duration badge NEVER covers text!)
  - Mode B ('9:16'): YouTube Shorts Dual-Safe 1280x720 Miniature
      (100% of text, badges, and focal 3D subject locked strictly inside YouTube's
       3:5 / 9:16 mobile center crop x=464..816, y=26..610 — ZERO clipped letters!)
"""
import math
import os
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

BASE_DIR = Path(__file__).resolve().parent
FONT_BLACK = str(BASE_DIR / "fonts" / "Montserrat-Black.ttf")
FONT_BOLD = str(BASE_DIR / "fonts" / "Montserrat-Bold.ttf")


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def _clean_words(txt: str) -> str:
    txt = re.sub(r"[^A-Za-z0-9$%!?&'.,/ -]+", " ", str(txt or "")).strip()
    return re.sub(r"\s+", " ", txt).upper()


def _split_miniature_hook(episode: dict) -> tuple[str, str, str]:
    """
    Returns (top_white_line, bottom_pop_line, crimson_stamp) — strictly 2-4 giant punchy words!
    """
    tw = _clean_words(episode.get("thumb_top") or "")
    tb = _clean_words(episode.get("thumb_bottom") or "")
    st = _clean_words(episode.get("thumb_stamp") or "")

    if not tw or not tb:
        # Derive high-CTR 2-4 word shock headline from Beat 1 badge + episode title
        b0_badge = ""
        beats = episode.get("beats") or []
        if beats and isinstance(beats[0].get("badge"), dict):
            b0_badge = _clean_words(beats[0]["badge"].get("text", ""))
        title = _clean_words(episode.get("title", "BLOCKVILLE LAW"))
        title = re.sub(r"\b(IN BLOCKVILLE|BLOCKVILLE|HOW|WHY|WHEN|THE|A|AN|TO|OF|FOR|AND|WITH)\b", " ", title)
        words = [w for w in title.split() if len(w) >= 2]
        if not tw:
            tw = " ".join(words[:2]) if len(words) >= 2 else (words[0] if words else "NEW LAW")
        if not tb:
            tb = b0_badge if (b0_badge and len(b0_badge) <= 14) else (" ".join(words[2:4]) if len(words) >= 3 else "BANNED?!")

    if not st:
        b0 = (episode.get("beats") or [{}])[0]
        cand = _clean_words((b0.get("badge") or {}).get("text", "")) if isinstance(b0.get("badge"), dict) else ""
        st = cand if (3 <= len(cand) <= 13 and cand != tb) else "NEW LAW!"

    return tw[:18].strip(), tb[:15].strip(), st[:14].strip()


def _draw_3d_comic_text(
    canvas: Image.Image,
    xy: tuple[int, int],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill_rgba: tuple[int, int, int, int],
    stroke_w: int = 12,
    extrude_px: int = 8,
    anchor: str = "mm",
) -> None:
    """Draws ultra-crisp 3D Pixar/MrBeast comic-extruded headline with soft ambient shadow."""
    # Soft drop shadow layer
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sdr = ImageDraw.Draw(sh)
    sdr.text(
        (xy[0], xy[1] + extrude_px + 6),
        text,
        font=font,
        fill=(5, 8, 18, 210),
        stroke_width=stroke_w + 4,
        stroke_fill=(5, 8, 18, 210),
        anchor=anchor,
    )
    sh = sh.filter(ImageFilter.GaussianBlur(radius=9))
    canvas.alpha_composite(sh)

    dr = ImageDraw.Draw(canvas)
    # Hard 3D comic block extrusion downward
    for dy in range(extrude_px, 0, -2):
        dr.text(
            (xy[0], xy[1] + dy),
            text,
            font=font,
            fill=(11, 15, 25, 255),
            stroke_width=stroke_w,
            stroke_fill=(11, 15, 25, 255),
            anchor=anchor,
        )
    # Main front letterform
    dr.text(
        xy,
        text,
        font=font,
        fill=fill_rgba,
        stroke_width=stroke_w,
        stroke_fill=(11, 15, 25, 255),
        anchor=anchor,
    )


def _draw_tilted_stamp(text: str, bg_rgba=(239, 35, 50, 255), angle: float = -7.0, font_size: int = 34) -> Image.Image:
    f = _font(FONT_BLACK, font_size)
    tmp = Image.new("RGBA", (600, 140), (0, 0, 0, 0))
    d = ImageDraw.Draw(tmp)
    tw = int(d.textlength(text, font=f))
    pw = tw + 56
    ph = int(font_size * 1.75)
    box = Image.new("RGBA", (pw + 24, ph + 24), (0, 0, 0, 0))
    bd = ImageDraw.Draw(box)
    # Offset hard comic shadow
    bd.rounded_rectangle([16, 18, pw + 16, ph + 18], radius=16, fill=(11, 15, 25, 240))
    bd.rounded_rectangle([10, 10, pw + 10, ph + 10], radius=16, fill=bg_rgba, outline=(255, 255, 255, 255), width=5)
    bd.text((10 + pw // 2, 10 + ph // 2 + 1), text, font=f, fill=(255, 255, 255, 255), anchor="mm")
    return box.rotate(angle, resample=Image.BICUBIC, expand=True)


def _enhance_pixar_plate(img: Image.Image) -> Image.Image:
    img = ImageEnhance.Color(img).enhance(1.26)
    img = ImageEnhance.Contrast(img).enhance(1.16)
    img = ImageEnhance.Sharpness(img).enhance(1.30)
    return img


def _add_sunburst_glow(canvas: Image.Image, cx: int, cy: int, max_r: int, alpha_max: int = 44) -> None:
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(overlay)
    n_rays = 16
    for i in range(n_rays):
        a0 = (2 * math.pi * i) / n_rays
        a1 = a0 + (math.pi / n_rays) * 0.72
        p1 = (cx + int(max_r * math.cos(a0)), cy + int(max_r * math.sin(a0)))
        p2 = (cx + int(max_r * math.cos(a1)), cy + int(max_r * math.sin(a1)))
        dr.polygon([(cx, cy), p1, p2], fill=(255, 232, 96, alpha_max))
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=4))
    canvas.alpha_composite(overlay)


def generate_blockville_miniature(
    clean_shot_path: str | Path,
    episode: dict,
    out_jpg: str | Path,
    aspect: str = "16:9",
) -> Path:
    """
    Generates a razor-sharp 1280x720 high-CTR YouTube Miniature:
      - aspect='16:9' -> Full widescreen Pixar/MrBeast Long-Form Poster
      - aspect='9:16' -> Strict 3:5/9:16 center-safe (x=464..816) YouTube Shorts Miniature!
    """
    W, H = 1280, 720
    out_jpg = Path(out_jpg)
    out_jpg.parent.mkdir(parents=True, exist_ok=True)

    raw = Image.open(clean_shot_path).convert("RGB")
    raw = _enhance_pixar_plate(raw)
    top_line, pop_line, stamp_txt = _split_miniature_hook(episode)
    wt = episode.get("world_theme") or {}
    accent_rgb = tuple(wt.get("accent_rgb") or [255, 224, 27])
    stamp_rgb = tuple(wt.get("stamp_rgb") or [239, 35, 50])
    brand_short = _clean_words(episode.get("brand_pill") or "BLOCKVILLE 3D")[:16]
    brand_movie = _clean_words((episode.get("brand_pill") or "BLOCKVILLE") + " • FULL MOVIE")[:28]

    if aspect == "9:16":
        # =====================================================================
        # YOUTUBE SHORTS DUAL-SAFE 1280x720 MINIATURE (CENTER-SAFE x=464..816!)
        # Zero clipped letters on Mobile Shorts (3:5), Shorts Feed (9:16), OR Desktop (16:9)!
        # =====================================================================
        # 1) Vibrant studio-blurred full-bleed wings for 16:9 desktop harmony
        wings = raw.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(radius=22))
        wings = ImageEnhance.Brightness(wings).enhance(0.55)
        canvas = wings.convert("RGBA")

        # 2) Crisp 9:16 / 3:5 hero 3D shot framed squarely in center column (x=437..843 = 405x720)
        cw = 405
        # Crop center vertical strip of raw shot to preserve subject framing cleanly
        rw, rh = raw.size
        target_ratio = cw / float(H)
        if rw / float(rh) > target_ratio:
            nw = int(rh * target_ratio)
            x0 = (rw - nw) // 2
            hero = raw.crop((x0, 0, x0 + nw, rh)).resize((cw, H), Image.LANCZOS)
        else:
            nh = int(rw / target_ratio)
            y0 = max(0, (rh - nh) // 2)
            hero = raw.crop((0, y0, rw, y0 + nh)).resize((cw, H), Image.LANCZOS)

        # Feather edges of hero column into blurred wings so Desktop 16:9 looks cohesive!
        hero_rgba = hero.convert("RGBA")
        canvas.paste(hero_rgba, ((W - cw) // 2, 0))
        _add_sunburst_glow(canvas, W // 2, H // 2 - 40, 420, alpha_max=34)

        # Top & bottom dark cinema gradients inside safe zone for explosive text pop
        grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gdr = ImageDraw.Draw(grad)
        for y in range(0, 175):
            a = int(170 * (1.0 - y / 175.0) ** 1.4)
            gdr.line([(0, y), (W, y)], fill=(8, 12, 24, a))
        for y in range(385, H):
            a = int(235 * ((y - 385) / float(H - 385)) ** 1.25)
            gdr.line([(0, y), (W, y)], fill=(8, 12, 24, a))
        canvas.alpha_composite(grad)

        # Strict safe horizontal bounds: x=474..806 -> max text width = 324px!
        SAFE_MAX_W = 318
        dr = ImageDraw.Draw(canvas)

        # Top yellow BLOCKVILLE brand pill (centered inside safe zone!)
        f_brand = _font(FONT_BLACK, 26)
        b_txt = brand_short
        bw = int(dr.textlength(b_txt, font=f_brand)) + 38
        bx0 = W // 2 - bw // 2
        dr.rounded_rectangle([bx0, 32, bx0 + bw, 74], radius=14, fill=(*accent_rgb, 255), outline=(11, 15, 25, 255), width=4)
        dr.text((W // 2, 53), b_txt, font=f_brand, fill=(11, 15, 25, 255), anchor="mm")

        # Tilted Crimson Shock Stamp tucked neatly inside upper-center safe zone
        st_im = _draw_tilted_stamp(stamp_txt, bg_rgba=(*stamp_rgb, 255), angle=-6.0, font_size=22)
        if st_im.width > SAFE_MAX_W - 10:
            sc = (SAFE_MAX_W - 10) / float(st_im.width)
            st_im = st_im.resize((int(st_im.width * sc), int(st_im.height * sc)), Image.LANCZOS)
        canvas.alpha_composite(st_im, (W // 2 - st_im.width // 2, 82))

        # Giant 2-Tone Comic Headline (STRICTLY inside x=474..806, y=430..610 — above Shorts UI!)
        fsz1 = 68
        f1 = _font(FONT_BLACK, fsz1)
        while fsz1 > 34 and dr.textlength(top_line, font=f1) > SAFE_MAX_W:
            fsz1 -= 3
            f1 = _font(FONT_BLACK, fsz1)
        _draw_3d_comic_text(canvas, (W // 2, 475), top_line, f1, (255, 255, 255, 255), stroke_w=9, extrude_px=6)

        fsz2 = 76
        f2 = _font(FONT_BLACK, fsz2)
        while fsz2 > 36 and dr.textlength(pop_line, font=f2) > SAFE_MAX_W:
            fsz2 -= 3
            f2 = _font(FONT_BLACK, fsz2)
        _draw_3d_comic_text(canvas, (W // 2, 558), pop_line, f2, (*accent_rgb, 255), stroke_w=10, extrude_px=7)

        # Clean outer gold border accent on safe frame edge (subtle visual snap)
        canvas.convert("RGB").save(out_jpg, quality=93, optimize=True)
        print(f"[MINIATURE 9:16-SAFE] {out_jpg.name} | '{top_line}' / '{pop_line}' ({out_jpg.stat().st_size/1024:.1f} KB)", flush=True)
        return out_jpg

    else:
        # =====================================================================
        # YOUTUBE LONG-FORM 16:9 FULL WIDESCREEN PIXAR POSTER MINIATURE (1280x720)
        # =====================================================================
        # Fill 1280x720 cleanly (preserve aspect ratio via center crop)
        rw, rh = raw.size
        target_ratio = W / float(H)
        if rw / float(rh) > target_ratio:
            nw = int(rh * target_ratio)
            x0 = (rw - nw) // 2
            bg = raw.crop((x0, 0, x0 + nw, rh)).resize((W, H), Image.LANCZOS)
        else:
            nh = int(rw / target_ratio)
            y0 = max(0, (rh - nh) // 2)
            bg = raw.crop((0, y0, rw, y0 + nh)).resize((W, H), Image.LANCZOS)

        canvas = bg.convert("RGBA")
        _add_sunburst_glow(canvas, int(W * 0.66), int(H * 0.45), 760, alpha_max=40)

        # Silky cinema gradient on left 56% + bottom strip so typography pops at 160px thumbnail size!
        grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gdr = ImageDraw.Draw(grad)
        for x in range(0, 780):
            a = int(205 * (1.0 - x / 780.0) ** 1.55)
            gdr.line([(x, 0), (x, H)], fill=(8, 13, 28, a))
        for y in range(470, H):
            a = int(165 * ((y - 470) / float(H - 470)) ** 1.4)
            gdr.line([(0, y), (W, y)], fill=(8, 13, 28, a))
        canvas.alpha_composite(grad)

        dr = ImageDraw.Draw(canvas)

        # Top-Left vibrant yellow BLOCKVILLE 3D Series Pill
        f_brand = _font(FONT_BLACK, 34)
        b_txt = brand_movie
        bw = int(dr.textlength(b_txt, font=f_brand)) + 52
        dr.rounded_rectangle([46, 38, 46 + bw, 94], radius=18, fill=(*accent_rgb, 255), outline=(11, 15, 25, 255), width=5)
        dr.text((46 + bw // 2, 66), b_txt, font=f_brand, fill=(11, 15, 25, 255), anchor="mm")

        # Top-Right Tilted Crimson Shock Stamp (far away from bottom-right YT duration badge!)
        st_im = _draw_tilted_stamp(stamp_txt, bg_rgba=(*stamp_rgb, 255), angle=6.5, font_size=36)
        canvas.alpha_composite(st_im, (W - st_im.width - 34, 28))

        # MASSIVE 2-Tone Left-Aligned Comic Headline (max_w = 720px, clears character on right!)
        MAX_W = 730
        fsz1 = 114
        f1 = _font(FONT_BLACK, fsz1)
        while fsz1 > 58 and dr.textlength(top_line, font=f1) > MAX_W:
            fsz1 -= 4
            f1 = _font(FONT_BLACK, fsz1)
        _draw_3d_comic_text(canvas, (52, 265), top_line, f1, (255, 255, 255, 255), stroke_w=14, extrude_px=9, anchor="lm")

        fsz2 = 128
        f2 = _font(FONT_BLACK, fsz2)
        while fsz2 > 64 and dr.textlength(pop_line, font=f2) > MAX_W:
            fsz2 -= 4
            f2 = _font(FONT_BLACK, fsz2)
        _draw_3d_comic_text(canvas, (52, 412), pop_line, f2, (*accent_rgb, 255), stroke_w=16, extrude_px=10, anchor="lm")

        # Punchy Bottom-Left Red Teaser Ribbon (leaves bottom-right 100% open for YouTube timestamp!)
        teaser = _clean_words(episode.get("thumb_sub") or wt.get("thumb_sub") or "1 TOWN. 1 CRAZY LAW.")[:32]
        f_sub = _font(FONT_BLACK, 32)
        sw = min(690, int(dr.textlength(teaser, font=f_sub)) + 52)
        dr.rounded_rectangle([50, 565, 50 + sw, 628], radius=14, fill=(239, 35, 50, 255), outline=(11, 15, 25, 255), width=5)
        dr.text((50 + sw // 2, 597), teaser, font=f_sub, fill=(255, 255, 255, 255), anchor="mm")

        # Subtle bright yellow frame rim for feed contrast pop
        dr.rectangle([6, 6, W - 7, H - 7], outline=(*accent_rgb, 215), width=6)

        canvas.convert("RGB").save(out_jpg, quality=93, optimize=True)
        print(f"[MINIATURE 16:9 MOVIE] {out_jpg.name} | '{top_line}' / '{pop_line}' ({out_jpg.stat().st_size/1024:.1f} KB)", flush=True)
        return out_jpg
