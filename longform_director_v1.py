#!/usr/bin/env python3
"""
BLOCKVILLE 3D AUTOPILOT — longform_director_v1.py
Generates 12-to-15 Minute (16:9 Full HD) 5-Chapter 3D Animated Blockville Comedy Movies
via Groq Free 2026 Models (qwen/qwen3.8-27b -> openai/gpt-oss-120b):
  - Cold Open (0-15s): Instant peak-chaos hook & mystery setup before rewinding!
  - 5 Escalating Chapters (~2.2-2.6 min each = 12-15 minutes total, ~1,850-2,150 spoken words)
  - High-CTR YouTube Title + 2-4 Word Viral Miniature Hook (`thumb_top`, `thumb_bottom`, `thumb_stamp`)
  - Full zero-fail deterministic expansion fallback if any chapter API call ever drops!
"""
import json
import os
import random
import re
import time
import urllib.request

from story_director_v1 import (
    VALID_LOCATIONS as VALID_LOCS,
    VALID_CHARS,
    VALID_ANIMS,
    VALID_EXPRS,
    VALID_CAMERAS as VALID_CAMS,
    VALID_VFX,
    VALID_SFX,
    _extract_json_obj,
    _load_history,
)

# 24 Ultra-High-RPM Clean American Satire Movie Concepts (Relatable Finance / Laws / Tech / Everyday Chaos!)
LONGFORM_SAGAS = [
    ("lf_credit_dystopia", "In Blockville, your Credit Score floats over your head — and Mayor Sterling starts charging $999/month just to walk on the sidewalk if your score drops below 700", "CREDIT SCORE", "BANNED?!", "$999/MO!"),
    ("lf_gravity_hoa", "Mayor Sterling turns Gravity into a $299/month HOA subscription — and when Milo forgets to autopay, his entire house and school start floating into outer space", "GRAVITY TAX", "$299/MO?!", "FLOATING!"),
    ("lf_mandatory_tip", "Blockville passes a Mandatory 500% Tipping Law on EVERYTHING — even breathing, opening doors, and getting arrested — until Milo tips the Mayor with Monopoly money", "500% TIP LAW", "ARRESTED?!", "500% TIP!"),
    ("lf_sleep_tax", "Mayor Sterling installs a Dream Meter on every pillow and charges $50 per hour of sleep — turning the entire town into hilariously chaotic zombies", "SLEEP TAX", "$50/HOUR?!", "NO SLEEP!"),
    ("lf_wifi_currency", "Blockville bans real money and switches to Wi-Fi Bars as legal currency — Milo has 1 bar while Karen buys the whole supermarket with a 5G tower hat", "WIFI MONEY", "BROKE AT 1 BAR", "NO SIGNAL!"),
    ("lf_rent_auction", "Every Monday morning, every bedroom and desk in Blockville goes to live auction — Karen outbids Milo for his own kitchen until Grandma Bess buys City Hall", "RENT AUCTION", "EVICTED?!", "SOLD OUT!"),
    ("lf_word_limit", "Mayor Sterling caps every citizen at 50 spoken words per day and sells extra words for $100 each — Milo beats the system using silent chaos and giant signs", "50 WORDS", "A DAY?!", "SILENCED!"),
    ("lf_time_bank", "In Blockville, your bank balance is literally the hours left in your weekend — Chad wastes his buying a gold skateboard while Milo invents a time-refund loophole", "TIME BANK", "0 HOURS LEFT", "BANKRUPT!"),
    ("lf_weather_paywall", "Mayor Sterling puts sunlight behind a $49.99/month Pro subscription — unpaid lawns get permanent personal rainclouds until Gizmo builds a giant mirror", "SUNLIGHT", "$49.99/MO?!", "PAYWALLED!"),
    ("lf_parking_empire", "Every single square foot of pavement in Blockville gets a $5-per-second parking meter — even standing still in Mega Mart triggers Officer Brick's ticket cannon", "$5/SECOND", "TO STAND?!", "TICKETED!"),
    ("lf_grocery_surge", "Mega Mart introduces AI Surge Pricing where milk jumps from $3 to $4,200 the second you look hungry — Milo and Grandma launch a backyard food rebellion", "$4,200 MILK", "SURGE PRICE!", "SCAMMED!"),
    ("lf_speed_limit_walk", "Mayor Sterling sets a strict 1-MPH sidewalk walking speed limit with laser radar traps — late students get jailed until Milo discovers rolling office chairs are exempt", "1 MPH WALK", "JAILED?!", "TOO FAST!"),
    ("lf_subscription_house", "Milo's landlord turns every item in his house into a micro-subscription — $4 to open the fridge, $9 to flush, $19 to use the stairs — until Milo audits the lease", "$4 FRIDGE", "LOCKED OUT!", "PAY TO LIVE!"),
    ("lf_school_stock_market", "Blockville High turns homework grades into a live Wall Street stock market — Milo shorts Chad's math quiz and accidentally crashes the Mayor's hedge fund", "GRADE CRASH", "BANKRUPT?!", "WALL ST!"),
    ("lf_noise_fine", "Karen becomes Noise Commissioner and fines anyone louder than a whisper $500 — sneezing costs a mortgage until Milo brings a 100-piece silent flash mob to court", "$500 SNEEZE", "ILLEGAL?!", "SHHH!"),
    ("lf_luck_score", "A shiny Luck Meter spawns above everyone's head — Milo wakes up with -999 Luck while the Mayor steals everyone's good luck inside the Bank Vault", "-999 LUCK", "CURSED?!", "STOLEN!"),
    ("lf_hidden_fees", "Every single price tag in Blockville says $1, until checkout adds 47 ridiculous hidden fees — Milo writes a $10,000 'Walking Into Your Store Fee' invoice back to the CEO", "47 FEES ON", "A $1 SODA?!", "EXPOSED!"),
    ("lf_fake_vip", "Blockville divides the town with velvet VIP ropes — VIPs get golden escalators while Regulars get cardboard sidewalks, until Grandma reveals who actually owns the ropes", "VIP ONLY", "TOWN?!", "LOCKED OUT!"),
    ("lf_late_fee_apocalypse", "Milo returns a library book 3 seconds late and compound interest turns the 25-cent fine into $84 million by lunchtime — triggering a courtroom financial meltdown", "$84M LATE", "BOOK FINE?!", "3 SECONDS!"),
    ("lf_battery_life", "Everyone in Blockville gets a floating phone battery % that controls their energy — Mayor Sterling hoards all the chargers and rents outlets for $199 a minute", "1% BATTERY", "LEFT?!", "$199 PLUG!"),
    ("lf_ad_world", "To pay off City Hall's debt, Mayor Sterling puts unskippable 30-second floating ads in front of your eyes every time you blink — Gizmo builds the ultimate Ad-Blocker Helmet", "30-SEC AD", "EVERY BLINK!", "UNSKIPPABLE!"),
    ("lf_robot_cops", "Mayor Sterling replaces Officer Brick with hyper-literal AI Robo-Tickets that arrest people for smiling without a permit — until Milo traps the AI in a logical paradox", "SMILING", "IS ILLEGAL?!", "ARRESTED!"),
    ("lf_shrinkflation_city", "Mega Mart shrinks every product by 90% while doubling the price — Milo gets a microscopic pizza the size of a coin and launches a full courtroom class-action trial", "TINY PIZZA", "$89.99?!", "SCAMMED!"),
    ("lf_zero_cash_day", "Mayor Sterling declares Cash Illegal and charges a 40% 'Digital Tap Tax' on every swipe — Grandma Bess pays her taxes in 800,000 pennies dumped at City Hall", "40% TAP", "TAX?!", "800K COINS!"),
]

