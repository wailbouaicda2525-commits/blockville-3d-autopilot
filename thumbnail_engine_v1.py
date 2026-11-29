#!/usr/bin/env python3
"""
BLOCKVILLE 3D ANTHOLOGY AUTOPILOT — thumbnail_engine_v1.py (V2 RECALCULATED DUAL-SAFE + 6 SEASON TEMPLATES)
Recalculated to exact pixel geometry verified on real YouTube Android Shorts (3:5 = 432x720),
Shorts Feed (9:16 = 405x720), Home Shelf (2:3 = 480x720), and Desktop/Playlists (16:9 = 1280x720):
  - FULL-BLEED 1280x720 SEAMLESS ARTWORK (ZERO hard vertical cut lines, ZERO skinny 405px box!)
  - SHORTS GOLDEN SAFE BOX: x=472..808 (width <= 336px), y=26..614
      * Top Season Pill: y=26..66 (max_w=254px, clears YouTube top-right ⋮ menu at x=810..856!)
      * Uncovered Hero Portrait Window: y=74..420 (ZERO stickers covering character face/hat!)
      * Giant 2-Line Headline + Episode Tag: y=440..612 (clears YouTube bottom 'XX vues' at y=635..720!)
  - LONG-FORM 16:9 MOVIE POSTER: Full 1280x720 rule-of-thirds layout (bottom-right 100% clear for timestamp!)
  - 6 COMPLETELY DISTINCT PER-SEASON MINIATURE TEMPLATES:
      1) pixar_comic     (Season 1: Blockville)
      2) cyber_neon      (Season 2: Neon City 2099)
      3) gold_challenge  (Season 3: Island of Secrets)
      4) mystic_dossier  (Season 4: Shadow Academy)
      5) emerald_heist   (Season 5+ Infinite)
      6) arctic_cinema   (Season 6+ Infinite)
"""
import math
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

BASE_DIR = Path(__file__).resolve().parent
FONT_BLACK = str(BASE_DIR / "fonts" / "Montserrat-Black.ttf")
FONT_BOLD = str(BASE_DIR / "fonts" / "Montserrat-Bold.ttf")

# Per-Season Template Style Presets (distinct visual language per Season!)
STYLE_PRESETS = {
    "pixar_comic": {
        "tint": (12, 22, 46),
        "primary": (255, 224, 27),     # Electric Yellow
        "secondary": (239, 35, 50),    # Crimson Red
        "top_text": (255, 255, 255),
        "pill_text": (11, 15, 25),
        "plate_mode": "comic_extrude",
    },
    "cyber_neon": {
        "tint": (14, 8, 42),
        "primary": (34, 211, 238),     # Neon Cyan
        "secondary": (236, 72, 153),   # Hot Magenta
        "top_text": (240, 253, 255),
        "pill_text": (8, 12, 28),
        "plate_mode": "neon_hud",
    },
    "gold_challenge": {
        "tint": (38, 18, 6),
        "primary": (250, 204, 21),     # Treasure Gold
        "secondary": (220, 38, 38),    # MrBeast Red
        "top_text": (255, 255, 255),
        "pill_text": (15, 10, 5),
        "plate_mode": "impact_ribbon",
    },
    "mystic_dossier": {
        "tint": (28, 6, 44),
        "primary": (251, 113, 133),    # Glowing Rose-Crimson
        "secondary": (168, 85, 247),   # Royal Purple
        "top_text": (255, 245, 248),
        "pill_text": (255, 255, 255),
        "plate_mode": "dossier_crest",
    },
    "emerald_heist": {
        "tint": (6, 28, 22),
        "primary": (74, 222, 128),     # Acid Emerald
        "secondary": (16, 185, 129),   # Vault Teal
        "top_text": (245, 255, 248),
        "pill_text": (6, 20, 14),
        "plate_mode": "vault_grid",
    },
    "arctic_cinema": {
        "tint": (8, 22, 38),
        "primary": (251, 146, 60),     # Vibrant Coral Orange
        "secondary": (56, 189, 248),   # Glacier Ice Blue
        "top_text": (255, 255, 255),
        "pill_text": (10, 18, 30),
        "plate_mode": "cinema_bar",
    },
}


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def _clean_words(txt: str) -> str:
    txt = re.sub(r"[^A-Za-z0-9$%!?&'.,/• -]+", " ", str(txt or "")).strip()
    return re.sub(r"\s+", " ", txt).upper()


