#!/usr/bin/env python3
"""
BLOCKVILLE 3D ANTHOLOGY AUTOPILOT — fb_social_autopilot_v1.py
Dedicated Daily Facebook-ONLY Hype, Teaser & Monetization Autopilot for `Watch Block Ville`:
  - `--mode teaser_short`: Facebook-ONLY Suspense Countdown Poster (`1080x1350`) dropped ~2.5h
    BEFORE the daily Short Reel (`S1 EP02..∞`) with spoiler-free cliffhanger & guess-the-twist bait!
  - `--mode teaser_movie`: Facebook-ONLY Cinema Premiere Poster (`1080x1350`) dropped ~2h
    BEFORE tonight's Full 12-15m 3D Movie (`S1 Movie 01..∞`)!
  - `--mode carousel`: 4-Slide 1080x1350 (4:5 Portrait) Season-Branded 3D Comic Dilemma Carousel.
  - `--mode text`: High-engagement Facebook Debate Poll + 1-line Tomorrow's Episode Sneak Peek.
  - `--mode welcome`: Official Launch Welcome Post + 4-Slide Season Showcase Carousel.
"""
import argparse
import json
import os
import random
import re
import textwrap
import urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from seasons_engine_v1 import get_season_spec, get_next_season_episode
from thumbnail_engine_v1 import STYLE_PRESETS
from publisher_facebook_v1 import (
    publish_fb_carousel,
    publish_fb_photo_post,
    publish_fb_text_post,
    fb_is_configured,
)

BASE_DIR = Path(__file__).resolve().parent
FONT_BLACK = str(BASE_DIR / "fonts/Montserrat-Black.ttf")
FONT_BOLD = str(BASE_DIR / "fonts/Montserrat-Bold.ttf")


def _load_hist() -> dict:
    p = BASE_DIR / "published_history.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _groq_json(prompt: str, max_tokens: int = 1200) -> dict | None:
    import requests
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        return None
    for model in ("openai/gpt-oss-120b", "qwen/qwen3-32b"):
        payload = {
            "model": model,
            "temperature": 0.9,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": "Output ONLY valid JSON for viral US Facebook entertainment posts."},
                {"role": "user", "content": prompt},
            ],
        }
        if "gpt-oss" in model:
            payload["reasoning_effort"] = "low"
        else:
            payload["response_format"] = {"type": "json_object"}
        try:
            r = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                json=payload,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "WatchBlockVilleFB/2.0",
                },
                timeout=45,
            )
            r.raise_for_status()
            txt = r.json()["choices"][0]["message"]["content"]
            txt = re.sub(r"<think>[\s\S]*?</think>", "", txt, flags=re.I).strip()
            m = re.search(r"\{[\s\S]*\}", txt)
            if m:
                return json.loads(m.group(0))
        except Exception as e:
            print(f"[FB-SOCIAL] Groq skipped ({model}: {e})", flush=True)
    return None


def _draw_wrapped(
    dr: ImageDraw.ImageDraw,
    text: str,
    font,
    cx: int,
    y_start: int,
    max_chars: int,
    fill,
    line_h: int,
    stroke_w: int = 0,
    max_lines: int = 5,
) -> int:
    lines = textwrap.wrap(text, width=max_chars)[:max_lines]
    y = y_start
    for ln in lines:
        if stroke_w > 0:
            dr.text((cx, y), ln, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=(8, 12, 24, 255), anchor="mm")
        else:
            dr.text((cx, y), ln, font=font, fill=fill, anchor="mm")
        y += line_h
    return y


def _fit_single_line_font(dr: ImageDraw.ImageDraw, text: str, font_path: str, max_w: int, start_sz: int, min_sz: int = 26):
    sz = start_sz
    while sz >= min_sz:
        f = ImageFont.truetype(font_path, sz)
        if dr.textlength(text, font=f) <= max_w:
            return f
        sz -= 2
    return ImageFont.truetype(font_path, min_sz)