CHAPTER_BLUEPRINTS = [
    (
        1,
        "CHAPTER 1: THE ABSURD NEW LAW",
        "OPEN WITH AN EXPLOSIVE 0-15s COLD-OPEN HOOK showing peak chaos right away, then immediately rewind and show Mayor Sterling & CEO Viktor unveiling the crazy new Blockville law and Milo's hilariously disastrous first morning under it.",
        "suburb_street, downtown_square, mega_mart",
    ),
    (
        2,
        "CHAPTER 2: KAREN & OFFICER BRICK STRIKE",
        "Escalate the stakes! Karen weaponizes the new law at high_school and mega_mart; Officer Brick slaps Milo with an outrageous fine and throws him in town_jail while Chad flexes his rich VIP exemption pass.",
        "high_school, mega_mart, suburb_street, town_jail",
    ),
    (
        3,
        "CHAPTER 3: GRANDMA'S SECRET BAILOUT & VAULT CLUE",
        "Unexpected twist! Sneaky billionaire Grandma Bess bails Milo out and shows him a secret blueprint inside bank_vault proving Mayor Sterling and CEO Viktor rigged the entire town law to drain everyone's savings!",
        "town_jail, suburb_street, bank_vault",
    ),
    (
        4,
        "CHAPTER 4: PROFESSOR GIZMO'S GENIUS LOOPHOLE",
        "MID-MOVIE RETENTION RE-HOOK! Midnight heist/experiment inside gizmo_lab! Professor Gizmo discovers an insanely funny legal & scientific loophole buried in paragraph 99 of the Mayor's own contract that turns the penalty upside down!",
        "gizmo_lab, sky_pow, suburb_street",
    ),
    (
        5,
        "CHAPTER 5: THE BLOCKVILLE REVOLUTION",
        "The loophole goes mega-viral across high_school, mega_mart, and downtown_square! Every citizen flips the system, cash & gold rain on Milo's squad, Karen completely melts down, and Mayor Sterling hits the red_alert panic button!",
        "downtown_square, bank_vault, mega_mart, high_school",
    ),
    (
        6,
        "CHAPTER 6: SUPREME COURT SHOWDOWN & INSTANT KARMA",
        "Epic courtroom finale! Mayor Sterling drags Milo to the Supreme Court to ban the loophole, only for Grandma Bess & Gizmo to drop the ultimate proof that the Mayor violated his OWN law! Instant karma sends Mayor Sterling & Karen straight into town_jail, massive victory party, and a fiery comment-war debate question at the end!",
        "courtroom, town_jail, downtown_square",
    ),
]


