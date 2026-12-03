#!/usr/bin/env python3
"""BLOCKVILLE 3D AUTOPILOT — blockville_variety.py

Twenty voice packs + twenty montage templates, dealt out like a shuffled deck so
the channel never repeats the same sound-and-cut combination twice in a row.

* **A voice pack** is a complete cast (milo, chad, mayor, …) — every character
  keeps its own personality inside an episode, but the *episode* gets a different
  narrator colouring from the previous one.
* **A montage template** rewrites the shot rhythm of the beats the renderer
  already understands (`camera`, `vfx`, `badge`, `gap_after`, `sfx`), so it
  changes the edit without touching the renderer.

Dealing is a **bag**: all 20 packs are used once before any repeats, and a fresh
bag never starts with the pack that just played. The assignment for an episode is
remembered in `state/blockville_variety.json`, so a retry of the same episode
keeps its voice and its edit instead of re-rolling them.
"""
from __future__ import annotations

import json
import os
import random
import re
from copy import deepcopy
from pathlib import Path

STATE_ENV = "BLOCKVILLE_VARIETY_STATE"
STATE_DEFAULT = "state/blockville_variety.json"

CAST = ("milo", "chad", "mayor", "officer", "ceo", "gizmo", "karen", "grandma")

# --------------------------------------------------------------------------- #
# 20 voice packs (edge-tts neural voices; rate/pitch keep the acting readable)
# --------------------------------------------------------------------------- #
VOICE_PACKS: list[dict] = [
    {"id": "vp01_bright_us", "name": "Bright US",
     "cast": {"milo": ("en-US-AndrewNeural", "+12%", "+2Hz"), "chad": ("en-US-EricNeural", "+11%", "-1Hz"),
              "mayor": ("en-US-ChristopherNeural", "+6%", "-6Hz"), "officer": ("en-US-ChristopherNeural", "+8%", "-4Hz"),
              "ceo": ("en-US-BrianNeural", "+7%", "-3Hz"), "gizmo": ("en-US-GuyNeural", "+13%", "+4Hz"),
              "karen": ("en-US-AvaNeural", "+11%", "+3Hz"), "grandma": ("en-US-EmmaNeural", "+7%", "-2Hz")}},
    {"id": "vp02_warm_us", "name": "Warm US",
     "cast": {"milo": ("en-US-BrianNeural", "+9%", "+1Hz"), "chad": ("en-US-GuyNeural", "+10%", "-2Hz"),
              "mayor": ("en-US-EricNeural", "+4%", "-7Hz"), "officer": ("en-US-AndrewNeural", "+7%", "-5Hz"),
              "ceo": ("en-US-ChristopherNeural", "+5%", "-3Hz"), "gizmo": ("en-US-EricNeural", "+14%", "+5Hz"),
              "karen": ("en-US-EmmaNeural", "+10%", "+2Hz"), "grandma": ("en-US-AvaNeural", "+5%", "-1Hz")}},
    {"id": "vp03_crisp_us", "name": "Crisp US",
     "cast": {"milo": ("en-US-GuyNeural", "+13%", "+3Hz"), "chad": ("en-US-AndrewNeural", "+12%", "+0Hz"),
              "mayor": ("en-US-BrianNeural", "+5%", "-8Hz"), "officer": ("en-US-EricNeural", "+9%", "-3Hz"),
              "ceo": ("en-US-ChristopherNeural", "+6%", "-4Hz"), "gizmo": ("en-US-AndrewNeural", "+15%", "+6Hz"),
              "karen": ("en-US-AvaNeural", "+12%", "+4Hz"), "grandma": ("en-US-EmmaNeural", "+6%", "-3Hz")}},
    {"id": "vp04_gb_news", "name": "British News",
     "cast": {"milo": ("en-GB-RyanNeural", "+11%", "+2Hz"), "chad": ("en-GB-ThomasNeural", "+10%", "-1Hz"),
              "mayor": ("en-GB-RyanNeural", "+5%", "-6Hz"), "officer": ("en-GB-ThomasNeural", "+8%", "-4Hz"),
              "ceo": ("en-GB-RyanNeural", "+6%", "-3Hz"), "gizmo": ("en-GB-ThomasNeural", "+13%", "+4Hz"),
              "karen": ("en-GB-SoniaNeural", "+11%", "+3Hz"), "grandma": ("en-GB-LibbyNeural", "+6%", "-2Hz")}},
    {"id": "vp05_gb_stage", "name": "British Stage",
     "cast": {"milo": ("en-GB-ThomasNeural", "+12%", "+3Hz"), "chad": ("en-GB-RyanNeural", "+11%", "+0Hz"),
              "mayor": ("en-GB-ThomasNeural", "+4%", "-7Hz"), "officer": ("en-GB-RyanNeural", "+7%", "-5Hz"),
              "ceo": ("en-GB-RyanNeural", "+5%", "-4Hz"), "gizmo": ("en-GB-ThomasNeural", "+14%", "+5Hz"),
              "karen": ("en-GB-LibbyNeural", "+10%", "+2Hz"), "grandma": ("en-GB-SoniaNeural", "+5%", "-1Hz")}},
    {"id": "vp06_au_lift", "name": "Australian Lift",
     "cast": {"milo": ("en-AU-WilliamNeural", "+12%", "+2Hz"), "chad": ("en-AU-WilliamNeural", "+14%", "-1Hz"),
              "mayor": ("en-AU-WilliamNeural", "+4%", "-7Hz"), "officer": ("en-AU-WilliamNeural", "+8%", "-4Hz"),
              "ceo": ("en-AU-WilliamNeural", "+6%", "-3Hz"), "gizmo": ("en-AU-WilliamNeural", "+15%", "+5Hz"),
              "karen": ("en-AU-NatashaNeural", "+11%", "+3Hz"), "grandma": ("en-AU-NatashaNeural", "+6%", "-2Hz")}},
    {"id": "vp07_ca_friendly", "name": "Canadian Friendly",
     "cast": {"milo": ("en-CA-LiamNeural", "+11%", "+2Hz"), "chad": ("en-CA-LiamNeural", "+13%", "-1Hz"),
              "mayor": ("en-CA-LiamNeural", "+5%", "-6Hz"), "officer": ("en-CA-LiamNeural", "+8%", "-4Hz"),
              "ceo": ("en-CA-LiamNeural", "+6%", "-3Hz"), "gizmo": ("en-CA-LiamNeural", "+14%", "+4Hz"),
              "karen": ("en-CA-ClaraNeural", "+11%", "+3Hz"), "grandma": ("en-CA-ClaraNeural", "+6%", "-2Hz")}},
    {"id": "vp08_ie_lilt", "name": "Irish Lilt",
     "cast": {"milo": ("en-IE-ConnorNeural", "+12%", "+2Hz"), "chad": ("en-IE-ConnorNeural", "+13%", "+0Hz"),
              "mayor": ("en-IE-ConnorNeural", "+5%", "-6Hz"), "officer": ("en-IE-ConnorNeural", "+8%", "-4Hz"),
              "ceo": ("en-IE-ConnorNeural", "+6%", "-3Hz"), "gizmo": ("en-IE-ConnorNeural", "+14%", "+4Hz"),
              "karen": ("en-IE-EmilyNeural", "+11%", "+3Hz"), "grandma": ("en-IE-EmilyNeural", "+6%", "-2Hz")}},
    {"id": "vp09_us_deep", "name": "Deep US",
     "cast": {"milo": ("en-US-ChristopherNeural", "+10%", "+1Hz"), "chad": ("en-US-BrianNeural", "+9%", "-2Hz"),
              "mayor": ("en-US-GuyNeural", "+3%", "-8Hz"), "officer": ("en-US-AndrewNeural", "+6%", "-6Hz"),
              "ceo": ("en-US-EricNeural", "+4%", "-5Hz"), "gizmo": ("en-US-AndrewNeural", "+15%", "+6Hz"),
              "karen": ("en-US-EmmaNeural", "+10%", "+1Hz"), "grandma": ("en-US-AvaNeural", "+4%", "-3Hz")}},
    {"id": "vp10_us_rapid", "name": "Rapid US",
     "cast": {"milo": ("en-US-EricNeural", "+16%", "+3Hz"), "chad": ("en-US-GuyNeural", "+15%", "+0Hz"),
              "mayor": ("en-US-BrianNeural", "+9%", "-6Hz"), "officer": ("en-US-ChristopherNeural", "+11%", "-4Hz"),
              "ceo": ("en-US-AndrewNeural", "+10%", "-3Hz"), "gizmo": ("en-US-EricNeural", "+18%", "+6Hz"),
              "karen": ("en-US-AvaNeural", "+15%", "+4Hz"), "grandma": ("en-US-EmmaNeural", "+10%", "-1Hz")}},
    {"id": "vp11_us_slow", "name": "Slow Burn US",
     "cast": {"milo": ("en-US-AndrewNeural", "+4%", "+1Hz"), "chad": ("en-US-BrianNeural", "+5%", "-2Hz"),
              "mayor": ("en-US-ChristopherNeural", "+1%", "-8Hz"), "officer": ("en-US-EricNeural", "+3%", "-6Hz"),
              "ceo": ("en-US-GuyNeural", "+2%", "-5Hz"), "gizmo": ("en-US-BrianNeural", "+9%", "+5Hz"),
              "karen": ("en-US-EmmaNeural", "+5%", "+1Hz"), "grandma": ("en-US-AvaNeural", "+2%", "-3Hz")}},
    {"id": "vp12_us_female_lead", "name": "US Female Lead",
     "cast": {"milo": ("en-US-AvaNeural", "+12%", "+3Hz"), "chad": ("en-US-EmmaNeural", "+11%", "+0Hz"),
              "mayor": ("en-US-AvaNeural", "+5%", "-6Hz"), "officer": ("en-US-EmmaNeural", "+8%", "-4Hz"),
              "ceo": ("en-US-AvaNeural", "+6%", "-3Hz"), "gizmo": ("en-US-EmmaNeural", "+14%", "+5Hz"),
              "karen": ("en-US-AvaNeural", "+13%", "+1Hz"), "grandma": ("en-US-EmmaNeural", "+6%", "-2Hz")}},
    {"id": "vp13_us_male_lead", "name": "US Male Lead",
     "cast": {"milo": ("en-US-EricNeural", "+12%", "+2Hz"), "chad": ("en-US-AndrewNeural", "+12%", "-1Hz"),
              "mayor": ("en-US-GuyNeural", "+5%", "-6Hz"), "officer": ("en-US-BrianNeural", "+8%", "-4Hz"),
              "ceo": ("en-US-ChristopherNeural", "+6%", "-3Hz"), "gizmo": ("en-US-GuyNeural", "+14%", "+4Hz"),
              "karen": ("en-US-EmmaNeural", "+11%", "+3Hz"), "grandma": ("en-US-AvaNeural", "+6%", "-2Hz")}},
    {"id": "vp14_us_mixed_a", "name": "Mixed Cast A",
     "cast": {"milo": ("en-US-BrianNeural", "+12%", "+2Hz"), "chad": ("en-US-EmmaNeural", "+11%", "-1Hz"),
              "mayor": ("en-US-AndrewNeural", "+5%", "-6Hz"), "officer": ("en-US-AvaNeural", "+8%", "-2Hz"),
              "ceo": ("en-US-GuyNeural", "+6%", "-3Hz"), "gizmo": ("en-US-EricNeural", "+14%", "+4Hz"),
              "karen": ("en-US-AvaNeural", "+11%", "+3Hz"), "grandma": ("en-US-EmmaNeural", "+6%", "-2Hz")}},
    {"id": "vp15_us_mixed_b", "name": "Mixed Cast B",
     "cast": {"milo": ("en-US-GuyNeural", "+11%", "+3Hz"), "chad": ("en-US-BrianNeural", "+12%", "+0Hz"),
              "mayor": ("en-US-EmmaNeural", "+5%", "-5Hz"), "officer": ("en-US-ChristopherNeural", "+9%", "-4Hz"),
              "ceo": ("en-US-AvaNeural", "+6%", "-2Hz"), "gizmo": ("en-US-AndrewNeural", "+14%", "+5Hz"),
              "karen": ("en-US-EmmaNeural", "+12%", "+2Hz"), "grandma": ("en-US-AvaNeural", "+7%", "-1Hz")}},
    {"id": "vp16_us_deadpan", "name": "Deadpan US",
     "cast": {"milo": ("en-US-ChristopherNeural", "+8%", "+0Hz"), "chad": ("en-US-BrianNeural", "+7%", "-1Hz"),
              "mayor": ("en-US-AndrewNeural", "+2%", "-5Hz"), "officer": ("en-US-GuyNeural", "+5%", "-3Hz"),
              "ceo": ("en-US-EricNeural", "+3%", "-4Hz"), "gizmo": ("en-US-ChristopherNeural", "+11%", "+4Hz"),
              "karen": ("en-US-AvaNeural", "+8%", "+2Hz"), "grandma": ("en-US-EmmaNeural", "+3%", "-2Hz")}},
    {"id": "vp17_us_theatrical", "name": "Theatrical US",
     "cast": {"milo": ("en-US-GuyNeural", "+15%", "+4Hz"), "chad": ("en-US-EricNeural", "+14%", "+1Hz"),
              "mayor": ("en-US-ChristopherNeural", "+8%", "-9Hz"), "officer": ("en-US-BrianNeural", "+11%", "-5Hz"),
              "ceo": ("en-US-AndrewNeural", "+9%", "-4Hz"), "gizmo": ("en-US-EricNeural", "+17%", "+7Hz"),
              "karen": ("en-US-AvaNeural", "+14%", "+5Hz"), "grandma": ("en-US-EmmaNeural", "+9%", "-1Hz")}},
    {"id": "vp18_us_anchor", "name": "News Anchor US",
     "cast": {"milo": ("en-US-AndrewNeural", "+14%", "+2Hz"), "chad": ("en-US-EricNeural", "+13%", "-1Hz"),
              "mayor": ("en-US-BrianNeural", "+7%", "-6Hz"), "officer": ("en-US-ChristopherNeural", "+10%", "-4Hz"),
              "ceo": ("en-US-GuyNeural", "+8%", "-3Hz"), "gizmo": ("en-US-AndrewNeural", "+16%", "+4Hz"),
              "karen": ("en-US-EmmaNeural", "+13%", "+3Hz"), "grandma": ("en-US-AvaNeural", "+8%", "-2Hz")}},
    {"id": "vp19_us_hype", "name": "Hype US",
     "cast": {"milo": ("en-US-EricNeural", "+18%", "+4Hz"), "chad": ("en-US-GuyNeural", "+17%", "+1Hz"),
              "mayor": ("en-US-BrianNeural", "+11%", "-6Hz"), "officer": ("en-US-ChristopherNeural", "+13%", "-3Hz"),
              "ceo": ("en-US-AndrewNeural", "+12%", "-2Hz"), "gizmo": ("en-US-GuyNeural", "+20%", "+7Hz"),
              "karen": ("en-US-AvaNeural", "+17%", "+5Hz"), "grandma": ("en-US-EmmaNeural", "+11%", "+0Hz")}},
    {"id": "vp20_us_calm", "name": "Calm US",
     "cast": {"milo": ("en-US-BrianNeural", "+6%", "+1Hz"), "chad": ("en-US-AndrewNeural", "+7%", "-1Hz"),
              "mayor": ("en-US-EricNeural", "+3%", "-5Hz"), "officer": ("en-US-GuyNeural", "+5%", "-3Hz"),
              "ceo": ("en-US-ChristopherNeural", "+4%", "-4Hz"), "gizmo": ("en-US-BrianNeural", "+10%", "+3Hz"),
              "karen": ("en-US-EmmaNeural", "+7%", "+1Hz"), "grandma": ("en-US-AvaNeural", "+4%", "-2Hz")}},
]

