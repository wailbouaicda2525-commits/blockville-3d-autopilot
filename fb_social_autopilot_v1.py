#!/usr/bin/env python3
"""
BLOCKVILLE 3D ANTHOLOGY AUTOPILOT — fb_social_autopilot_v1.py
Dedicated Daily Facebook Monetization & Engagement Autopilot for `Watch Block Ville`:
  - `--mode carousel`: Generates a viral 4-Slide 1080x1350 (4:5 Portrait!) Season-Branded
    3D Comic Dilemma Carousel synced to the active Season (S1..∞) & publishes via Meta Graph API!
  - `--mode text`: Generates an addictive daily interactive Facebook Debate / "WOULD YOU SURVIVE?"
    Text Poll Post via Groq (comment-magnet for Facebook Content Monetization Performance Bonus!).
  - `--mode welcome`: Publishes the official Welcome Post + Launch Carousel once Page is connected.
"""
import argparse
import datetime as dt
import json
import os
import random
import re
import textwrap
import urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from seasons_engine_v1 import get_season_spec
from thumbnail_engine_v1 import STYLE_PRESETS
from publisher_facebook_v1 import publish_fb_carousel, publish_fb_text_post, fb_is_configured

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
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        return None
    for model in ("qwen/qwen3.8-27b", "openai/gpt-oss-120b"):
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
            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=45) as r:
                txt = json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"]
                txt = re.sub(r"<think>[\s\S]*?</think>", "", txt, flags=re.I).strip()
                m = re.search(r"\{[\s\S]*\}", txt)
                if m:
                    return json.loads(m.group(0))
        except Exception as e:
            print(f"[FB-SOCIAL] Groq skipped ({model}: {e})", flush=True)
    return None


def _draw_wrapped(dr: ImageDraw.ImageDraw, text: str, font, cx: int, y_start: int, max_chars: int, fill, line_h: int, stroke_w: int = 0) -> int:
    lines = textwrap.wrap(text, width=max_chars)
    y = y_start
    for ln in lines[:5]:
        if stroke_w > 0:
            dr.text((cx, y), ln, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=(8, 12, 24, 255), anchor="mm")
        else:
            dr.text((cx, y), ln, font=font, fill=fill, anchor="mm")
        y += line_h
    return y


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

    # Clean scenic background blended from our Pixar brand cover + season tint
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

    # Deep bottom gradient for crystal-clear typography
    grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdr = ImageDraw.Draw(grad)
    for y in range(420, H):
        a = int(242 * ((y - 420) / float(H - 420)) ** 1.25)
        gdr.line([(0, y), (W, y)], fill=(8, 12, 24, a))
    canvas.alpha_composite(grad)

    dr = ImageDraw.Draw(canvas)
    # Crisp Season Rim Frame
    dr.rectangle([16, 16, W - 17, H - 17], outline=(*primary, 220), width=8)

    # Top Header Bar: Season Pill + Slide Counter
    f_pill = ImageFont.truetype(FONT_BLACK, 30)
    brand_txt = f"{season.get('brand_pill', 'WATCH BLOCK VILLE')}  •  {kicker}".upper()[:36]
    pw = int(dr.textlength(brand_txt, font=f_pill)) + 54
    dr.rounded_rectangle([54, 52, min(W - 180, 54 + pw), 112], radius=16, fill=(*primary, 255), outline=(10, 14, 24, 255), width=4)
    dr.text((54 + min(W - 234, pw) // 2, 82), brand_txt, font=f_pill, fill=(10, 14, 24, 255), anchor="mm")

    cnt_txt = f"{slide_idx}/{total_slides}"
    dr.rounded_rectangle([W - 160, 52, W - 54, 112], radius=16, fill=(*secondary, 255), outline=(255, 255, 255, 230), width=3)
    dr.text((W - 107, 82), cnt_txt, font=f_pill, fill=(255, 255, 255, 255), anchor="mm")

    # Main Card Typography Block (lower half on Slide 1/4 so Milo portrait shines; centered on Slide 2/3!)
    f_head = ImageFont.truetype(FONT_BLACK, 74 if slide_idx == 1 else 62)
    f_body = ImageFont.truetype(FONT_BOLD, 38)
    head_y = 740 if slide_idx in (1, 4) else 470
    next_y = _draw_wrapped(dr, headline.upper(), f_head, W // 2, head_y, 17, (*primary, 255) if slide_idx != 1 else (255, 255, 255, 255), 84, stroke_w=10)
    _draw_wrapped(dr, body, f_body, W // 2, next_y + 38, 34, (241, 245, 249, 255), 52, stroke_w=3)

    # Bottom Swipe / Vote CTA Strip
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
    hist = _load_hist()
    s_num = int((hist.get("season_progress") or {}).get("short_season", 1))
    season = get_season_spec(s_num, hist)
    ep_row = random.choice(season["episodes"][:-1])
    hero = season["cast_names"]["milo"].split("(")[0].strip()
    villain = season["cast_names"]["mayor"].split("(")[0].strip()

    prompt = f"""Write ONE ultra-viral, short Facebook discussion/poll text post (80-120 words max) for the 3D animated comedy page 'Watch Block Ville' (Season {s_num}: {season['title']}).
Inspiration: {ep_row[1]}.
Style: Punchy 'WOULD YOU SURVIVE THIS RULE?' scenario with 3 hilarious choices (A, B, C) that make thousands of people argue in the comments!
Return ONLY valid JSON: {{"message": "full post text with emojis and 3 hashtags"}}"""
    res = _groq_json(prompt, max_tokens=500)
    if res and res.get("message"):
        msg = str(res["message"]).strip()
    else:
        msg = (
            f"🚨 WOULD YOU SURVIVE {season['title'].upper()}?!\n\n"
            f"Tomorrow morning, {villain} enforces a wild new rule:\n"
            f"👉 {ep_row[1]}.\n\n"
            f"What's your VERY FIRST move?\n"
            f"🅰️ Team up with {hero} to find a sneaky loophole\n"
            f"🅱️ Pay the ridiculous fine and move on\n"
            f"🇨 Start a neighborhood rebellion by noon\n\n"
            f"Drop A, B, or C below — best loophole gets pinned! 👇😂\n\n"
            f"#WatchBlockVille #3DAnimation #Comedy"
        )

    if dry_run:
        print("[DRY-RUN FB TEXT]:\n", msg, flush=True)
        return
    publish_fb_text_post(msg)


def main():
    ap = argparse.ArgumentParser(description="Watch Block Ville — Daily Facebook Engagement Autopilot")
    ap.add_argument("--mode", choices=["carousel", "text", "welcome"], default="carousel")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if not args.dry_run and not fb_is_configured():
        print("[FB SOCIAL] FB_PAGE_ID / FB_PAGE_ACCESS_TOKEN not configured yet — exiting cleanly.", flush=True)
        return

    if args.mode == "welcome":
        run_carousel(dry_run=args.dry_run, is_welcome=True)
    elif args.mode == "text":
        run_text_debate(dry_run=args.dry_run)
    else:
        run_carousel(dry_run=args.dry_run, is_welcome=False)


if __name__ == "__main__":
    main()