def _clean_beats(raw_beats: list, ch_num: int, ch_title: str) -> list:
    out = []
    for j, b in enumerate(raw_beats[:18], 1):
        if not isinstance(b, dict):
            continue
        txt = re.sub(r"\[[^\]]*\]|\([^)]*\)", "", str(b.get("text") or "")).strip()
        txt = re.sub(r"\s+", " ", txt)
        if len(txt.split()) < 8:
            continue
        loc = b.get("location", "suburb_street")
        if loc not in VALID_LOCS:
            loc = "suburb_street"
        cam = b.get("camera", "medium")
        if cam not in VALID_CAMS:
            cam = "medium"
        spk = b.get("speaker", "milo")
        if spk not in VALID_CHARS:
            spk = "milo"
        vfx = b.get("vfx", "none")
        if vfx not in VALID_VFX:
            vfx = "none"

        chars = []
        for c in (b.get("chars") or [])[:3]:
            if not isinstance(c, dict):
                continue
            cid = c.get("id", spk)
            if cid not in VALID_CHARS:
                cid = spk
            slot = c.get("slot", "center")
            if slot not in ("left", "center", "right"):
                slot = "center"
            anim = c.get("anim", "idle")
            if anim not in VALID_ANIMS:
                anim = "idle"
            expr = c.get("expr", "happy")
            if expr not in VALID_EXPRS:
                expr = "happy"
            ch_obj = {"id": cid, "slot": slot, "anim": anim, "expr": expr}
            if c.get("float_tag"):
                ch_obj["float_tag"] = str(c["float_tag"])[:14].upper()
            chars.append(ch_obj)
        if not chars:
            chars = [{"id": spk, "slot": "center", "anim": "walk", "expr": "shocked"}]

        badge = None
        if isinstance(b.get("badge"), dict) and b["badge"].get("text"):
            bd = b["badge"]
            badge = {
                "text": str(bd["text"])[:20].upper(),
                "color": str(bd.get("color", "#FFE01B")),
                "style": bd.get("style", "shout") if bd.get("style") in ("shout", "pill", "bubble") else "shout",
                "start_rel": max(0.0, float(bd.get("start_rel", 0.6))),
                "end_rel": max(2.2, float(bd.get("end_rel", 3.8))),
            }

        sfx = []
        for s in (b.get("sfx") or []):
            if isinstance(s, (list, tuple)) and len(s) >= 2 and s[0] in VALID_SFX:
                sfx.append([s[0], max(0.0, float(s[1]))])
        if not sfx:
            sfx = [["whoosh", 0.0], ["pop", 0.5]]

        beat_obj = {
            "id": f"c{ch_num}b{j:02d}",
            "location": loc,
            "camera": cam,
            "speaker": spk,
            "text": txt,
            "chars": chars,
            "vfx": vfx,
            "badge": badge,
            "sfx": sfx,
            "gap_after": 0.45 if j == len(raw_beats[:18]) else 0.16,
        }
        if j == 1:
            beat_obj["chapter_title"] = ch_title
        out.append(beat_obj)
    return out