# --------------------------------------------------------------------------- #
# 20 montage templates — each rewrites the shot rhythm of the beats
# --------------------------------------------------------------------------- #
EDIT_TEMPLATES: list[dict] = [
    {"id": "mt01_snap", "name": "Snap Cuts", "cameras": ["medium", "closeup", "two_shot", "closeup"],
     "gap_scale": 0.85, "vfx_accents": ["comic_pow"], "badge_style": "shout", "open_flash": True},
    {"id": "mt02_steady", "name": "Steady Doc", "cameras": ["wide", "medium", "two_shot", "medium"],
     "gap_scale": 1.05, "vfx_accents": ["none"], "badge_style": "pill", "open_flash": False},
    {"id": "mt03_zoom", "name": "Zoom Punch", "cameras": ["closeup", "dramatic_zoom", "closeup", "medium"],
     "gap_scale": 0.9, "vfx_accents": ["red_alert"], "badge_style": "shout", "open_flash": True},
    {"id": "mt04_slow", "name": "Slow Burn", "cameras": ["wide", "wide", "medium", "closeup"],
     "gap_scale": 1.15, "vfx_accents": ["none"], "badge_style": "pill", "open_flash": False},
    {"id": "mt05_money", "name": "Cash Rain", "cameras": ["medium", "closeup", "low_hero", "closeup"],
     "gap_scale": 0.92, "vfx_accents": ["cash_rain"], "badge_style": "shout", "open_flash": True},
    {"id": "mt06_low", "name": "Low Hero", "cameras": ["low_hero", "medium", "low_hero", "two_shot"],
     "gap_scale": 0.95, "vfx_accents": ["laser_glow"], "badge_style": "shout", "open_flash": False},
    {"id": "mt07_pingpong", "name": "Ping Pong", "cameras": ["two_shot", "closeup", "two_shot", "closeup"],
     "gap_scale": 0.88, "vfx_accents": ["comic_pow"], "badge_style": "pill", "open_flash": True},
    {"id": "mt08_wide", "name": "Wide Epic", "cameras": ["wide", "low_hero", "wide", "dramatic_zoom"],
     "gap_scale": 1.0, "vfx_accents": ["gold_rain"], "badge_style": "shout", "open_flash": False},
    {"id": "mt09_rapid", "name": "Rapid Fire", "cameras": ["closeup", "medium", "closeup", "two_shot", "closeup"],
     "gap_scale": 0.75, "vfx_accents": ["red_alert", "comic_pow"], "badge_style": "shout", "open_flash": True},
    {"id": "mt10_drama", "name": "Drama Build", "cameras": ["dramatic_zoom", "closeup", "dramatic_zoom", "wide"],
     "gap_scale": 1.1, "vfx_accents": ["red_alert"], "badge_style": "shout", "open_flash": False},
    {"id": "mt11_chill", "name": "Chill", "cameras": ["medium", "two_shot", "wide", "two_shot"],
     "gap_scale": 1.2, "vfx_accents": ["none"], "badge_style": "pill", "open_flash": False},
    {"id": "mt12_court", "name": "Courtroom", "cameras": ["two_shot", "medium", "closeup", "two_shot"],
     "gap_scale": 1.0, "vfx_accents": ["comic_pow"], "badge_style": "pill", "open_flash": False},
    {"id": "mt13_giant", "name": "Giant Gag", "cameras": ["closeup", "closeup", "medium", "closeup"],
     "gap_scale": 0.82, "vfx_accents": ["giant_head"], "badge_style": "shout", "open_flash": True},
    {"id": "mt14_lab", "name": "Lab Chaos", "cameras": ["medium", "closeup", "low_hero", "closeup"],
     "gap_scale": 0.9, "vfx_accents": ["laser_glow", "comic_pow"], "badge_style": "shout", "open_flash": True},
    {"id": "mt15_vault", "name": "Vault Heist", "cameras": ["two_shot", "low_hero", "closeup", "wide"],
     "gap_scale": 0.95, "vfx_accents": ["gold_rain"], "badge_style": "pill", "open_flash": False},
    {"id": "mt16_street", "name": "Street Level", "cameras": ["medium", "wide", "medium", "closeup"],
     "gap_scale": 1.0, "vfx_accents": ["none"], "badge_style": "pill", "open_flash": False},
    {"id": "mt17_storm", "name": "Storm Cut", "cameras": ["wide", "dramatic_zoom", "closeup", "wide"],
     "gap_scale": 0.8, "vfx_accents": ["red_alert", "laser_glow"], "badge_style": "shout", "open_flash": True},
    {"id": "mt18_comedy", "name": "Comedy Beat", "cameras": ["two_shot", "two_shot", "closeup", "medium"],
     "gap_scale": 0.98, "vfx_accents": ["comic_pow"], "badge_style": "shout", "open_flash": False},
    {"id": "mt19_epic", "name": "Epic Finale", "cameras": ["low_hero", "wide", "dramatic_zoom", "low_hero"],
     "gap_scale": 1.08, "vfx_accents": ["gold_rain", "cash_rain"], "badge_style": "shout", "open_flash": True},
    {"id": "mt20_minimal", "name": "Minimal", "cameras": ["medium"],
     "gap_scale": 1.12, "vfx_accents": ["none"], "badge_style": "pill", "open_flash": False},
]