def _render_episode_teaser_poster(
    out_path: Path,
    season: dict,
    slot: dict,
    is_movie: bool,
    headline_top: str,
    headline_bot: str,
    cliffhanger: str,
    cta_line: str,
) -> Path:
    """
    Renders a cinematic 1080x1350 (4:5 Portrait) Facebook-ONLY 'COMING NEXT!' Suspense Teaser Poster.
    Features dramatic Pixar backdrop, red/gold LIVE COUNTDOWN header, spoiler-free mystery box,
    and comment-prediction callout!
    """
    W, H = 1080, 1350
    style = season.get("miniature_style", "pixar_comic")
    preset = STYLE_PRESETS.get(style, STYLE_PRESETS["pixar_comic"])
    wt = season.get("world_theme") or {}
    primary = tuple(wt.get("accent_rgb") or preset["primary"])
    secondary = tuple(wt.get("stamp_rgb") or preset["secondary"])
    tint = preset["tint"]

    # Pick scenic panorama backdrop; for Short Reel posters, composite Milo cleanly inside an unobstructed
    # spotlight frame (y=210..630) so his full face & eyes NEVER get covered by text!
    pano_src = BASE_DIR / "brand/fb_cover_raw_bg.jpg"
    avatar_src = BASE_DIR / "brand/Blockville-Avatar-1080x1080.png"
    bg_src = pano_src if pano_src.exists() else avatar_src
    raw = Image.open(bg_src).convert("RGB")
    rw, rh = raw.size
    tr = W / float(H)
    if rw / float(rh) > tr:
        nw = int(rh * tr)
        x0 = (rw - nw) // 2 if is_movie else int((rw - nw) * 0.12)
        bg = raw.crop((x0, 0, x0 + nw, rh)).resize((W, H), Image.LANCZOS)
    else:
        nh = int(rw / tr)
        bg = raw.crop((0, 0, rw, nh)).resize((W, H), Image.LANCZOS)

    bg = ImageEnhance.Color(bg).enhance(1.18)
    bg = ImageEnhance.Contrast(bg).enhance(1.12)
    if not is_movie:
        bg = bg.filter(ImageFilter.GaussianBlur(radius=3))
    canvas = Image.alpha_composite(bg.convert("RGBA"), Image.new("RGBA", (W, H), (*tint, 118)))

    # On Short Teasers, frame Milo inside a glowing circular cinema portrait medallion (y=208..598)
    # so his shocked eyes & cap pop 100% unobstructed above the headline!
    if not is_movie and avatar_src.exists():
        med_d = 386
        milo = Image.open(avatar_src).convert("RGBA").resize((med_d, med_d), Image.LANCZOS)
        mask = Image.new("L", (med_d, med_d), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, med_d - 1, med_d - 1], fill=255)
        mx = (W - med_d) // 2
        my = 212
        # Soft outer spotlight ring behind Milo
        ring = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        rdr = ImageDraw.Draw(ring)
        rdr.ellipse([mx - 14, my - 14, mx + med_d + 14, my + med_d + 14], fill=(*primary, 245))
        rdr.ellipse([mx - 6, my - 6, mx + med_d + 6, my + med_d + 6], fill=(10, 14, 26, 255))
        canvas.alpha_composite(ring)
        canvas.paste(milo, (mx, my), mask)

    # Top + Bottom theatrical vignette gradients so badges & spoiler-free copy POP at 100% contrast
    grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdr = ImageDraw.Draw(grad)
    for y in range(0, 260):
        a = int(195 * ((260 - y) / 260.0) ** 1.35)
        gdr.line([(0, y), (W, y)], fill=(6, 10, 22, a))
    for y in range(585, H):
        a = int(248 * ((y - 585) / float(H - 585)) ** 1.12)
        gdr.line([(0, y), (W, y)], fill=(6, 10, 22, a))
    canvas.alpha_composite(grad)

    # Glowing Cinema Outer Border
    dr = ImageDraw.Draw(canvas)
    border_col = (250, 204, 21) if is_movie else (239, 68, 68)
    dr.rectangle([16, 16, W - 17, H - 17], outline=(*border_col, 235), width=8)
    dr.rectangle([30, 30, W - 31, H - 31], outline=(255, 255, 255, 90), width=2)

    # TOP ALERT RIBBON (Red for Short Reel Countdown, Gold for Full Movie Premiere!)
    s_num = slot["season_num"]
    ep_num = slot["ep_num"]
    if slot.get("is_finale"):
        alert_txt = f"SEASON {s_num} FINALE  •  DROPPING SOON!"
        ribbon_fill = (220, 38, 38, 255)
        ribbon_fg = (255, 255, 255, 255)
    elif ep_num == 1 and s_num > 1:
        alert_txt = f"NEW SEASON {s_num} PREMIERE  •  COMING SOON!"
        ribbon_fill = (16, 185, 129, 255)
        ribbon_fg = (10, 14, 24, 255)
    elif is_movie:
        alert_txt = "TONIGHT'S FULL 3D MOVIE  •  IN 2 HOURS!"
        ribbon_fill = (250, 204, 21, 255)
        ribbon_fg = (10, 14, 24, 255)
    else:
        alert_txt = "NEW EPISODE ALERT  •  DROPPING IN 2 HOURS!"
        ribbon_fill = (220, 38, 38, 255)
        ribbon_fg = (255, 255, 255, 255)

    f_ribbon = _fit_single_line_font(dr, alert_txt, FONT_BLACK, W - 160, 34, 24)
    rw_box = min(W - 92, int(dr.textlength(alert_txt, font=f_ribbon)) + 68)
    dr.rounded_rectangle(
        [W // 2 - rw_box // 2, 54, W // 2 + rw_box // 2, 126],
        radius=20,
        fill=ribbon_fill,
        outline=(255, 255, 255, 240),
        width=4,
    )
    dr.text((W // 2, 90), alert_txt, font=f_ribbon, fill=ribbon_fg, anchor="mm")

    # SUB-BADGE: Season + Episode Stamp + Exclusive FB Preview Tag
    kind_label = f"FULL MOVIE #{ep_num:02d}" if is_movie else f"EPISODE {ep_num:02d}"
    sub_txt = f"WATCH BLOCK VILLE  •  SEASON {s_num}  •  {kind_label}"
    f_sub = _fit_single_line_font(dr, sub_txt, FONT_BLACK, W - 150, 27, 20)
    sw_box = min(W - 110, int(dr.textlength(sub_txt, font=f_sub)) + 54)
    dr.rounded_rectangle(
        [W // 2 - sw_box // 2, 142, W // 2 + sw_box // 2, 194],
        radius=14,
        fill=(15, 23, 42, 230),
        outline=(*primary, 240),
        width=3,
    )
    dr.text((W // 2, 168), sub_txt, font=f_sub, fill=(*primary, 255), anchor="mm")

    # CENTER SUSPENSE WATERMARK PILL (sits cleanly right below Milo's portrait frame!)
    sneak_txt = "SNEAK PEEK  •  NO SPOILERS"
    f_snk = ImageFont.truetype(FONT_BLACK, 24)
    snk_w = int(dr.textlength(sneak_txt, font=f_snk)) + 48
    dr.rounded_rectangle(
        [W // 2 - snk_w // 2, 606, W // 2 + snk_w // 2, 650],
        radius=22,
        fill=(10, 14, 26, 232),
        outline=(255, 255, 255, 210),
        width=2,
    )
    dr.text((W // 2, 628), sneak_txt, font=f_snk, fill=(255, 255, 255, 250), anchor="mm")

    # GIANT TWO-LINE SUSPENSE HEADLINE
    top_clean = headline_top.upper().strip()[:22]
    bot_clean = headline_bot.upper().strip()[:22]
    f_h1 = _fit_single_line_font(dr, top_clean, FONT_BLACK, W - 120, 94, 50)
    f_h2 = _fit_single_line_font(dr, bot_clean, FONT_BLACK, W - 120, 98, 52)
    dr.text((W // 2, 718), top_clean, font=f_h1, fill=(255, 255, 255, 255), stroke_width=12, stroke_fill=(8, 12, 24, 255), anchor="mm")
    dr.text((W // 2, 810), bot_clean, font=f_h2, fill=(*primary, 255), stroke_width=12, stroke_fill=(8, 12, 24, 255), anchor="mm")

    # CLIFFHANGER MYSTERY GLASS CARD
    dr.rounded_rectangle(
        [68, 874, W - 68, 1146],
        radius=26,
        fill=(12, 18, 34, 226),
        outline=(*primary, 200),
        width=3,
    )
    f_qtag = ImageFont.truetype(FONT_BLACK, 26)
    dr.text((W // 2, 912), "WHAT HAPPENS NEXT?!", font=f_qtag, fill=(*border_col, 255), anchor="mm")

    f_cliff = ImageFont.truetype(FONT_BOLD, 34)
    _draw_wrapped(dr, cliffhanger, f_cliff, W // 2, 964, 41, (241, 245, 249, 255), 44, stroke_w=2, max_lines=4)

    # BOTTOM COMMENT-PREDICTION CTA STRIP
    cta_clean = cta_line.upper().strip()[:40]
    f_cta = _fit_single_line_font(dr, cta_clean, FONT_BLACK, W - 150, 32, 22)
    cw = min(W - 104, int(dr.textlength(cta_clean, font=f_cta)) + 64)
    dr.rounded_rectangle(
        [W // 2 - cw // 2, 1184, W // 2 + cw // 2, 1266],
        radius=22,
        fill=(*secondary, 255),
        outline=(255, 255, 255, 245),
        width=4,
    )
    dr.text((W // 2, 1225), cta_clean, font=f_cta, fill=(255, 255, 255, 255), anchor="mm")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_path, quality=93, optimize=True)
    return out_path


def run_episode_teaser(target: str = "short", dry_run: bool = False) -> None:
    """
    Facebook-ONLY Suspense Teaser Engine:
    Reads the EXACT next upcoming Short or Full Movie from published_history.json + seasons_engine_v1.py,
    builds a spoiler-free hype poster + prediction caption, and posts EXCLUSIVELY to Facebook!
    """
    hist = _load_hist()
    is_movie = (target == "longform")
    season, slot = get_next_season_episode(hist, mode=target)
    s_num = slot["season_num"]
    ep_num = slot["ep_num"]
    premise = slot["premise"]
    hero = season["cast_names"]["milo"].split("(")[0].strip()
    villain = season["cast_names"]["mayor"].split("(")[0].strip()
    kind_desc = "Full 12-15 Minute 3D Movie" if is_movie else "Brand-New 3D Short Episode"

    prompt = f"""You are the viral Facebook community hype director for 'Watch Block Ville' (3D Animated Comedy Anthology).
Write a SPOILER-FREE suspense teaser for our UPCOMING {kind_desc} dropping in ~2 hours EXCLUSIVELY on our Facebook Page!
Season {s_num}: '{season['title']}' ({season['genre']})
Episode: S{s_num} EP{ep_num:02d} ({'GRAND SEASON FINALE!' if slot['is_finale'] else 'Upcoming Episode'})
Hero: {hero} | Villain: {villain}
Plot Premise (DO NOT SPOIL THE ENDING OR LOOPHOLE — ONLY TEASE THE SHOCKING SETUP!): {premise}

Return ONLY valid JSON:
{{
  "poster_top": "SHORT SHOCK LINE 1 (<=15 chars, ALL CAPS)",
  "poster_bottom": "SHORT SHOCK LINE 2 (<=15 chars, ALL CAPS)",
  "poster_cliffhanger": "2-sentence spoiler-free suspense tease ending with '...' (<=115 chars)",
  "poster_cta": "GUESS THE TWIST BEFORE IT DROPS!",
  "fb_caption": "Exciting 5-7 line Facebook teaser post announcing S{s_num} EP{ep_num:02d} drops in ~2 hours! Tease the crazy setup WITHOUT spoiling how {hero} wins, challenge fans to comment their wild prediction before it drops (say we'll pin the closest guess!), remind them to follow/turn on notifications, and end with 4 hashtags (#WatchBlockVille #ComingSoon #3DAnimation #Season{s_num})."
}}"""
    data = _groq_json(prompt, max_tokens=900)
    if not data or not data.get("fb_caption"):
        # Clean spoiler-free fallback splitting off the ending twist if a dash/until exists
        tease_setup = re.split(r"\s+[—\-]\s+|\s+until\s+", premise, maxsplit=1, flags=re.I)[0].strip().rstrip(".")
        if len(tease_setup) < 25:
            tease_setup = premise[:95].rstrip(".")
        data = {
            "poster_top": slot.get("thumb_top") or f"S{s_num} EP{ep_num:02d}",
            "poster_bottom": slot.get("thumb_bottom") or "COMING SOON!",
            "poster_cliffhanger": f"{tease_setup[:105]}... Wait until you see what {hero} does next!",
            "poster_cta": "GUESS THE TWIST BEFORE IT DROPS!",
            "fb_caption": (
                f"🚨 {'TONIGHT’S FULL 3D MOVIE' if is_movie else 'NEXT EPISODE'} DROPPING IN ~2 HOURS! 🎬🔥\n\n"
                f"👀 SNEAK PEEK — Season {s_num} ({season['title']}) • {'Full Movie' if is_movie else 'Episode'} #{ep_num:02d}:\n"
                f"{tease_setup}...\n\n"
                f"🤐 No spoilers yet — but {villain} thinks they finally trapped {hero} for good... until the LAST 10 SECONDS! 😱\n\n"
                f"👇 Drop your wildest guess in the comments BEFORE it goes live — if you guess the twist, we'll pin your comment!\n"
                f"🔔 Follow Watch Block Ville right now so Facebook notifies you the second it drops!\n\n"
                f"#WatchBlockVille #ComingSoon #Season{s_num} #3DAnimation #Cartoon"
            ),
        }

    out_path = Path(f"/tmp/blockville_fb_teaser_{target}.jpg")
    _render_episode_teaser_poster(
        out_path=out_path,
        season=season,
        slot=slot,
        is_movie=is_movie,
        headline_top=str(data.get("poster_top") or slot["thumb_top"]),
        headline_bot=str(data.get("poster_bottom") or slot["thumb_bottom"]),
        cliffhanger=str(data.get("poster_cliffhanger") or premise[:105]),
        cta_line=str(data.get("poster_cta") or "GUESS THE TWIST BEFORE IT DROPS!"),
    )
    print(
        f"[FB TEASER] Rendered {out_path} | Target={target} | Next=S{s_num} EP{ep_num:02d} ({slot['ep_slug']})",
        flush=True,
    )
    if dry_run:
        print("[DRY-RUN FB TEASER CAPTION]:\n", data["fb_caption"], flush=True)
        return
    publish_fb_photo_post(out_path, str(data["fb_caption"]).strip())


def _render_carousel_slide(
    out_path: Path,
    slide_idx: int,
    total_slides: int,
    season: dict,
    kicker: str,
    headline: str,
    body: str,
    footer_cta: str,
) -> Path:
    """Renders an ultra-scroll-stopping 1080x1350 (4:5 Portrait) Season-branded Facebook Comic Card."""
    W, H = 1080, 1350
    style = season.get("miniature_style", "pixar_comic")
    preset = STYLE_PRESETS.get(style, STYLE_PRESETS["pixar_comic"])
    wt = season.get("world_theme") or {}
    primary = tuple(wt.get("accent_rgb") or preset["primary"])
    secondary = tuple(wt.get("stamp_rgb") or preset["secondary"])
    tint = preset["tint"]

    bg_src = BASE_DIR / ("brand/Blockville-Avatar-1080x1080.png" if slide_idx in (1, 4) else "brand/fb_cover_raw_bg.jpg")
    if not bg_src.exists():
        bg_src = BASE_DIR / "brand/Blockville-Avatar-1080x1080.png"
    raw = Image.open(bg_src).convert("RGB")
    rw, rh = raw.size
    tr = W / float(H)
    if rw / float(rh) > tr:
        nw = int(rh * tr)
        x0 = int(((rw - nw) * (slide_idx - 1)) / max(1, total_slides - 1)) if slide_idx in (2, 3) else (rw - nw) // 2
        bg = raw.crop((x0, 0, x0 + nw, rh)).resize((W, H), Image.LANCZOS)
    else:
        nh = int(rw / tr)
        bg = raw.crop((0, 0, rw, nh)).resize((W, H), Image.LANCZOS)

    bg = ImageEnhance.Color(bg).enhance(1.15)
    if slide_idx in (2, 3):
        bg = bg.filter(ImageFilter.GaussianBlur(radius=4))
    canvas = Image.alpha_composite(bg.convert("RGBA"), Image.new("RGBA", (W, H), (*tint, 135 if slide_idx in (1, 4) else 175)))

    grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdr = ImageDraw.Draw(grad)
    for y in range(420, H):
        a = int(242 * ((y - 420) / float(H - 420)) ** 1.25)
        gdr.line([(0, y), (W, y)], fill=(8, 12, 24, a))
    canvas.alpha_composite(grad)

    dr = ImageDraw.Draw(canvas)
    dr.rectangle([16, 16, W - 17, H - 17], outline=(*primary, 220), width=8)

    f_pill = ImageFont.truetype(FONT_BLACK, 30)
    brand_txt = f"{season.get('brand_pill', 'WATCH BLOCK VILLE')}  •  {kicker}".upper()[:36]
    pw = int(dr.textlength(brand_txt, font=f_pill)) + 54
    dr.rounded_rectangle([54, 52, min(W - 180, 54 + pw), 112], radius=16, fill=(*primary, 255), outline=(10, 14, 24, 255), width=4)
    dr.text((54 + min(W - 234, pw) // 2, 82), brand_txt, font=f_pill, fill=(10, 14, 24, 255), anchor="mm")

    cnt_txt = f"{slide_idx}/{total_slides}"
    dr.rounded_rectangle([W - 160, 52, W - 54, 112], radius=16, fill=(*secondary, 255), outline=(255, 255, 255, 230), width=3)
    dr.text((W - 107, 82), cnt_txt, font=f_pill, fill=(255, 255, 255, 255), anchor="mm")

    f_head = ImageFont.truetype(FONT_BLACK, 74 if slide_idx == 1 else 62)
    f_body = ImageFont.truetype(FONT_BOLD, 38)
    head_y = 740 if slide_idx in (1, 4) else 470
    next_y = _draw_wrapped(dr, headline.upper(), f_head, W // 2, head_y, 17, (*primary, 255) if slide_idx != 1 else (255, 255, 255, 255), 84, stroke_w=10)
    _draw_wrapped(dr, body, f_body, W // 2, next_y + 38, 34, (241, 245, 249, 255), 52, stroke_w=3)

    f_cta = ImageFont.truetype(FONT_BLACK, 30)
    cta_txt = footer_cta.upper()[:38]
    cw = min(W - 110, int(dr.textlength(cta_txt, font=f_cta)) + 64)
    dr.rounded_rectangle([W // 2 - cw // 2, H - 142, W // 2 + cw // 2, H - 72], radius=18, fill=(*secondary, 250), outline=(255, 255, 255, 240), width=4)
    dr.text((W // 2, H - 107), cta_txt, font=f_cta, fill=(255, 255, 255, 255), anchor="mm")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_path, quality=93, optimize=True)
    return out_path


def run_carousel(dry_run: bool = False, is_welcome: bool = False) -> None:
    hist = _load_hist()
    s_num = int((hist.get("season_progress") or {}).get("short_season", 1))
    season = get_season_spec(s_num, hist)
    hero = season["cast_names"]["milo"].split("(")[0].strip()
    villain = season["cast_names"]["mayor"].split("(")[0].strip()
    ep_row = random.choice(season["episodes"][:-1])
    premise = ep_row[1]

    if is_welcome:
        data = {
            "caption": (
                f"🎬 WELCOME TO WATCH BLOCK VILLE — OFFICIAL 3D ANIMATED SERIES!\n\n"
                f"Every 28 episodes = a BRAND-NEW Season, new characters, and a totally wild new world:\n"
                f"🔥 Season 1: Blockville Crazy Laws (LIVE NOW!)\n"
                f"🤖 Season 2: Neon City 2099 (AI Overlord)\n"
                f"🏝️ Season 3: Island of Secrets ($100M Survival)\n"
                f"⚡ Season 4: Shadow Academy (Secret Powers) — and INFINITE seasons after!\n\n"
                f"👇 Which Season are you MOST hyped to watch? Drop 1, 2, 3, or 4 in the comments!\n"
                f"🔔 Follow the page for daily 3D Reels & full 15-minute 3D Movies EVERY DAY!\n\n"
                f"#WatchBlockVille #3DAnimation #AnimatedSeries #Cartoon #Comedy"
            ),
            "slides": [
                ("WELCOME!", "WOULD YOU SURVIVE BLOCKVILLE?!", "New 3D Shorts & Full 15-Min Movies EVERY SINGLE DAY!", "SWIPE TO SEE ALL SEASONS ->"),
                ("SEASON 1", "CRAZY TOWN LAWS", "What if breathing, sleeping, or smiling had a $299/month subscription?", "SWIPE FOR SEASON 2 ->"),
                ("SEASON 2-4", "NEW WORLDS EVERY 28 EPS!", "Neon City 2099, $100M Island of Secrets, Shadow Academy & INFINITE Seasons!", "SWIPE TO VOTE ->"),
                ("YOUR VOTE", "WHICH WORLD FIRST?", "Comment 1 (Crazy Laws), 2 (2099 AI), 3 ($100M Island), or 4 (Superpowers)!", "COMMENT YOUR PICK BELOW!"),
            ],
        }
    else:
        prompt = f"""Create a viral 4-slide Facebook comic carousel for 3D animated series Season {s_num}: '{season['title']}' ({season['genre']}).
Hero: {hero}. Villain: {villain}. Episode inspiration: {premise}.
Return ONLY valid JSON:
{{
  "caption": "Punchy engaging Facebook post caption (3-5 lines) ending with a comment debate question + 4 hashtags",
  "slides": [
    ["SLIDE 1 KICKER <=14 CHARS", "BOLD SHOCK TITLE <=28 CHARS", "Short punchy hook sentence <=95 chars", "SWIPE TO SEE THE TRAP ->"],
    ["THE RULE", "CRAZY RULE TITLE <=28 CHARS", "How {villain} rigs the rule against everyone <=100 chars", "SWIPE FOR THE LOOPHOLE ->"],
    ["THE LOOPHOLE", "GENIUS COMEBACK <=28 CHARS", "How {hero} flips the rule upside down hilariously <=100 chars", "SWIPE TO VOTE ->"],
    ["YOUR TURN", "WHAT WOULD YOU DO?!", "Option A vs Option B dilemma forcing fans to comment <=100 chars", "COMMENT A OR B BELOW!"]
  ]
}}"""
        data = _groq_json(prompt, max_tokens=1200)
        if not data or len(data.get("slides") or []) < 4:
            data = {
                "caption": f"🤯 In {season['title']}: {premise}\n\nBe honest — would you pay {villain}'s crazy fee or team up with {hero} to break the system? Comment A or B below! 👇\n\n#WatchBlockVille #Season{s_num} #3DAnimation #Comedy",
                "slides": [
                    ("CRAZY RULE", ep_row[2] + " " + ep_row[3], premise[:95], "SWIPE TO SEE THE TRAP ->"),
                    ("VILLAIN PLAN", f"{villain.upper()}'S SCAM", f"{villain} charges everyone an outrageous fee — zero exceptions allowed!", "SWIPE FOR THE LOOPHOLE ->"),
                    ("BIG BRAIN", f"{hero.upper()}'S LOOPHOLE", f"{hero} finds one sneaky sentence in page 99 of the rulebook and flips the trap!", "SWIPE TO VOTE ->"),
                    ("YOUR MOVE", "TEAM HERO OR PAY UP?", f"A) Join {hero}'s wild loophole plan  OR  B) Pay {villain}'s crazy fee?", "COMMENT A OR B BELOW!"),
                ],
            }

    out_dir = Path("/tmp/blockville_fb_carousel")
    slide_paths = []
    for idx, (kicker, head, body, cta) in enumerate(data["slides"][:4], 1):
        sp = _render_carousel_slide(out_dir / f"slide_{idx}.jpg", idx, 4, season, kicker, head, body, cta)
        slide_paths.append(sp)

    print(f"[FB CAROUSEL] Rendered 4 slides in {out_dir} | Season {s_num}: {season['title']}", flush=True)
    if dry_run:
        print("[DRY-RUN] Caption:\n", data["caption"], flush=True)
        return
    publish_fb_carousel(slide_paths, data["caption"])


def run_text_debate(dry_run: bool = False) -> None:
    """Nightly Facebook Debate Poll + 1-line Tomorrow's Next Episode Cliffhanger Teaser!"""
    hist = _load_hist()
    nxt_season, nxt_slot = get_next_season_episode(hist, mode="short")
    s_num = nxt_slot["season_num"]
    ep_num = nxt_slot["ep_num"]
    ep_row = random.choice(nxt_season["episodes"][:-1])
    hero = nxt_season["cast_names"]["milo"].split("(")[0].strip()
    villain = nxt_season["cast_names"]["mayor"].split("(")[0].strip()
    nxt_hint = re.split(r"\s+[—\-]\s+|\s+until\s+", nxt_slot["premise"], maxsplit=1, flags=re.I)[0].strip()

    prompt = f"""Write ONE ultra-viral, short Facebook discussion/poll text post (85-130 words max) for the 3D animated comedy page 'Watch Block Ville' (Season {s_num}: {nxt_season['title']}).
Debate Scenario Inspiration: {ep_row[1]}.
ALSO end with a super-exciting 1-line '👀 TOMORROW'S EPISODE SNEAK PEEK (S{s_num} EP{ep_num:02d})' teaser hinting at: '{nxt_hint}' WITHOUT spoiling the ending!
Style: Punchy 'WOULD YOU SURVIVE THIS RULE?' scenario with 3 hilarious choices (A, B, C) that make thousands of people argue in the comments!
Return ONLY valid JSON: {{"message": "full post text with emojis and 3 hashtags"}}"""
    res = _groq_json(prompt, max_tokens=550)
    if res and res.get("message"):
        msg = str(res["message"]).strip()
    else:
        msg = (
            f"🚨 WOULD YOU SURVIVE {nxt_season['title'].upper()}?!\n\n"
            f"Tomorrow morning, {villain} enforces a wild new rule:\n"
            f"👉 {ep_row[1]}.\n\n"
            f"What's your VERY FIRST move?\n"
            f"🅰️ Team up with {hero} to find a sneaky loophole\n"
            f"🅱️ Pay the ridiculous fine and move on\n"
            f"🇨 Start a neighborhood rebellion by noon\n\n"
            f"Drop A, B, or C below — best loophole gets pinned! 👇😂\n\n"
            f"👀 P.S. TOMORROW'S NEW EPISODE (S{s_num} EP{ep_num:02d}) SNEAK PEEK: {nxt_hint[:95]}... stay tuned! 🔥\n\n"
            f"#WatchBlockVille #ComingSoon #3DAnimation"
        )

    if dry_run:
        print("[DRY-RUN FB TEXT]:\n", msg, flush=True)
        return
    publish_fb_text_post(msg)


def main():
    ap = argparse.ArgumentParser(description="Watch Block Ville — Facebook-Only Hype, Teaser & Engagement Autopilot")
    ap.add_argument(
        "--mode",
        choices=["teaser_short", "teaser_movie", "versus_ab", "before_after_whatif", "before_after", "what_if", "text", "carousel", "welcome"],
        default="teaser_short",
    )
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if not args.dry_run and not fb_is_configured():
        print("[FB SOCIAL] FB_PAGE_ID / FB_PAGE_ACCESS_TOKEN not configured yet — exiting cleanly.", flush=True)
        return

    if args.mode in ("versus_ab", "before_after", "what_if", "before_after_whatif"):
        from fb_viral_single_cards import run_viral_single_card
        run_viral_single_card("watch_block_ville", args.mode, out_dir="/tmp", dry_run=args.dry_run)
        return

    if args.mode == "teaser_short":
        run_episode_teaser(target="short", dry_run=args.dry_run)
    elif args.mode == "teaser_movie":
        run_episode_teaser(target="longform", dry_run=args.dry_run)
    elif args.mode == "welcome":
        run_carousel(dry_run=args.dry_run, is_welcome=True)
    elif args.mode == "text":
        run_text_debate(dry_run=args.dry_run)
    else:
        run_carousel(dry_run=args.dry_run, is_welcome=False)


if __name__ == "__main__":
    main()