def _groq_chapter(api_key: str, premise: str, ch_num: int, ch_title: str, ch_goal: str, pref_locs: str, prev_summary: str) -> dict | None:
    prompt = f"""You are the Emmy-winning head comedy writer for BLOCKVILLE 3D, a viral US YouTube 12-to-15 minute animated movie channel (Pixar x MrBeast x Relatable Finance/Laws Satire).

MOVIE PREMISE: "{premise}"
CURRENT CHAPTER: {ch_title} (Chapter {ch_num} of 6)
PREVIOUS STORY RECAP: {prev_summary or 'Start of movie!'}
CHAPTER GOAL: {ch_goal}
PREFERRED LOCATIONS FOR THIS CHAPTER: {pref_locs}

STRICT RULES:
1. Write EXACTLY 14 or 15 dialogue/narration beats for THIS chapter totaling 370 to 430 spoken words (so each beat is 24-30 vivid, punchy spoken words — ~2.5 minutes for this chapter!).
2. Keep dialogue hilarious, fast-paced, visual, clean/family-friendly American English (ZERO profanity, ZERO boring filler, ZERO mentioning TikTok).
3. If Chapter 1: Beat 1 MUST explode straight into peak chaos in the first 8 words (a brutal 0-10s cold-open hook!) and include a bold Beat 1 `badge` at start_rel=0.0. Also return a viral high-CTR YouTube `movie_title` (<= 64 chars, curiosity gap!), `thumb_top` (1-2 ALL-CAPS words), `thumb_bottom` (1-2 explosive ALL-CAPS words), `thumb_stamp` (1-2 words <=12 chars), and `thumb_sub` (<=28 chars).
4. If Chapter 6: Final beat MUST end with a hilarious victory punchline + an addictive debate question ("Team Milo or Team Mayor? Comment below!").
5. Use ONLY these exact enum values:
   - location: suburb_street | high_school | mega_mart | courtroom | town_jail | gizmo_lab | bank_vault | downtown_square | sky_pow
   - chars id & speaker: milo | chad | mayor | officer | grandma | karen | gizmo | ceo
   - anim: idle | walk | run | jump_cheer | panic_flail | angry_shake | sad_facepalm | sit_box | point_smirk | throw_cash | court_slam | victory_dance
   - expr: happy | happy_wink | shocked | angry | sad_closed | stern | cool_shades | smirk
   - camera: medium | closeup | two_shot | wide | low_hero | dramatic_zoom
   - vfx: none | cash_rain | gold_rain | red_alert | giant_head | comic_pow | laser_glow
   - sfx: pop | sad_pop | bounce | chaching | whoosh | vine_boom | fail | comic_pow | ring | ding | riser | cheer | siren | gavel

Return ONLY valid JSON:
{{
  "movie_title": "optional on ch2-5; required on ch1 <= 64 chars",
  "thumb_top": "1-2 GIANT WORDS",
  "thumb_bottom": "1-2 EXPLOSIVE WORDS",
  "thumb_stamp": "SHORT STAMP",
  "thumb_sub": "SHORT TEASER <= 28 CHARS",
  "chapter_recap": "1-sentence summary of what happened in this chapter for continuity",
  "debate_question": "comment debate question",
  "beats": [
    {{
      "location": "suburb_street",
      "camera": "closeup",
      "speaker": "milo",
      "text": "24-30 vivid funny spoken words advancing the story.",
      "chars": [{{"id": "milo", "slot": "center", "anim": "panic_flail", "expr": "shocked", "float_tag": "OPTIONAL"}}],
      "vfx": "none",
      "badge": {{"text": "SHORT POP!", "color": "#FFE01B", "style": "shout", "start_rel": 0.4, "end_rel": 3.4}},
      "sfx": [["whoosh", 0.0], ["pop", 0.8]]
    }}
  ]
}}"""

    for model in ("qwen/qwen3.8-27b", "openai/gpt-oss-120b"):
        payload = {
            "model": model,
            "temperature": 0.84,
            "max_tokens": 5200,
            "messages": [
                {"role": "system", "content": "You output ONLY valid JSON for 3D animated US YouTube comedy movies."},
                {"role": "user", "content": prompt + _empire_v30_boost()},
            ],
        }
        if "gpt-oss" in model:
            payload["reasoning_effort"] = "low"
        else:
            payload["response_format"] = {"type": "json_object"}
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "BlockvilleMovieDirector/1.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=65) as r:
                resp = json.loads(r.read().decode("utf-8"))
                txt = resp["choices"][0]["message"].get("content", "")
                obj = _extract_json_obj(txt)
                beats = _clean_beats(obj.get("beats") or [], ch_num, ch_title)
                words = sum(len(b["text"].split()) for b in beats)
                if len(beats) >= 10 and words >= 240:
                    obj["clean_beats"] = beats
                    print(f"[MOVIE-DIR] Ch{ch_num} via {model}: {len(beats)} beats | {words} words", flush=True)
                    return obj
                print(f"[MOVIE-DIR] Ch{ch_num} {model} too short ({len(beats)}b/{words}w), retrying backup...", flush=True)
        except Exception as e:
            print(f"[MOVIE-DIR] Ch{ch_num} {model} skipped ({e})", flush=True)
    return None


