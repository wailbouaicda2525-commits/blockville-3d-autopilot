#!/usr/bin/env python3
"""
BLOCKVILLE 3D ANTHOLOGY AUTOPILOT — thumbnail_engine_v1.py (V3 VISUAL-UNIQUE DUAL-SAFE)
Recalculated to exact pixel geometry verified on real YouTube Android Shorts (3:5 = 432x720),
Shorts Feed (9:16 = 405x720), Home Shelf (2:3 = 480x720), and Desktop/Playlists (16:9 = 1280x720):
  - FULL-BLEED 1280x720 SEAMLESS ARTWORK (ZERO hard vertical cut lines, ZERO skinny 405px box!)
  - SHORTS GOLDEN SAFE BOX: x=472..808 (width <= 336px), y=26..614
      * Top Season Pill: y=26..66 (max_w=254px, clears YouTube top-right ⋮ menu at x=810..856!)
      * Uncovered Hero Portrait Window: y=74..420 (ZERO stickers covering character face/hat!)
      * Giant 2-Line Headline + Episode Tag: y=440..612 (clears YouTube bottom 'XX vues' at y=635..720!)
  - LONG-FORM 16:9 MOVIE POSTER: Full 1280x720 rule-of-thirds layout (bottom-right 100% clear for timestamp!)
  - 28 deterministic per-episode layout/palette/framing recipes plus 6 per-season visual languages:
      1) pixar_comic     (Season 1: Blockville)
      2) cyber_neon      (Season 2: Neon City 2099)
      3) gold_challenge  (Season 3: Island of Secrets)
      4) mystic_dossier  (Season 4: Shadow Academy)
      5) emerald_heist   (Season 5+ Infinite)
      6) arctic_cinema   (Season 6+ Infinite)
"""
import colorsys
import hashlib
import math
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

BASE_DIR = Path(__file__).resolve().parent
FONT_BLACK = str(BASE_DIR / "fonts" / "Montserrat-Black.ttf")
FONT_BOLD = str(BASE_DIR / "fonts" / "Montserrat-Bold.ttf")

# Per-Season Template Style Presets (distinct visual language per Season!)
SHORT_LAYOUTS = (
    "impact_bottom",
    "headline_top",
    "mid_billboards",
    "diagonal_cards",
    "split_reveal",
    "portal_poster",
    "asymmetric_stack",
)
SHORT_MOTIFS = (
    "diagonal_speed",
    "target_rings",
    "checker_blocks",
    "split_light",
    "signal_bars",
    "comic_arrows",
    "portal_frame",
)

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