def _split_miniature_hook(episode: dict) -> tuple[str, str, str]:
    tw = _clean_words(episode.get("thumb_top") or "")
    tb = _clean_words(episode.get("thumb_bottom") or "")
    st = _clean_words(episode.get("thumb_stamp") or "")
    if not tw or not tb:
        title = _clean_words(episode.get("title", "CRAZY LAW"))
        title = re.sub(r"\b(S[0-9]+|EP[0-9]+|IN BLOCKVILLE|BLOCKVILLE|HOW|WHY|WHEN|THE|A|AN|TO|OF|FOR|AND|WITH)\b", " ", title)
        words = [w for w in title.split() if len(w) >= 2]
        if not tw:
            tw = " ".join(words[:2]) if len(words) >= 2 else "NEW RULE"
        if not tb:
            tb = " ".join(words[2:4]) if len(words) >= 3 else "BANNED?!"
    if not st:
        s_num = episode.get("season_num", 1)
        ep_num = episode.get("ep_num", 1)
        st = f"S{s_num} EP {ep_num:02d}"
    return tw[:15].strip(), tb[:14].strip(), st[:14].strip()


def _enhance_pixar_plate(img: Image.Image) -> Image.Image:
    img = ImageEnhance.Color(img).enhance(1.24)
    img = ImageEnhance.Contrast(img).enhance(1.14)
    img = ImageEnhance.Sharpness(img).enhance(1.26)
    return img