def _fallback_chapter(premise: str, ch_num: int, ch_title: str) -> list:
    """Zero-fail rich comedy fallback chapter (~350 words) if Groq API ever rate-limits."""
    locs = ["suburb_street", "mega_mart", "high_school", "gizmo_lab", "downtown_square", "courtroom", "town_jail"]
    speakers = ["milo", "mayor", "karen", "officer", "gizmo", "grandma", "chad", "ceo"]
    templates = [
        ("milo", "suburb_street", "closeup", "panic_flail", "shocked", "red_alert", f"Nobody in Blockville believed Mayor Sterling would actually enforce this ridiculous rule, until alarms blared across every single street before breakfast and chaos erupted everywhere."),
        ("mayor", "downtown_square", "low_hero", "point_smirk", "smirk", "cash_rain", f"Citizens of Blockville, listen closely because the new town law is strictly official! Pay your outrageous fee immediately or Officer Brick will happily show you our deluxe jail cell."),
        ("karen", "mega_mart", "two_shot", "angry_shake", "angry", "none", f"Excuse me, Milo! I timed you with my gold stopwatch and you clearly broke section four of the handbook, so I am calling security right this second!"),
        ("officer", "mega_mart", "medium", "court_slam", "stern", "red_alert", f"Freeze right there, kid! My scanner never lies and the fine just doubled because you blinked loudly inside aisle seven without a verified deluxe permit."),
        ("chad", "high_school", "medium", "throw_cash", "cool_shades", "gold_rain", f"Hahaha, look at Milo struggling with basic town rules while my family bought the Platinum Exemption Pass before anyone even woke up this morning!"),
        ("grandma", "suburb_street", "closeup", "idle", "happy_wink", "none", f"Relax, Milo sweetheart. Every greedy politician hides one sloppy sentence on page ninety-nine of the legal code, and I brought my magnifying glass."),
        ("gizmo", "gizmo_lab", "dramatic_zoom", "jump_cheer", "shocked", "laser_glow", f"Eureka! Look at my holographic blueprint, Milo! Because the Mayor forgot to exempt backward walking and shiny tin foil receipts, his entire money trap just became our legal goldmine!"),
        ("milo", "sky_pow", "dramatic_zoom", "jump_cheer", "happy", "comic_pow", f"Wait a second — if every single citizen in Blockville uses this loophole at noon sharp, the Mayor will legally owe the whole neighborhood a fortune!"),
        ("ceo", "bank_vault", "wide", "panic_flail", "shocked", "red_alert", f"Mayor! Stop celebrating and check the vault monitor right now! Somehow a teenager and his grandmother just triggered an automatic million-dollar refund wave!"),
        ("milo", "downtown_square", "wide", "victory_dance", "happy", "cash_rain", f"Every single neighbor from high school to Mega Mart showed up with stamped loophole forms, and suddenly the town's greediest scheme flipped upside down in seconds!"),
        ("mayor", "courtroom", "closeup", "court_slam", "angry", "none", f"Order in my courtroom! I demand an emergency verdict banning Milo's clever little trick before I lose my shiny solid-gold golf cart forever!"),
        ("grandma", "courtroom", "low_hero", "point_smirk", "cool_shades", "gold_rain", f"Objection, Your Honor! According to Exhibit A signed by the Mayor himself this morning, Mayor Sterling owes twenty thousand dollars in unpaid penalties right now!"),
        ("officer", "town_jail", "two_shot", "point_smirk", "stern", "comic_pow", f"Sorry Mayor, rules are rules! Step right inside cell number one next to Karen while the rest of Blockville celebrates the greatest comeback in town history."),
        ("milo", "downtown_square", "wide", "jump_cheer", "happy_wink", "gold_rain", f"Blockville finally learned never to bet against a clever loophole! Tell us in the comments right now: would you survive this crazy law or invent an even wilder trick?"),
    ]
    beats = []
    for j, (spk, loc, cam, anim, expr, vfx, txt) in enumerate(templates, 1):
        b = {
            "id": f"c{ch_num}b{j:02d}",
            "location": loc,
            "camera": cam,
            "speaker": spk,
            "text": txt,
            "chars": [{"id": spk, "slot": "center", "anim": anim, "expr": expr}],
            "vfx": vfx,
            "badge": {"text": "CHAOS!" if j == 1 else "PLOT TWIST!", "color": "#FFE01B", "style": "shout", "start_rel": 0.4, "end_rel": 3.4} if j in (1, 7, 12) else None,
            "sfx": [["vine_boom", 0.0], ["pop", 0.6]],
            "gap_after": 0.45 if j == len(templates) else 0.16,
        }
        if j == 1:
            b["chapter_title"] = ch_title
        beats.append(b)
    return beats