def miniature_art_direction(episode: dict) -> dict:
    """Return a deterministic, visibly distinct recipe for one episode.

    Adjacent episodes rotate layout, motif, hero framing, and hue by the golden
    angle.  The recipe is persisted with publication history so a filename or
    wording-only change can never masquerade as a new design.
    """
    season_num = int(episode.get("season_num") or 1)
    ep_num = int(episode.get("ep_num") or 1)
    episode_id = str(episode.get("episode_id") or episode.get("ep_slug") or f"s{season_num}e{ep_num}")
    world = episode.get("world_theme") or {}
    base_rgb = tuple(world.get("accent_rgb") or (255, 224, 27))
    base_h, _, _ = colorsys.rgb_to_hsv(*(channel / 255.0 for channel in base_rgb))
    hue = (base_h + (ep_num - 1) * 0.38196601125 + (season_num - 1) * 0.071) % 1.0
    primary_f = colorsys.hsv_to_rgb(hue, 0.82, 1.0)
    secondary_f = colorsys.hsv_to_rgb((hue + 0.43) % 1.0, 0.78, 0.96)
    tint_f = colorsys.hsv_to_rgb((hue + 0.04) % 1.0, 0.72, 0.16)
    primary = tuple(int(round(value * 255)) for value in primary_f)
    secondary = tuple(int(round(value * 255)) for value in secondary_f)
    tint = tuple(int(round(value * 255)) for value in tint_f)
    layout = SHORT_LAYOUTS[(ep_num - 1) % len(SHORT_LAYOUTS)]
    motif = SHORT_MOTIFS[((ep_num - 1) * 3 + season_num - 1) % len(SHORT_MOTIFS)]
    composition_phase = ((ep_num - 1) // len(SHORT_LAYOUTS)) % 4
    phase_treatment = ("open_cinema", "left_rail", "top_window", "diamond_cut")[composition_phase]
    zoom = (1.00, 1.10, 1.20, 1.29)[(ep_num + season_num - 2) % 4]
    x_shift = (-0.16, 0.13, -0.06, 0.18, 0.0)[(ep_num * 2 + season_num) % 5]
    y_shift = (-0.10, 0.04, 0.12, -0.03)[(ep_num + season_num) % 4]
    hue_degrees = int(round(hue * 359))
    recipe = (
        f"{layout}:{motif}:{phase_treatment}:h{hue_degrees:03d}:"
        f"z{int(round(zoom * 100)):03d}:x{int(round((x_shift + 0.2) * 100)):02d}:"
        f"y{int(round((y_shift + 0.2) * 100)):02d}"
    )
    return {
        "version": "episode-art-v1",
        "episode_id": episode_id,
        "layout": layout,
        "motif": motif,
        "composition_phase": composition_phase,
        "phase_treatment": phase_treatment,
        "primary_rgb": list(primary),
        "secondary_rgb": list(secondary),
        "tint_rgb": list(tint),
        "hero_zoom": zoom,
        "hero_x_shift": x_shift,
        "hero_y_shift": y_shift,
        "recipe": recipe,
        "id": hashlib.sha256(f"{season_num}:{ep_num}:{episode_id}:{recipe}".encode("utf-8")).hexdigest()[:16],
    }


def _reframe_for_episode(raw: Image.Image, direction: dict) -> Image.Image:
    zoom = float(direction.get("hero_zoom") or 1.0)
    if zoom <= 1.001:
        return raw
    width, height = raw.size
    crop_w = max(2, int(round(width / zoom)))
    crop_h = max(2, int(round(height / zoom)))
    x_room = max(0, width - crop_w)
    y_room = max(0, height - crop_h)
    x_center = width / 2.0 + float(direction.get("hero_x_shift") or 0.0) * x_room
    y_center = height / 2.0 + float(direction.get("hero_y_shift") or 0.0) * y_room
    left = max(0, min(width - crop_w, int(round(x_center - crop_w / 2.0))))
    top = max(0, min(height - crop_h, int(round(y_center - crop_h / 2.0))))
    return raw.crop((left, top, left + crop_w, top + crop_h)).resize(raw.size, Image.Resampling.LANCZOS)


def _apply_composition_phase(canvas: Image.Image, direction: dict, ep_num: int) -> None:
    """Give each seven-episode block a radically different poster architecture."""
    width, height = canvas.size
    x0, x1 = 437, 843
    primary = tuple(direction["primary_rgb"])
    secondary = tuple(direction["secondary_rgb"])
    phase = int(direction.get("composition_phase") or 0)
    if phase == 0:
        return
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    if phase == 1:  # editorial left rail + offset picture window
        draw.rectangle([x0, 65, x0 + 108, 630], fill=(5, 9, 18, 218))
        draw.rectangle([x0 + 108, 65, x0 + 124, 630], fill=(*primary, 225))
        draw.polygon([(x1, 65), (x1, 250), (x1 - 135, 65)], fill=(*secondary, 120))
        draw.text((x0 + 54, 315), "EP", font=_font(FONT_BLACK, 34), fill=(*primary, 255), anchor="mm")
        draw.text((x0 + 54, 370), f"{ep_num:02d}", font=_font(FONT_BLACK, 54), fill=(255, 255, 255, 255), anchor="mm")
    elif phase == 2:  # horizontal cinematic window with hard colour shelves
        draw.rectangle([x0, 65, x1, 236], fill=(5, 9, 18, 190))
        draw.rectangle([x0, 236, x1, 252], fill=(*secondary, 235))
        draw.polygon([(x0, 510), (x1, 430), (x1, 630), (x0, 630)], fill=(*primary, 112))
        draw.line([(x0, 510), (x1, 430)], fill=(255, 255, 255, 195), width=7)
        for x in range(x0 + 24, x1 - 10, 58):
            draw.ellipse([x, 91, x + 18, 109], fill=(*primary, 210))
    else:  # high-contrast diamond cut / four-corner frame
        draw.polygon([(x0, 65), (640, 65), (x0, 330)], fill=(5, 9, 18, 205))
        draw.polygon([(x1, 65), (640, 65), (x1, 330)], fill=(*primary, 132))
        draw.polygon([(x0, 630), (640, 630), (x0, 365)], fill=(*secondary, 125))
        draw.polygon([(x1, 630), (640, 630), (x1, 365)], fill=(5, 9, 18, 210))
        draw.line([(640, 82), (820, 348), (640, 612), (460, 348), (640, 82)], fill=(255, 255, 255, 190), width=9)
    canvas.alpha_composite(layer)


def _apply_episode_motif(canvas: Image.Image, direction: dict) -> None:
    """Paint a large episode-specific composition cue inside the vertical core."""
    width, height = canvas.size
    x0, x1 = 437, 843
    primary = tuple(direction["primary_rgb"])
    secondary = tuple(direction["secondary_rgb"])
    motif = str(direction["motif"])
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    if motif == "diagonal_speed":
        for offset in range(-220, 720, 105):
            draw.polygon(
                [(x0, offset), (x0 + 42, offset - 34), (x1, offset + 240), (x1, offset + 294)],
                fill=(*primary, 54),
            )
    elif motif == "target_rings":
        for radius, alpha in ((250, 48), (190, 62), (128, 78)):
            draw.ellipse(
                [640 - radius, 300 - radius, 640 + radius, 300 + radius],
                outline=(*secondary, alpha), width=18,
            )
    elif motif == "checker_blocks":
        size = 68
        for row, y in enumerate(range(72, 616, size)):
            for col, x in enumerate(range(x0, x1, size)):
                if (row + col) % 2 == 0:
                    draw.rectangle([x, y, min(x + size, x1), min(y + size, 616)], fill=(*primary, 35))
    elif motif == "split_light":
        draw.polygon([(x0, 68), (650, 68), (575, 626), (x0, 626)], fill=(*primary, 66))
        draw.polygon([(650, 68), (x1, 68), (x1, 626), (575, 626)], fill=(*secondary, 58))
        draw.line([(650, 68), (575, 626)], fill=(255, 255, 255, 155), width=8)
    elif motif == "signal_bars":
        for index, bar_h in enumerate((92, 146, 206, 272, 342)):
            left = x0 + 18 + index * 73
            draw.rounded_rectangle(
                [left, 392 - bar_h // 2, left + 42, 392 + bar_h // 2],
                radius=16, fill=(*(primary if index % 2 == 0 else secondary), 52),
            )
    elif motif == "comic_arrows":
        for cy, flip in ((198, False), (354, True), (510, False)):
            if flip:
                points = [(x1 - 18, cy), (x1 - 118, cy - 48), (x1 - 118, cy - 17), (x0 + 34, cy - 17), (x0 + 34, cy + 17), (x1 - 118, cy + 17), (x1 - 118, cy + 48)]
            else:
                points = [(x0 + 18, cy), (x0 + 118, cy - 48), (x0 + 118, cy - 17), (x1 - 34, cy - 17), (x1 - 34, cy + 17), (x0 + 118, cy + 17), (x0 + 118, cy + 48)]
            draw.polygon(points, fill=(*secondary, 48))
    else:  # portal_frame
        draw.rounded_rectangle([x0 + 22, 82, x1 - 22, 610], radius=86, outline=(*primary, 130), width=18)
        draw.rounded_rectangle([x0 + 42, 102, x1 - 42, 590], radius=72, outline=(*secondary, 96), width=8)
        for corner_x, corner_y in ((x0 + 40, 100), (x1 - 40, 100), (x0 + 40, 592), (x1 - 40, 592)):
            draw.ellipse([corner_x - 12, corner_y - 12, corner_x + 12, corner_y + 12], fill=(255, 255, 255, 185))
    canvas.alpha_composite(layer)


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


def _paste_headline_card(
    canvas: Image.Image,
    text: str,
    font: ImageFont.FreeTypeFont,
    center_y: int,
    angle: float,
    foreground: tuple[int, int, int],
    background: tuple[int, int, int],
) -> None:
    card = Image.new("RGBA", (370, 92), (0, 0, 0, 0))
    draw = ImageDraw.Draw(card)
    draw.rounded_rectangle([8, 13, 362, 83], radius=14, fill=(5, 9, 18, 220))
    draw.rounded_rectangle([5, 5, 357, 75], radius=14, fill=(*background, 250), outline=(255, 255, 255, 235), width=4)
    draw.text((181, 41), text, font=font, fill=(*foreground, 255), stroke_width=2, stroke_fill=(5, 9, 18, 255), anchor="mm")
    card = card.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    canvas.alpha_composite(card, (640 - card.width // 2, center_y - card.height // 2))


def _draw_short_episode_layout(
    canvas: Image.Image,
    direction: dict,
    style: str,
    brand_short: str,
    top_line: str,
    pop_line: str,
    stamp_txt: str,
    top_text_rgb: tuple,
    pill_text_rgb: tuple,
) -> None:
    """Draw one of seven alternating safe-zone compositions."""
    primary = tuple(direction["primary_rgb"])
    secondary = tuple(direction["secondary_rgb"])
    layout = str(direction["layout"])
    draw = ImageDraw.Draw(canvas)
    safe_w = 304

    pill_y = 576 if layout == "headline_top" else 86
    pill_text = brand_short
    pill_font = _fit_font(draw, pill_text, 21, 15, 224)
    pill_w = min(256, int(draw.textlength(pill_text, font=pill_font)) + 34)
    pill_box = [640 - pill_w // 2, pill_y, 640 + pill_w // 2, pill_y + 34]
    dark_pill = style in ("cyber_neon", "mystic_dossier", "emerald_heist") or layout in (
        "mid_billboards", "portal_poster",
    )
    if dark_pill:
        draw.rounded_rectangle(pill_box, radius=8, fill=(8, 12, 24, 238), outline=(*primary, 255), width=3)
        draw.text((640, pill_y + 17), pill_text, font=pill_font, fill=(*primary, 255), anchor="mm")
    else:
        draw.rounded_rectangle(pill_box, radius=12, fill=(*primary, 255), outline=(10, 14, 24, 255), width=4)
        draw.text((640, pill_y + 17), pill_text, font=pill_font, fill=(*pill_text_rgb, 255), anchor="mm")

    top_font = _fit_font(draw, top_line, 58, 31, safe_w)
    pop_font = _fit_font(draw, pop_line, 62, 33, safe_w)
    glow = (*primary, 130) if style in ("cyber_neon", "mystic_dossier", "emerald_heist") else None

    stamp_y = 576
    if layout == "headline_top":
        _draw_3d_text(canvas, (640, 164), top_line, top_font, (*top_text_rgb, 255), stroke_w=8, extrude_px=5)
        _draw_3d_text(canvas, (640, 238), pop_line, pop_font, (*primary, 255), stroke_w=9, extrude_px=6, glow_rgba=glow)
        stamp_y = 284
    elif layout == "mid_billboards":
        top_card_font = _fit_font(draw, top_line, 48, 29, 292)
        pop_card_font = _fit_font(draw, pop_line, 52, 31, 292)
        _paste_headline_card(canvas, top_line, top_card_font, 286, 0.0, (255, 255, 255), secondary)
        _paste_headline_card(canvas, pop_line, pop_card_font, 382, 0.0, (8, 12, 24), primary)
        stamp_y = 492
    elif layout == "diagonal_cards":
        top_card_font = _fit_font(draw, top_line, 47, 29, 288)
        pop_card_font = _fit_font(draw, pop_line, 51, 31, 288)
        _paste_headline_card(canvas, top_line, top_card_font, 246, -5.5, (255, 255, 255), secondary)
        _paste_headline_card(canvas, pop_line, pop_card_font, 504, 5.5, (8, 12, 24), primary)
    elif layout == "split_reveal":
        draw.rounded_rectangle([478, 156, 802, 222], radius=10, fill=(7, 11, 22, 225), outline=(*secondary, 255), width=4)
        draw.text((790, 189), top_line, font=top_font, fill=(*top_text_rgb, 255), stroke_width=3, stroke_fill=(5, 8, 17, 255), anchor="rm")
        draw.rounded_rectangle([478, 432, 802, 502], radius=10, fill=(*primary, 238), outline=(255, 255, 255, 230), width=4)
        draw.text((490, 467), pop_line, font=pop_font, fill=(7, 11, 22, 255), stroke_width=1, stroke_fill=(255, 255, 255, 190), anchor="lm")
        stamp_y = 536
    elif layout == "portal_poster":
        _draw_3d_text(canvas, (640, 154), top_line, top_font, (*primary, 255), stroke_w=8, extrude_px=5, glow_rgba=glow)
        draw.rounded_rectangle([476, 480, 804, 553], radius=28, fill=(6, 10, 20, 235), outline=(*secondary, 255), width=5)
        draw.text((640, 517), pop_line, font=pop_font, fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(*secondary, 255), anchor="mm")
    elif layout == "asymmetric_stack":
        left_font = _fit_font(draw, top_line, 52, 30, 280)
        right_font = _fit_font(draw, pop_line, 56, 32, 280)
        draw.polygon([(472, 408), (806, 390), (806, 455), (472, 473)], fill=(6, 10, 20, 232), outline=(*primary, 255))
        draw.text((492, 432), top_line, font=left_font, fill=(255, 255, 255, 255), stroke_width=3, stroke_fill=(4, 7, 15, 255), anchor="lm")
        draw.polygon([(474, 493), (808, 511), (808, 576), (474, 558)], fill=(*secondary, 240), outline=(255, 255, 255, 230))
        draw.text((788, 535), pop_line, font=right_font, fill=(255, 255, 255, 255), stroke_width=3, stroke_fill=(5, 8, 16, 255), anchor="rm")
        stamp_y = 594
    else:  # impact_bottom
        _draw_3d_text(canvas, (640, 460), top_line, top_font, (*top_text_rgb, 255), stroke_w=8, extrude_px=5)
        _draw_3d_text(canvas, (640, 532), pop_line, pop_font, (*primary, 255), stroke_w=9, extrude_px=6, glow_rgba=glow)

    stamp_font = _fit_font(draw, stamp_txt, 20, 15, 232)
    stamp_w = min(264, int(draw.textlength(stamp_txt, font=stamp_font)) + 34)
    stamp_box = [640 - stamp_w // 2, stamp_y, 640 + stamp_w // 2, stamp_y + 32]
    draw.rounded_rectangle(stamp_box, radius=8, fill=(*secondary, 248), outline=(255, 255, 255, 225), width=2)
    draw.text((640, stamp_y + 16), stamp_txt, font=stamp_font, fill=(255, 255, 255, 255), anchor="mm")

    # A thick alternating frame makes the composition difference visible even at
    # Shorts-shelf size; it is inside the exact centered 9:16 crop.
    if int(direction["id"][:2], 16) % 2:
        draw.line([(446, 76), (446, 620)], fill=(*primary, 245), width=10)
        draw.line([(834, 76), (834, 620)], fill=(*secondary, 210), width=5)
    else:
        draw.line([(446, 76), (834, 76)], fill=(*secondary, 235), width=8)
        draw.line([(446, 620), (834, 620)], fill=(*primary, 245), width=10)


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
    direction = miniature_art_direction(episode)

    style = str(episode.get("miniature_style") or "pixar_comic")
    if style not in STYLE_PRESETS:
        style = "pixar_comic"
    preset = STYLE_PRESETS[style]
    wt = episode.get("world_theme") or {}

    primary = tuple(wt.get("accent_rgb") or preset["primary"])
    secondary = tuple(wt.get("stamp_rgb") or preset["secondary"])
    tint = preset["tint"]
    if aspect == "9:16":
        primary = tuple(direction["primary_rgb"])
        secondary = tuple(direction["secondary_rgb"])
        tint = tuple(direction["tint_rgb"])
        raw = _reframe_for_episode(raw, direction)
    top_text_rgb = preset["top_text"]
    pill_text_rgb = preset["pill_text"]

    s_num = episode.get("season_num", 1)
    ep_num = episode.get("ep_num", 1)
    brand_short = _clean_words(episode.get("brand_pill") or f"SEASON {s_num}")[:16]
    brand_movie = _clean_words(f"{brand_short} • FULL MOVIE")[:28]

    if aspect == "9:16":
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
        _apply_composition_phase(canvas, direction, int(ep_num))
        _apply_episode_motif(canvas, direction)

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

        _draw_short_episode_layout(
            canvas=canvas,
            direction=direction,
            style=style,
            brand_short=brand_short,
            top_line=top_line,
            pop_line=pop_line,
            stamp_txt=stamp_txt,
            top_text_rgb=top_text_rgb,
            pill_text_rgb=pill_text_rgb,
        )

        canvas.convert("RGB").save(out_jpg, quality=94, optimize=True)
        print(f"[MINIATURE 9:16-V3 | {style} | {direction['layout']} | {direction['motif']}] {out_jpg.name} | '{top_line}' / '{pop_line}' ({out_jpg.stat().st_size/1024:.1f} KB)", flush=True)
        return out_jpg

    else:
        # =====================================================================
        # V40 IDEA-1 TOP-BAR SHOCK REVEAL 16:9 (0% Action Covered, 500 DPI!)
        # =====================================================================
        try:
            from thumbnail_v40_idea1 import render_idea1_thumbnail
            render_idea1_thumbnail(
                clean_shot_path, top_line, pop_line, out_jpg,
                left_color=tuple(direction["primary_rgb"]),
                box_bg=tuple(direction["secondary_rgb"]),
                scrim_alpha=0.48 + 0.05 * int(direction["composition_phase"]),
                color_boost=1.10 + 0.04 * ((int(ep_num) - 1) % 4),
                y_anchor=max(0.25, min(0.68, 0.44 + float(direction["hero_y_shift"]))),
                header_y={
                    "impact_bottom": 56,
                    "headline_top": 260,
                    "mid_billboards": 470,
                    "diagonal_cards": 150,
                    "split_reveal": 650,
                    "portal_poster": 360,
                    "asymmetric_stack": 90,
                }[direction["layout"]],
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