def _build_seamless_fullbleed_1280x720(raw: Image.Image, tint_rgb: tuple[int, int, int], shift_right: bool = False) -> Image.Image:
    """
    Guarantees a 100% SEAMLESS FULL-BLEED 1280x720 base canvas with ZERO hard vertical seams!
      - If `raw` is already widescreen (>= 1.45 ratio, our native 3D clean shot!), crisp cover-fill 1280x720!
      - If `raw` is square or vertical (fallback avatar/9:16), scales hero seamlessly into a wide
        feathered blend (>580px visible core + 190px smooth radial feather) so ZERO seam ever appears
        inside 9:16 (405px), 3:5 (432px), 2:3 (480px), OR 16:9 (1280px)!
    """
    W, H = 1280, 720
    rw, rh = raw.size
    ratio = rw / float(max(1, rh))

    if ratio >= 1.45:
        target_ratio = W / float(H)
        if ratio > target_ratio:
            nw = int(rh * target_ratio)
            x0 = (rw - nw) // 2
            bg = raw.crop((x0, 0, x0 + nw, rh)).resize((W, H), Image.LANCZOS)
        else:
            nh = int(rw / target_ratio)
            y0 = max(0, int((rh - nh) * 0.35))
            bg = raw.crop((0, y0, rw, y0 + nh)).resize((W, H), Image.LANCZOS)
        return bg.convert("RGBA")

    # Square or vertical fallback input: build color-harmonized atmospheric studio backdrop (NO stretched text/ears!)
    # Sample top-half atmospheric color cleanly so wings NEVER show stretched text/faces!
    ambient = raw.crop((0, 0, rw, max(1, int(rh * 0.45)))).resize((32, 18), Image.BILINEAR)
    ambient = ambient.resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(radius=42))
    ambient = ImageEnhance.Brightness(ambient).enhance(0.52)
    tint_layer = Image.new("RGBA", (W, H), (*tint_rgb, 115))
    canvas = Image.alpha_composite(ambient.convert("RGBA"), tint_layer)

    # Fit hero cleanly at full height H (width = min(720, rw*H/rh) — ALWAYS wider than 2:3 480px!)
    hero_h = H
    hero_w = max(560, min(820, int(rw * (hero_h / float(rh)))))
    if rw / float(rh) < 0.78:
        # Gently crop top 85% of portrait so hero face fills upper-middle cleanly without stretching
        crop_h = int(rw / 0.78)
        raw_c = raw.crop((0, 0, rw, min(rh, crop_h)))
        hero_w = 562
        hero = raw_c.resize((hero_w, hero_h), Image.LANCZOS)
    else:
        hero = raw.resize((hero_w, hero_h), Image.LANCZOS)

    # Smooth 150px horizontal Gaussian feather mask so hero melts seamlessly into studio backdrop (ZERO seams!)
    mask = Image.new("L", (hero_w, hero_h), 255)
    mdr = ImageDraw.Draw(mask)
    feather = min(135, hero_w // 4)
    for x in range(feather):
        a = int(255 * ((x / float(feather)) ** 1.6))
        mdr.line([(x, 0), (x, hero_h)], fill=a)
        mdr.line([(hero_w - 1 - x, 0), (hero_w - 1 - x, hero_h)], fill=a)

    hx = int(W * 0.66 - hero_w // 2) if shift_right else (W - hero_w) // 2
    hx = max(0, min(W - hero_w, hx))
    hero_rgba = hero.convert("RGBA")
    hero_rgba.putalpha(mask)
    canvas.alpha_composite(hero_rgba, (hx, 0))
    return canvas


def _apply_season_fx(canvas: Image.Image, style: str, primary: tuple, secondary: tuple, cx: int, cy: int, is_short: bool) -> None:
    """Adds unmistakable per-Season signature visual graphics (sunburst / cyber HUD / hazard / mystic aura / vault grid / cinema)."""
    W, H = canvas.size
    fx = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(fx)

    if style == "pixar_comic":
        # Golden Pixar radial sunburst rays behind hero
        n_rays = 16
        max_r = 460 if is_short else 740
        for i in range(n_rays):
            a0 = (2 * math.pi * i) / n_rays
            a1 = a0 + (math.pi / n_rays) * 0.65
            p1 = (cx + int(max_r * math.cos(a0)), cy + int(max_r * math.sin(a0)))
            p2 = (cx + int(max_r * math.cos(a1)), cy + int(max_r * math.sin(a1)))
            dr.polygon([(cx, cy), p1, p2], fill=(*primary, 32))
        fx = fx.filter(ImageFilter.GaussianBlur(radius=3))

    elif style == "cyber_neon":
        # Cyberpunk horizontal neon scanlines + glowing HUD corner brackets inside UNIVERSAL safe frame (y=74..622)!
        for y in range(0, H, 8):
            dr.line([(0, y), (W, y)], fill=(*primary, 14))
        x0, x1 = (448, 832) if is_short else (22, W - 22)
        y0, y1 = (74, 624) if is_short else (16, H - 16)
        L = 32 if is_short else 54
        # Corner HUD brackets
        for (px, py, dx, dy, col) in [
            (x0, y0, L, L, primary), (x1, y0, -L, L, secondary),
            (x0, y1, L, -L, secondary), (x1, y1, -L, -L, primary),
        ]:
            dr.line([(px, py), (px + dx, py)], fill=(*col, 235), width=5)
            dr.line([(px, py), (px, py + dy)], fill=(*col, 235), width=5)

    elif style == "gold_challenge":
        # High-stakes MrBeast glowing amber radial aura + sleek top-edge gold accent strip (at y=68 for Shorts!)
        for r in range(340, 40, -35):
            a = int(16 * (1.0 - r / 360.0))
            dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*primary, a))
        bx0, bx1 = (424, 856) if is_short else (0, W)
        ty = 68 if is_short else 0
        dr.rectangle([bx0, ty, bx1, ty + 10], fill=(*primary, 240))
        for sx in range(bx0, bx1, 36):
            dr.polygon([(sx, ty), (sx + 16, ty), (sx + 8, ty + 10), (sx - 8, ty + 10)], fill=(18, 12, 6, 230))

    elif style == "mystic_dossier":
        # Dark royal crimson/purple aura + thin glowing top/bottom hairline accent frame (inside y=74..624!)
        for r in range(360, 50, -40):
            a = int(18 * (1.0 - r / 380.0))
            dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*secondary, a))
        bx0, bx1 = (448, 832) if is_short else (18, W - 18)
        dr.line([(bx0, 74 if is_short else 12), (bx1, 74 if is_short else 12)], fill=(*primary, 230), width=4)
        dr.line([(bx0, 624 if is_short else H - 14), (bx1, 624 if is_short else H - 14)], fill=(*primary, 180), width=3)

    elif style == "emerald_heist":
        # Tactical blueprint micro-grid + top emerald bar inside safe y=72!
        step = 36
        for x in range(0, W, step):
            dr.line([(x, 0), (x, H)], fill=(*primary, 14))
        for y in range(0, H, step):
            dr.line([(0, y), (W, y)], fill=(*primary, 14))
        bx0, bx1 = (448, 832) if is_short else (20, W - 20)
        ty = 72 if is_short else 12
        dr.rectangle([bx0, ty, bx1, ty + 6], fill=(*primary, 220))

    else:  # arctic_cinema
        bx0, bx1 = (424, 856) if is_short else (0, W)
        ty = 68 if is_short else 0
        dr.rectangle([bx0, ty, bx1, ty + 8], fill=(*secondary, 235))
        for r in range(340, 50, -40):
            a = int(15 * (1.0 - r / 360.0))
            dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*secondary, a))

    canvas.alpha_composite(fx)