def generate_season_movie(season: dict, slot: dict) -> dict:
    """
    Generates the Full 12-15m (6-Chapter) 3D Extended Movie for Season N • EP k (1..28),
    complete with Season N's brand-new cast names, genre, 3D world palette, outfits & EP 28 Finale!
    """
    s_num = season["season_num"]
    ep_num = slot["ep_num"]
    cast_desc = "; ".join(f"{k}={v}" for k, v in (season.get("cast_names") or {}).items())
    finale_note = f" GRAND SEASON FINALE (EPISODE 28 OF 28): Deliver the ultimate climax wrapping up Season {s_num} and teasing a brand-new Season {s_num + 1} with totally new characters!" if slot.get("is_finale") else ""
    premise = (
        f"[SEASON {s_num}: {season['title']} | FULL MOVIE EPISODE {ep_num}/28 | GENRE: {season['genre']}] "
        f"IMPORTANT — SPEAK THESE SEASON {s_num} CHARACTER NAMES IN DIALOGUE (keep JSON char ids milo/mayor/karen/officer/grandma/gizmo/chad/ceo): {cast_desc}. "
        f"STORY: {slot['premise']}.{finale_note}"
    )

    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    all_beats = []
    movie_title = f"S{s_num} EP{ep_num:02d}: {season['title']} — Full 3D Movie"
    thumb_top = slot["thumb_top"]
    thumb_bottom = slot["thumb_bottom"]
    thumb_stamp = slot["thumb_stamp"]
    thumb_sub = (season.get("world_theme") or {}).get("thumb_sub", f"SEASON {s_num} • EP {ep_num:02d}")
    debate_q = "Who was right in this episode? Comment below!"
    prev_summary = ""

    print(f"\n[MOVIE-DIR] Generating 6-Chapter 12-15m 3D Movie: S{s_num} EP{ep_num:02d} ({slot['ep_slug']})", flush=True)
    for ch_num, ch_title, ch_goal, pref_locs in CHAPTER_BLUEPRINTS:
        ch_obj = _groq_chapter(api_key, premise, ch_num, ch_title, ch_goal, pref_locs, prev_summary) if api_key else None
        if ch_obj:
            all_beats.extend(ch_obj["clean_beats"])
            prev_summary = (prev_summary + " " + str(ch_obj.get("chapter_recap") or "")).strip()[-650:]
            if ch_num == 1 and ch_obj.get("movie_title"):
                raw_mt = str(ch_obj["movie_title"]).strip()
                prefix = f"S{s_num} EP{ep_num:02d} FINALE: " if slot.get("is_finale") else f"S{s_num} EP{ep_num:02d}: "
                movie_title = (raw_mt if f"S{s_num}" in raw_mt.upper() else (prefix + raw_mt))[:84]
            if ch_num == 6 and ch_obj.get("debate_question"):
                debate_q = str(ch_obj["debate_question"]).strip()
            time.sleep(4.5)
        else:
            all_beats.extend(_fallback_chapter(premise, ch_num, ch_title))

    total_words = sum(len(b["text"].split()) for b in all_beats)
    print(f"[MOVIE-DIR] COMPLETE '{movie_title}' | beats={len(all_beats)} | words={total_words} (~{total_words/152:.1f} min)", flush=True)
    return {
        "episode_id": slot["ep_slug"],
        "is_longform": True,
        "season_num": s_num,
        "ep_num": ep_num,
        "season_title": season["title"],
        "brand_pill": season["brand_pill"],
        "miniature_style": season.get("miniature_style", slot.get("miniature_style", "pixar_comic")),
        "world_theme": season.get("world_theme"),
        "cast_palette": season.get("cast_palette"),
        "playlist_title": slot["playlist_title"],
        "title": movie_title,
        "hook": all_beats[0]["text"] if all_beats else slot["premise"],
        "premise": slot["premise"],
        "bgm_style": random.choice(["pizzicato", "upbeat", "sneak"]),
        "thumb_top": thumb_top,
        "thumb_bottom": thumb_bottom,
        "thumb_stamp": thumb_stamp,
        "thumb_sub": thumb_sub,
        "debate_question": debate_q,
        "hashtags": ["#blockville", "#3danimation", "#animatedmovie", f"#season{s_num}", "#comedy"],
        "beats": all_beats,
    }