VOICE_BY_ID = {pack["id"]: pack for pack in VOICE_PACKS}
TEMPLATE_BY_ID = {tpl["id"]: tpl for tpl in EDIT_TEMPLATES}


def state_path() -> Path:
    return Path(os.environ.get(STATE_ENV) or STATE_DEFAULT)


def load_state() -> dict:
    try:
        data = json.loads(state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    data.setdefault("assignments", {})
    data.setdefault("voice_bag", [])
    data.setdefault("template_bag", [])
    data.setdefault("last_voice", "")
    data.setdefault("last_template", "")
    return data


def save_state(state: dict) -> None:
    path = state_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    except OSError:
        pass  # a read-only checkout must never block a publication


def _draw(state: dict, bag_key: str, ids: list[str], last_key: str, rng: random.Random) -> str:
    """Shuffled-deck draw: no repeat until the whole deck is used."""
    bag = [item for item in state.get(bag_key, []) if item in ids]
    if not bag:
        bag = list(ids)
        rng.shuffle(bag)
        # never continue with the same pack that just played
        if len(bag) > 1 and state.get(last_key) and bag[-1] == state[last_key]:
            bag[0], bag[-1] = bag[-1], bag[0]
    picked = bag.pop()
    state[bag_key] = bag
    state[last_key] = picked
    return picked


def assign(key: str, rng: random.Random | None = None) -> dict:
    """Voice pack + montage template for one episode, stable across retries."""
    rng = rng or random.Random()
    state = load_state()
    existing = state["assignments"].get(key)
    if isinstance(existing, dict) and existing.get("voice") in VOICE_BY_ID and existing.get("template") in TEMPLATE_BY_ID:
        return existing
    voice_id = _draw(state, "voice_bag", [p["id"] for p in VOICE_PACKS], "last_voice", rng)
    template_id = _draw(state, "template_bag", [t["id"] for t in EDIT_TEMPLATES], "last_template", rng)
    assignment = {
        "episode_key": key,
        "voice": voice_id,
        "voice_name": VOICE_BY_ID[voice_id]["name"],
        "template": template_id,
        "template_name": TEMPLATE_BY_ID[template_id]["name"],
    }
    state["assignments"][key] = assignment
    save_state(state)
    return assignment


PITCH_RE = re.compile(r"^[+-]\d+Hz$")


def normalise_pitch(pitch: str) -> str:
    """edge-tts accepts only ``^[+-]\d+Hz$``.

    A bare "0Hz" — which shipped once — makes every TTS call raise
    ``ValueError: Invalid pitch '0Hz'`` and the whole publication dies minutes
    into the render. Anything that is not already valid gets a sign.
    """
    text = str(pitch or "").strip()
    if PITCH_RE.match(text):
        return text
    digits = re.sub(r"[^0-9-]", "", text)
    if digits in {"", "-"}:
        return "+0Hz"
    return f"+{digits}Hz" if not digits.startswith("-") else f"{digits}Hz"


def voice_cast(pack_id: str) -> dict:
    pack = VOICE_BY_ID.get(pack_id)
    if not pack:
        return {}
    return {
        speaker: (voice, rate, normalise_pitch(pitch))
        for speaker, (voice, rate, pitch) in pack["cast"].items()
    }


def apply_template(beats: list[dict], template: dict) -> list[dict]:
    """Rewrite the shot rhythm of a copy of the beats (never mutates the input)."""
    if not template:
        return [deepcopy(b) for b in beats]
    cameras = list(template.get("cameras") or ["medium"])
    accents = list(template.get("vfx_accents") or ["none"])
    gap_scale = float(template.get("gap_scale", 1.0))
    badge_style = str(template.get("badge_style") or "")

    out: list[dict] = []
    for i, beat in enumerate(beats):
        b = deepcopy(beat)
        b["camera"] = cameras[i % len(cameras)]
        b["gap_after"] = round(max(0.05, float(b.get("gap_after", 0.13)) * gap_scale), 3)
        # Accents land on every other beat only: painting every empty beat the
        # same effect reads as "no editing", which is the opposite of the goal.
        accent = accents[(i // 2) % len(accents)] if accents else "none"
        if i % 2 == 0 and accent and accent != "none" and (b.get("vfx") in (None, "", "none")):
            b["vfx"] = accent
        badge = b.get("badge")
        if badge_style and isinstance(badge, dict):
            b["badge"] = {**badge, "style": badge_style}
        out.append(b)

    if template.get("open_flash") and out:
        first = out[0]
        if first.get("vfx") in (None, "", "none"):
            first["vfx"] = accents[0] if accents and accents[0] != "none" else "comic_pow"
    return out