def _draw_3d_text(
    canvas: Image.Image,
    xy: tuple[int, int],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill_rgba: tuple[int, int, int, int],
    stroke_w: int = 9,
    extrude_px: int = 6,
    anchor: str = "mm",
    glow_rgba: tuple[int, int, int, int] | None = None,
) -> None:
    if glow_rgba is not None:
        gl = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        gdr = ImageDraw.Draw(gl)
        gdr.text(xy, text, font=font, fill=glow_rgba, stroke_width=stroke_w + 6, stroke_fill=glow_rgba, anchor=anchor)
        gl = gl.filter(ImageFilter.GaussianBlur(radius=10))
        canvas.alpha_composite(gl)

    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sdr = ImageDraw.Draw(sh)
    sdr.text((xy[0], xy[1] + extrude_px + 5), text, font=font, fill=(4, 7, 16, 220), stroke_width=stroke_w + 3, stroke_fill=(4, 7, 16, 220), anchor=anchor)
    sh = sh.filter(ImageFilter.GaussianBlur(radius=7))
    canvas.alpha_composite(sh)

    dr = ImageDraw.Draw(canvas)
    for dy in range(extrude_px, 0, -2):
        dr.text((xy[0], xy[1] + dy), text, font=font, fill=(10, 14, 24, 255), stroke_width=stroke_w, stroke_fill=(10, 14, 24, 255), anchor=anchor)
    dr.text(xy, text, font=font, fill=fill_rgba, stroke_width=stroke_w, stroke_fill=(10, 14, 24, 255), anchor=anchor)


def _fit_font(dr: ImageDraw.ImageDraw, text: str, start_sz: int, min_sz: int, max_w: int) -> ImageFont.FreeTypeFont:
    sz = start_sz
    f = _font(FONT_BLACK, sz)
    while sz > min_sz and dr.textlength(text, font=f) > max_w:
        sz -= 2
        f = _font(FONT_BLACK, sz)
    return f