def generate_longform_movie(history_path: str, saga_id_override: str = "") -> dict:
    from blockville_shorts_only import assert_shorts_only

    assert_shorts_only("longform_director_v1.generate_longform_movie")
    """Builds a complete 12-to-15 minute 5-Chapter 3D Blockville Movie episode JSON."""
    hist = _load_history(history_path)
    used_lf = set(hist.get("used_longform", []))

    picked = None
    if saga_id_override:
        for row in LONGFORM_SAGAS:
            if row[0] == saga_id_override:
                picked = row
                break
    if not picked:
        unused = [row for row in LONGFORM_SAGAS if row[0] not in used_lf]
        picked = random.choice(unused if unused else LONGFORM_SAGAS)

    saga_id, premise, def_top, def_bot, def_stamp = picked
    api_key = os.environ.get("GROQ_API_KEY", "").strip()

    all_beats = []
    movie_title = f"When Blockville Passed The Craziest Law Ever..."
    thumb_top, thumb_bottom, thumb_stamp = def_top, def_bot, def_stamp
    thumb_sub = "1 TOWN. 1 CRAZY LAW."
    debate_q = "Team Milo or Team Mayor? Comment below!"
    prev_summary = ""

    print(f"\n[MOVIE-DIR] Generating 6-Chapter 12-15m 3D Saga: {saga_id}", flush=True)
    for ch_num, ch_title, ch_goal, pref_locs in CHAPTER_BLUEPRINTS:
        ch_obj = _groq_chapter(api_key, premise, ch_num, ch_title, ch_goal, pref_locs, prev_summary) if api_key else None
        if ch_obj:
            all_beats.extend(ch_obj["clean_beats"])
            prev_summary = (prev_summary + " " + str(ch_obj.get("chapter_recap") or "")).strip()[-650:]
            if ch_num == 1:
                if ch_obj.get("movie_title"):
                    movie_title = str(ch_obj["movie_title"]).strip()
                if ch_obj.get("thumb_top"):
                    thumb_top = str(ch_obj["thumb_top"]).strip()
                if ch_obj.get("thumb_bottom"):
                    thumb_bottom = str(ch_obj["thumb_bottom"]).strip()
                if ch_obj.get("thumb_stamp"):
                    thumb_stamp = str(ch_obj["thumb_stamp"]).strip()
                if ch_obj.get("thumb_sub"):
                    thumb_sub = str(ch_obj["thumb_sub"]).strip()
            if ch_num == 6 and ch_obj.get("debate_question"):
                debate_q = str(ch_obj["debate_question"]).strip()
            time.sleep(4.5)
        else:
            all_beats.extend(_fallback_chapter(premise, ch_num, ch_title))

    total_words = sum(len(b["text"].split()) for b in all_beats)
    print(f"[MOVIE-DIR] COMPLETE '{movie_title}' | beats={len(all_beats)} | words={total_words} (~{total_words/152:.1f} min)", flush=True)

    return {
        "episode_id": saga_id,
        "is_longform": True,
        "title": movie_title[:84],
        "hook": all_beats[0]["text"] if all_beats else premise,
        "premise": premise,
        "bgm_style": random.choice(["pizzicato", "upbeat", "sneak"]),
        "thumb_top": thumb_top,
        "thumb_bottom": thumb_bottom,
        "thumb_stamp": thumb_stamp,
        "thumb_sub": thumb_sub,
        "debate_question": debate_q,
        "hashtags": ["#blockville", "#3danimation", "#animatedstory", "#comedy", "#funny"],
        "beats": all_beats,
    }


def _empire_v30_boost() -> str:
    try:
        from empire_brain_core import get_brain_prompt_boost
        return get_brain_prompt_boost()
    except Exception:
        return ""