def _draw_tilted_stamp(text: str, bg_rgba: tuple, angle: float = 5.5, font_size: int = 32) -> Image.Image:
    f = _font(FONT_BLACK, font_size)
    tmp = Image.new("RGBA", (600, 140), (0, 0, 0, 0))
    d = ImageDraw.Draw(tmp)
    tw = int(d.textlength(text, font=f))
    pw = tw + 48
    ph = int(font_size * 1.72)
    box = Image.new("RGBA", (pw + 22, ph + 22), (0, 0, 0, 0))
    bd = ImageDraw.Draw(box)
    bd.rounded_rectangle([14, 16, pw + 14, ph + 16], radius=14, fill=(10, 14, 24, 235))
    bd.rounded_rectangle([9, 9, pw + 9, ph + 9], radius=14, fill=bg_rgba, outline=(255, 255, 255, 255), width=4)
    bd.text((9 + pw // 2, 9 + ph // 2 + 1), text, font=f, fill=(255, 255, 255, 255), anchor="mm")
    return box.rotate(angle, resample=Image.BICUBIC, expand=True)


def generate_blockville_miniature(
    clean_shot_path: str | Path,
    episode: dict,
    out_jpg: str | Path,
    aspect: str = "16:9",
) -> Path:
    """
    Generates a pixel-perfect 1280x720 YouTube Miniature using the active Season's OWN visual template:
      - aspect='9:16': Full-bleed seamless 1280x720 canvas with ALL text/badges locked inside
        YouTube's verified 3:5 / 9:16 mobile safe zone (x=472..808, y=26..614) — ZERO cut seams,
        ZERO clipped letters, ZERO UI collisions!
      - aspect='16:9': Full widescreen 1280x720 Cinema Poster with bottom-right kept 100% clear!
    """
    W, H = 1280, 720
    out_jpg = Path(out_jpg)
    out_jpg.parent.mkdir(parents=True, exist_ok=True)

    raw = _enhance_pixar_plate(Image.open(clean_shot_path).convert("RGB"))
    top_line, pop_line, stamp_txt = _split_miniature_hook(episode)

    style = str(episode.get("miniature_style") or "pixar_comic")
    if style not in STYLE_PRESETS:
        style = "pixar_comic"
    preset = STYLE_PRESETS[style]
    wt = episode.get("world_theme") or {}

    primary = tuple(wt.get("accent_rgb") or preset["primary"])
    secondary = tuple(wt.get("stamp_rgb") or preset["secondary"])
    tint = preset["tint"]
    top_text_rgb = preset["top_text"]
    pill_text_rgb = preset["pill_text"]

    s_num = episode.get("season_num", 1)
    ep_num = episode.get("ep_num", 1)
    brand_short = _clean_words(episode.get("brand_pill") or f"SEASON {s_num}")[:16]
    brand_movie = _clean_words(f"{brand_short} • FULL MOVIE")[:28]

    if aspect == "9:16":
        # V40 IDEA-1 DUAL-SAFE SHORTS TOP-BAR SHOCK REVEAL (500 DPI, 0% Character Covered!)
        try:
            from thumbnail_v40_idea1 import render_idea1_shorts_thumbnail
            render_idea1_shorts_thumbnail(
                clean_shot_path, top_line, pop_line, out_jpg,
                left_color=(255, 232, 42), box_bg=(224, 24, 24), scrim_alpha=0.58, color_boost=1.22,
            )
            print(f"[MINIATURE 9:16 V40-IDEA1] {out_jpg.name} | {top_line} [{pop_line}] (500 DPI)", flush=True)
            return out_jpg
        except Exception as _wbv_se:
            print(f"[MINIATURE 9:16 V40 WARN] {_wbv_se}", flush=True)
        # =====================================================================
        # RECALCULATED YOUTUBE SHORTS UNIVERSAL DUAL-SAFE 1280x720 MINIATURE
        # Verified directly against BOTH Android Mobile (3:5 = 432x720) AND
        # YouTube Desktop /shorts tab (x=436..844, y=65..720 — trims top 65px!):
        #   - 100% Full-bleed seamless artwork (ZERO dark cut bars!)
        #   - UNIVERSAL SAFE BOX: x=478..802 (width <= 324px), y=86..610
        #       * Top Season Pill: y=86..120 (21px BELOW Desktop y=65 top crop!)
        #       * Uncovered Hero Portrait: y=126..428
        #       * Giant 2-Line Headline + Episode Tag: y=444..608 (ABOVE 'vues'!)
        # =====================================================================
        canvas = _build_seamless_fullbleed_1280x720(raw, tint_rgb=tint, shift_right=False)
        # Shift vertical portrait slightly downward by 34px when square/vertical so hat clears y=86..120 pill!
        if raw.size[0] / float(max(1, raw.size[1])) < 1.45:
            shifted = Image.new("RGBA", (W, H), (*tint, 255))
            top_strip = canvas.crop((0, 0, W, 60)).resize((W, 94), Image.LANCZOS)
            shifted.paste(top_strip, (0, 0))
            shifted.paste(canvas.crop((0, 0, W, H - 34)), (0, 34))
            canvas = shifted

        _apply_season_fx(canvas, style, primary, secondary, cx=W // 2, cy=305, is_short=True)

        # Smooth top, bottom, and gentle far-outer-wing cinema vignette (ZERO hard edges!)
        grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gdr = ImageDraw.Draw(grad)
        for y in range(0, 165):
            a = int(170 * (1.0 - y / 165.0) ** 1.35)
            gdr.line([(0, y), (W, y)], fill=(*tint, a))
        for y in range(375, H):
            a = int(245 * ((y - 375) / float(H - 375)) ** 1.25)
            gdr.line([(0, y), (W, y)], fill=(6, 9, 18, a))
        # Subtle smooth cinematic vignette on outer desktop wings ONLY (x < 390 and x > 890)
        for x in range(0, 380):
            a = int(125 * (1.0 - x / 380.0) ** 1.8)
            gdr.line([(x, 0), (x, H)], fill=(6, 9, 18, a))
            gdr.line([(W - 1 - x, 0), (W - 1 - x, H)], fill=(6, 9, 18, a))
        canvas.alpha_composite(grad)

        dr = ImageDraw.Draw(canvas)
        SAFE_MAX_W = 324  # x=478..802 -> 42px padding inside 9:16/Desktop (408px), 54px inside 3:5 (432px)!

        # 1) CLEAN TOP SEASON PILL (y=86..120 — 21px BELOW YouTube Desktop y=65 crop AND clear of ⋮ icon!)
        top_pill_txt = brand_short
        f_pill = _fit_font(dr, top_pill_txt, 21, 15, 224)
        pw = min(256, int(dr.textlength(top_pill_txt, font=f_pill)) + 34)
        px0, px1 = W // 2 - pw // 2, W // 2 + pw // 2
        if style in ("cyber_neon", "mystic_dossier", "emerald_heist"):
            dr.rounded_rectangle([px0, 86, px1, 120], radius=8, fill=(10, 14, 24, 235), outline=(*primary, 255), width=3)
            dr.text((W // 2, 103), top_pill_txt, font=f_pill, fill=(*primary, 255), anchor="mm")
        else:
            dr.rounded_rectangle([px0, 86, px1, 120], radius=12, fill=(*primary, 255), outline=(10, 14, 24, 255), width=4)
            dr.text((W // 2, 103), top_pill_txt, font=f_pill, fill=(*pill_text_rgb, 255), anchor="mm")

        # 2) GIANT 2-LINE SEASON-STYLED SHOCK HEADLINE (y=438..564, strictly inside x=478..802!)
        f1 = _fit_font(dr, top_line, 60, 34, SAFE_MAX_W)
        f2 = _fit_font(dr, pop_line, 64, 36, SAFE_MAX_W)
        glow = (*primary, 130) if style in ("cyber_neon", "mystic_dossier", "emerald_heist") else None

        if style == "gold_challenge":
            _draw_3d_text(canvas, (W // 2, 460), top_line, f1, (*top_text_rgb, 255), stroke_w=8, extrude_px=5)
            tw2 = int(dr.textlength(pop_line, font=f2))
            bw2 = min(SAFE_MAX_W + 14, tw2 + 34)
            dr = ImageDraw.Draw(canvas)
            dr.rounded_rectangle([W // 2 - bw2 // 2, 498, W // 2 + bw2 // 2, 564], radius=10, fill=(*secondary, 255), outline=(*primary, 255), width=4)
            dr.text((W // 2, 531), pop_line, font=f2, fill=(255, 255, 255, 255), anchor="mm")
        elif style == "mystic_dossier":
            _draw_3d_text(canvas, (W // 2, 460), top_line, f1, (*top_text_rgb, 255), stroke_w=8, extrude_px=5)
            _draw_3d_text(canvas, (W // 2, 530), pop_line, f2, (*primary, 255), stroke_w=8, extrude_px=5, glow_rgba=(*primary, 120))
            dr = ImageDraw.Draw(canvas)
            dr.line([(W // 2 - 120, 566), (W // 2 + 120, 566)], fill=(*primary, 235), width=4)
        elif style == "cyber_neon":
            _draw_3d_text(canvas, (W // 2, 460), top_line, f1, (*top_text_rgb, 255), stroke_w=8, extrude_px=4, glow_rgba=(*secondary, 100))
            _draw_3d_text(canvas, (W // 2, 530), pop_line, f2, (*primary, 255), stroke_w=8, extrude_px=5, glow_rgba=(*primary, 140))
        else:
            _draw_3d_text(canvas, (W // 2, 460), top_line, f1, (*top_text_rgb, 255), stroke_w=8, extrude_px=5)
            _draw_3d_text(canvas, (W // 2, 532), pop_line, f2, (*primary, 255), stroke_w=9, extrude_px=6, glow_rgba=glow)

        # 3) SLEEK BOTTOM EPISODE / FINALE SUB-TAG (y=576..608 — strictly ABOVE YouTube 'XX vues'!)
        dr = ImageDraw.Draw(canvas)
        sub_txt = stamp_txt
        f_sub = _fit_font(dr, sub_txt, 20, 15, 240)
        sw = min(270, int(dr.textlength(sub_txt, font=f_sub)) + 34)
        sx0, sx1 = W // 2 - sw // 2, W // 2 + sw // 2
        if style == "gold_challenge":
            dr.rounded_rectangle([sx0, 576, sx1, 608], radius=8, fill=(*primary, 255), outline=(10, 14, 24, 255), width=3)
            dr.text((W // 2, 592), sub_txt, font=f_sub, fill=(10, 14, 24, 255), anchor="mm")
        else:
            dr.rounded_rectangle([sx0, 576, sx1, 608], radius=8, fill=(*secondary, 245), outline=(255, 255, 255, 220), width=2)
            dr.text((W // 2, 592), sub_txt, font=f_sub, fill=(255, 255, 255, 255), anchor="mm")

        canvas.convert("RGB").save(out_jpg, quality=94, optimize=True)
        print(f"[MINIATURE 9:16-V2.1 | {style}] {out_jpg.name} | '{top_line}' / '{pop_line}' ({out_jpg.stat().st_size/1024:.1f} KB)", flush=True)
        return out_jpg

    else:
        # =====================================================================
        # V40 IDEA-1 TOP-BAR SHOCK REVEAL 16:9 (0% Action Covered, 500 DPI!)
        # =====================================================================
        try:
            from thumbnail_v40_idea1 import render_idea1_thumbnail
            render_idea1_thumbnail(
                clean_shot_path, top_line, pop_line, out_jpg,
                left_color=(255, 232, 42), box_bg=(224, 24, 24), scrim_alpha=0.54, color_boost=1.22,
            )
            print(f'[MINIATURE 16:9 V40-IDEA1] {out_jpg.name} | {top_line} [{pop_line}] (500 DPI)', flush=True)
            return out_jpg
        except Exception as _wbv_exc:
            print(f'[MINIATURE 16:9 V40 WARN] {_wbv_exc}', flush=True)
        # =====================================================================
        # RECALCULATED YOUTUBE LONG-FORM 16:9 FULL MOVIE POSTER (1280x720)
        #   - Hero framed on Right, Massive Season-Styled Typography on Left (x=48..690)
        #   - Bottom-Right (x=1040..1280, y=625..720) 100% CLEAR for YT Duration Badge!
        # =====================================================================
        canvas = _build_seamless_fullbleed_1280x720(raw, tint_rgb=tint, shift_right=True)
        _apply_season_fx(canvas, style, primary, secondary, cx=int(W * 0.72), cy=int(H * 0.46), is_short=False)

        # Cinema readability gradient on left 60% + bottom edge
        grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gdr = ImageDraw.Draw(grad)
        for x in range(0, 770):
            a = int(218 * (1.0 - x / 770.0) ** 1.45)
            gdr.line([(x, 0), (x, H)], fill=(*tint, a))
        for y in range(495, H):
            a = int(155 * ((y - 495) / float(H - 495)) ** 1.4)
            gdr.line([(0, y), (W, y)], fill=(6, 9, 18, a))
        canvas.alpha_composite(grad)

        dr = ImageDraw.Draw(canvas)

        # Top-Left Season Series Pill
        f_brand = _fit_font(dr, brand_movie, 31, 22, 580)
        bw = int(dr.textlength(brand_movie, font=f_brand)) + 48
        if style in ("cyber_neon", "mystic_dossier", "emerald_heist"):
            dr.rounded_rectangle([46, 36, 46 + bw, 90], radius=12, fill=(10, 14, 24, 240), outline=(*primary, 255), width=4)
            dr.text((46 + bw // 2, 63), brand_movie, font=f_brand, fill=(*primary, 255), anchor="mm")
        else:
            dr.rounded_rectangle([46, 36, 46 + bw, 90], radius=16, fill=(*primary, 255), outline=(10, 14, 24, 255), width=5)
            dr.text((46 + bw // 2, 63), brand_movie, font=f_brand, fill=(*pill_text_rgb, 255), anchor="mm")

        # Top-Right Tilted Episode / Finale Stamp (far from bottom-right duration badge!)
        st_im = _draw_tilted_stamp(stamp_txt, bg_rgba=(*secondary, 255), angle=5.5, font_size=33)
        canvas.alpha_composite(st_im, (W - st_im.width - 30, 26))

        # Massive Left-Aligned Headline (strictly max_w=660px so it NEVER covers hero face on right!)
        MAX_W = 660
        f1 = _fit_font(dr, top_line, 108, 56, MAX_W)
        f2 = _fit_font(dr, pop_line, 118, 60, MAX_W)
        glow = (*primary, 130) if style in ("cyber_neon", "mystic_dossier", "emerald_heist") else None

        if style == "gold_challenge":
            _draw_3d_text(canvas, (52, 260), top_line, f1, (*top_text_rgb, 255), stroke_w=13, extrude_px=8, anchor="lm")
            tw2 = int(dr.textlength(pop_line, font=f2))
            dr = ImageDraw.Draw(canvas)
            dr.rounded_rectangle([44, 342, min(725, 44 + tw2 + 56), 472], radius=16, fill=(*secondary, 255), outline=(*primary, 255), width=5)
            dr.text((70, 407), pop_line, font=f2, fill=(255, 255, 255, 255), anchor="lm")
        else:
            _draw_3d_text(canvas, (52, 264), top_line, f1, (*top_text_rgb, 255), stroke_w=13, extrude_px=8, anchor="lm")
            _draw_3d_text(canvas, (52, 408), pop_line, f2, (*primary, 255), stroke_w=14, extrude_px=9, anchor="lm", glow_rgba=glow)

        # Bottom-Left Season Teaser Ribbon (leaves bottom-right 100% open!)
        dr = ImageDraw.Draw(canvas)
        teaser = _clean_words(episode.get("thumb_sub") or wt.get("thumb_sub") or f"SEASON {s_num} • FULL 3D MOVIE")[:30]
        f_sub = _fit_font(dr, teaser, 29, 20, 610)
        sw = min(660, int(dr.textlength(teaser, font=f_sub)) + 48)
        dr.rounded_rectangle([50, 568, 50 + sw, 626], radius=12, fill=(*secondary, 250), outline=(10, 14, 24, 255), width=4)
        dr.text((50 + sw // 2, 597), teaser, font=f_sub, fill=(255, 255, 255, 255), anchor="mm")

        # Season-colored crisp outer poster rim
        dr.rectangle([6, 6, W - 7, H - 7], outline=(*primary, 215), width=6)

        canvas.convert("RGB").save(out_jpg, quality=94, optimize=True)
        print(f"[MINIATURE 16:9-V2 | {style}] {out_jpg.name} | '{top_line}' / '{pop_line}' ({out_jpg.stat().st_size/1024:.1f} KB)", flush=True)
        return out_jpg


def extract_vertical_reel_cover_9x16(mini_1280x720: str | Path, out_9x16_jpg: str | Path) -> Path:
    """
    Extracts the exact 9:16 vertical core (405x720 centered at x=437..842) from our
    V2.1 Dual-Safe 1280x720 Shorts Miniature and renders a crisp native 1080x1920
    (9:16) poster for:
      1) Frame-0 baking into the Short .mp4 (forces YouTube /shorts tab to display the miniature!)
      2) Native vertical 9:16 Facebook Reels custom cover upload!
    """
    im = Image.open(mini_1280x720).convert("RGB")
    w, h = im.size
    crop_w = int(round(h * 9.0 / 16.0))  # 405 px for h=720
    x0 = max(0, (w - crop_w) // 2)
    vert = im.crop((x0, 0, x0 + crop_w, h)).resize((1080, 1920), Image.LANCZOS)
    out_p = Path(out_9x16_jpg)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    vert.save(out_p, quality=94, optimize=True)
    print(f"[MINIATURE 9:16 VERTICAL] {out_p.name} (1080x1920, {out_p.stat().st_size/1024:.1f} KB)", flush=True)
    return out_p
