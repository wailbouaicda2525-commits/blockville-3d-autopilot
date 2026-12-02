import json
import os
import random
import re
import urllib.request
import urllib.error

VALID_LOCATIONS = {
    "suburb_street",
    "high_school",
    "mega_mart",
    "courtroom",
    "town_jail",
    "gizmo_lab",
    "bank_vault",
    "downtown_square",
    "sky_pow",
}

VALID_CHARS = {"milo", "chad", "mayor", "officer", "grandma", "karen", "gizmo", "ceo"}

VALID_ANIMS = {
    "idle", "walk", "run", "jump_cheer", "panic_flail", "angry_shake",
    "sad_facepalm", "sit_box", "point_smirk", "throw_cash", "court_slam", "victory_dance",
}

VALID_EXPRS = {
    "happy", "happy_wink", "shocked", "angry", "sad_closed", "stern", "cool_shades", "smirk",
}

VALID_CAMERAS = {"medium", "closeup", "two_shot", "wide", "low_hero", "dramatic_zoom"}

VALID_VFX = {"none", "cash_rain", "gold_rain", "red_alert", "giant_head", "comic_pow", "laser_glow"}

VALID_SFX = {
    "pop", "sad_pop", "bounce", "chaching", "whoosh", "vine_boom",
    "fail", "comic_pow", "ring", "ding", "riser", "cheer", "siren", "gavel",
}

# 45+ Original American "In Blockville..." Absurd Law Premise Seeds (feeds AI Infinite Generator!)
PREMISE_SEEDS = [
    ("credit_score_head", "In Blockville, your credit score floats in giant glowing numbers above your head — and mine just dropped to NEGATIVE ONE MILLION"),
    ("fifty_words_day", "In Blockville, you only get 50 words per day — and I accidentally wasted 49 of them yelling at a scam robocall"),
    ("lie_giant_head", "In Blockville, every lie makes your head grow two inches wider — and Mayor Sterling just got wedged inside City Hall"),
    ("tipping_500_law", "In Blockville, tipping less than 500 percent is a federal felony — until the whole county jail went on strike"),
    ("swap_bank_bump", "In Blockville, you instantly swap bank accounts with whoever you bump shoulders with — and I just tripped into a billionaire"),
    ("breathing_tax", "In Blockville, Mayor Sterling passed a law charging one dollar per breath — until Professor Gizmo found an insane loophole"),
    ("slow_walk_fine", "In Blockville, walking slower than five miles an hour costs a hundred dollars a second — so Grandma bought a rocket scooter"),
    ("alarm_snooze_tax", "In Blockville, every time you hit snooze on your alarm, your rent doubles — and Chad just owed nine million dollars"),
    ("free_shopping_60s", "In Blockville, once a year Mega-Mart turns off all prices for sixty seconds — except Karen locked every shopping cart"),
    ("truth_serum_water", "In Blockville, someone dumped truth serum into the town fountain — and the Mayor confessed on live TV"),
    ("compliment_currency", "In Blockville, money doesn't exist — you buy groceries by giving strangers savage compliments"),
    ("sleep_illegal", "In Blockville, falling asleep before midnight gets you locked in county jail — until the cops passed out first"),
    ("gravity_tax", "In Blockville, gravity only works if you pay your monthly HOA bill — and my neighbor forgot to pay"),
    ("reverse_prices", "In Blockville, one random day every price flips backwards — a mansion costs two dollars and a burger costs a million"),
    ("quiet_town_fine", "In Blockville, making any sound louder than a whisper costs five thousand dollars — and I had the loudest sneeze in history"),
    ("height_equals_rank", "In Blockville, your paycheck depends on your height — until Professor Gizmo invented extendable spring sneakers"),
    ("homework_illegal", "In Blockville, doing homework makes you the town criminal — and straight-A students run the underground vault"),
    ("emoji_emotions", "In Blockville, whatever emotion you feel explodes as giant floating symbols above your head — and I bumped into my crush"),
    ("no_blinking_contest", "In Blockville, whoever blinks first pays everyone's rent for the entire year — and Karen brought industrial tape"),
    ("rent_by_steps", "In Blockville, your rent equals how many steps you walked today — so everyone started rolling to work in shopping carts"),
    ("wifi_oxygen", "In Blockville, Wi-Fi bars control how fast you can move — and my house only had one single bar"),
    ("boss_swap_day", "In Blockville, every Friday the richest billionaire switches lives with the brokest kid in town"),
    ("bad_hair_jail", "In Blockville, waking up with bedhead sends you straight to courtroom trial — and my alarm failed"),
    ("sarcasm_meter", "In Blockville, a giant alarm sounds whenever someone is sarcastic — and High School exploded in five seconds"),
    ("free_money_button", "In Blockville, there is one giant red button in Downtown Square that prints ten thousand dollars every press — with one crazy catch"),
]

# Full Handcrafted Master Episodes (100% Original Blockville IP — used as instant ready-to-render vault + fallback!)
HANDCRAFTED_VAULT = [
    {
        "episode_id": "bv_credit_score_001",
        "title": "In Blockville, Your Credit Score Floats Over Your Head...",
        "hook": "In Blockville, your credit score floats above your head — and mine just hit NEGATIVE ONE MILLION.",
        "bgm_style": "pizzicato",
        "debate_question": "Would you survive in Blockville with Milo's loophole? Comment TEAM MILO or TEAM MAYOR!",
        "hashtags": ["#blockville", "#3danimation", "#storytime", "#funny", "#fyp", "#usa", "#comedy"],
        "beats": [
            {
                "id": "b01", "location": "suburb_street", "camera": "medium", "speaker": "milo",
                "text": "In Blockville, your exact credit score floats above your head in giant glowing numbers.",
                "chars": [
                    {"id": "chad", "slot": "center", "anim": "walk", "expr": "cool_shades", "float_tag": "850"},
                ],
                "vfx": "none", "badge": {"text": "SCORE: 850", "color": "#22C55E", "style": "pill", "start_rel": 1.6, "end_rel": 4.0},
                "sfx": [("whoosh", 0.0), ("ding", 1.7)], "gap_after": 0.12,
            },
            {
                "id": "b02", "location": "mega_mart", "camera": "two_shot", "speaker": "milo",
                "text": "If your score is over eight hundred, Mega-Mart hands you groceries for free. Everyone treats you like royalty.",
                "chars": [
                    {"id": "chad", "slot": "left", "anim": "jump_cheer", "expr": "happy_wink", "float_tag": "850"},
                    {"id": "ceo", "slot": "right", "anim": "point_smirk", "expr": "cool_shades", "float_tag": "999"},
                ],
                "vfx": "cash_rain", "badge": {"text": "VIP FREE!", "color": "#FFE01B", "style": "shout", "start_rel": 1.4, "end_rel": 3.8},
                "sfx": [("chaching", 1.5), ("pop", 2.4)], "gap_after": 0.12,
            },
            {
                "id": "b03", "location": "suburb_street", "camera": "closeup", "speaker": "milo",
                "text": "Then there is me. Yesterday I returned a library book two minutes late, and my score crashed to NEGATIVE ONE MILLION!",
                "chars": [
                    {"id": "milo", "slot": "center", "anim": "angry_shake", "expr": "shocked", "float_tag": "-1,000,000"},
                ],
                "vfx": "red_alert", "badge": {"text": "-1,000,000!", "color": "#FF2E54", "style": "shout", "start_rel": 3.3, "end_rel": 5.8},
                "sfx": [("vine_boom", 3.3), ("fail", 4.0)], "gap_after": 0.14,
            },
            {
                "id": "b04", "location": "mega_mart", "camera": "two_shot", "speaker": "karen",
                "text": "Excuse me, Milo! With a negative score, one bottle of water costs you fifty thousand dollars. Out of my aisle!",
                "chars": [
                    {"id": "karen", "slot": "right", "anim": "angry_shake", "expr": "angry", "float_tag": "820"},
                    {"id": "milo", "slot": "left", "anim": "sad_facepalm", "expr": "sad_closed", "float_tag": "-1,000,000"},
                ],
                "vfx": "none", "badge": {"text": "$50,000 WATER!", "color": "#FF5252", "style": "shout", "start_rel": 2.4, "end_rel": 5.2},
                "sfx": [("pop", 0.2), ("sad_pop", 3.1)], "gap_after": 0.14,
            },
            {
                "id": "b05", "location": "courtroom", "camera": "two_shot", "speaker": "mayor",
                "text": "Order in Blockville! Mayor Sterling declares Milo officially banned from buying snacks, sneakers, or even air!",
                "chars": [
                    {"id": "mayor", "slot": "center", "anim": "court_slam", "expr": "smirk", "float_tag": "950"},
                    {"id": "officer", "slot": "right", "anim": "idle", "expr": "stern", "float_tag": "790"},
                    {"id": "milo", "slot": "left", "anim": "panic_flail", "expr": "shocked", "float_tag": "-1,000,000"},
                ],
                "vfx": "none", "badge": {"text": "BANNED!", "color": "#FF3B5C", "style": "shout", "start_rel": 2.0, "end_rel": 4.8},
                "sfx": [("gavel", 0.3), ("gavel", 2.1), ("vine_boom", 2.3)], "gap_after": 0.14,
            },
            {
                "id": "b06", "location": "sky_pow", "camera": "medium", "speaker": "milo",
                "text": "I was one second from moving into a cardboard box, until I ran straight to Professor Gizmo's garage!",
                "chars": [
                    {"id": "milo", "slot": "center", "anim": "run", "expr": "shocked"},
                ],
                "vfx": "comic_pow", "badge": {"text": "EMERGENCY!", "color": "#FFE600", "style": "shout", "start_rel": 1.2, "end_rel": 3.4},
                "sfx": [("whoosh", 0.0), ("comic_pow", 0.5), ("ring", 1.8)], "gap_after": 0.10,
            },
            {
                "id": "b07", "location": "gizmo_lab", "camera": "two_shot", "speaker": "gizmo",
                "text": "Aha! Milo, you absolute genius by accident! Look at Blockville's ancient town computer — it cannot read negative numbers!",
                "chars": [
                    {"id": "gizmo", "slot": "left", "anim": "point_smirk", "expr": "happy_wink"},
                    {"id": "milo", "slot": "right", "anim": "panic_flail", "expr": "shocked", "float_tag": "-1,000,000"},
                ],
                "vfx": "laser_glow", "badge": {"text": "GLITCH FOUND!", "color": "#00F5D4", "style": "pill", "start_rel": 2.5, "end_rel": 5.4},
                "sfx": [("ding", 0.3), ("ding", 2.6)], "gap_after": 0.12,
            },
            {
                "id": "b08", "location": "gizmo_lab", "camera": "closeup", "speaker": "gizmo",
                "text": "Lose just ONE more point and the system glitches backwards into INFINITE BILLIONAIRE STATUS! Go buy a single gumball right now!",
                "chars": [
                    {"id": "gizmo", "slot": "center", "anim": "jump_cheer", "expr": "happy"},
                ],
                "vfx": "laser_glow", "badge": {"text": "INFINITE SCORE!", "color": "#22C55E", "style": "shout", "start_rel": 2.0, "end_rel": 5.2},
                "sfx": [("riser", 1.5), ("chaching", 3.2)], "gap_after": 0.14,
            },
            {
                "id": "b09", "location": "bank_vault", "camera": "wide", "speaker": "milo",
                "text": "Next morning, I walked straight into Blockville Central Bank and asked for a one-dollar loan. My score dropped one single point!",
                "chars": [
                    {"id": "milo", "slot": "center", "anim": "walk", "expr": "smirk", "float_tag": "-1,000,001"},
                    {"id": "officer", "slot": "left", "anim": "idle", "expr": "shocked"},
                    {"id": "ceo", "slot": "right", "anim": "idle", "expr": "shocked"},
                ],
                "vfx": "red_alert", "badge": {"text": "OVERFLOW!!", "color": "#FFE01B", "style": "shout", "start_rel": 3.4, "end_rel": 5.4},
                "sfx": [("whoosh", 0.0), ("siren", 3.3), ("vine_boom", 4.1)], "gap_after": 0.14,
            },
            {
                "id": "b10", "location": "bank_vault", "camera": "low_hero", "speaker": "milo",
                "text": "BOOM! The entire town server exploded! My floating number flipped to NINE BILLION — and the gold vault swung wide open!",
                "chars": [
                    {"id": "milo", "slot": "center", "anim": "jump_cheer", "expr": "cool_shades", "float_tag": "9,999,999"},
                    {"id": "grandma", "slot": "left", "anim": "throw_cash", "expr": "happy_wink"},
                    {"id": "chad", "slot": "right", "anim": "jump_cheer", "expr": "shocked"},
                ],
                "vfx": "gold_rain", "badge": {"text": "SCORE: 9,999,999", "color": "#FFE01B", "style": "pill", "start_rel": 1.6, "end_rel": 5.4},
                "sfx": [("comic_pow", 0.1), ("chaching", 1.8), ("cheer", 2.5)], "gap_after": 0.14,
            },
            {
                "id": "b11", "location": "town_jail", "camera": "medium", "speaker": "mayor",
                "text": "Wait, how did Milo just buy City Hall?! Officer Brick, why am I the one locked inside county jail right now?!",
                "chars": [
                    {"id": "mayor", "slot": "center", "anim": "panic_flail", "expr": "angry", "float_tag": "000"},
                    {"id": "officer", "slot": "right", "anim": "point_smirk", "expr": "happy"},
                ],
                "vfx": "none", "badge": {"text": "KARMA!", "color": "#FF6B35", "style": "shout", "start_rel": 2.4, "end_rel": 4.8},
                "sfx": [("fail", 2.5), ("pop", 3.8)], "gap_after": 0.14,
            },
            {
                "id": "b12", "location": "downtown_square", "camera": "low_hero", "speaker": "milo",
                "text": "Now I own Mega-Mart, free snacks for the whole town, and zero late fees forever! Who won — Team Milo or Team Mayor? Comment below!",
                "chars": [
                    {"id": "milo", "slot": "center", "anim": "victory_dance", "expr": "cool_shades", "float_tag": "$9,999,999"},
                    {"id": "gizmo", "slot": "left", "anim": "jump_cheer", "expr": "happy_wink"},
                    {"id": "grandma", "slot": "right", "anim": "throw_cash", "expr": "happy"},
                ],
                "vfx": "cash_rain", "badge": {"text": "$9,999,999", "color": "#FFE01B", "style": "pill", "start_rel": 0.5, "end_rel": 6.4},
                "sfx": [("chaching", 0.6), ("cheer", 1.1), ("ding", 4.6)], "gap_after": 0.45,
            },
        ],
    },
    {
        "episode_id": "bv_lie_giant_head_002",
        "title": "In Blockville, Every Lie Makes Your Head Bigger...",
        "hook": "In Blockville, every lie makes your head grow two inches — and the Mayor just blocked the entire sun.",
        "bgm_style": "sneak",
        "debate_question": "How big would YOUR head be in Blockville? Be honest in the comments!",
        "hashtags": ["#blockville", "#3danimation", "#storytime", "#comedy", "#viral", "#fyp"],
        "beats": [
            {
                "id": "b01", "location": "high_school", "camera": "medium", "speaker": "milo",
                "text": "In Blockville, every time you tell a lie, your head instantly inflates like a giant balloon.",
                "chars": [
                    {"id": "chad", "slot": "center", "anim": "walk", "expr": "smirk", "head_scale": 1.65},
                ],
                "vfx": "giant_head", "badge": {"text": "LIE DETECTED!", "color": "#FF3B5C", "style": "shout", "start_rel": 1.8, "end_rel": 4.2},
                "sfx": [("whoosh", 0.0), ("pop", 1.8), ("vine_boom", 2.4)], "gap_after": 0.12,
            },
            {
                "id": "b02", "location": "high_school", "camera": "two_shot", "speaker": "milo",
                "text": "Chad told the teacher his dog ate his homework. Boom — he got wedged sideways in the locker hallway!",
                "chars": [
                    {"id": "chad", "slot": "left", "anim": "panic_flail", "expr": "shocked", "head_scale": 2.0},
                    {"id": "milo", "slot": "right", "anim": "point_smirk", "expr": "happy_wink"},
                ],
                "vfx": "giant_head", "badge": {"text": "STUCK!!", "color": "#FFE01B", "style": "shout", "start_rel": 2.2, "end_rel": 4.8},
                "sfx": [("comic_pow", 2.1), ("fail", 2.8)], "gap_after": 0.14,
            },
            {
                "id": "b03", "location": "suburb_street", "camera": "medium", "speaker": "karen",
                "text": "I never lie! And by the way, I am totally twenty-nine years old — wait, why did my head just crush my mailbox?!",
                "chars": [
                    {"id": "karen", "slot": "center", "anim": "angry_shake", "expr": "angry", "head_scale": 2.1},
                ],
                "vfx": "giant_head", "badge": {"text": "CAP ALERT!", "color": "#FF2E54", "style": "shout", "start_rel": 2.4, "end_rel": 5.2},
                "sfx": [("pop", 2.3), ("vine_boom", 3.1)], "gap_after": 0.14,
            },
            {
                "id": "b04", "location": "downtown_square", "camera": "wide", "speaker": "milo",
                "text": "Then election day arrived. Mayor Sterling stood on stage and promised free pizza, zero taxes, and flying cars for everyone.",
                "chars": [
                    {"id": "mayor", "slot": "center", "anim": "point_smirk", "expr": "smirk", "head_scale": 1.3},
                    {"id": "milo", "slot": "left", "anim": "idle", "expr": "shocked"},
                    {"id": "grandma", "slot": "right", "anim": "idle", "expr": "stern"},
                ],
                "vfx": "none", "badge": {"text": "100% LIES!", "color": "#F59E0B", "style": "pill", "start_rel": 2.0, "end_rel": 5.2},
                "sfx": [("riser", 1.8), ("ding", 3.5)], "gap_after": 0.12,
            },
            {
                "id": "b05", "location": "downtown_square", "camera": "closeup", "speaker": "mayor",
                "text": "Trust me folks, I have never told a single lie in my entire career — UH OH! Why is the whole town suddenly dark?!",
                "chars": [
                    {"id": "mayor", "slot": "center", "anim": "panic_flail", "expr": "shocked", "head_scale": 2.7},
                ],
                "vfx": "giant_head", "badge": {"text": "SOLAR ECLIPSE!", "color": "#FF3B5C", "style": "shout", "start_rel": 2.6, "end_rel": 5.6},
                "sfx": [("vine_boom", 2.5), ("siren", 3.4)], "gap_after": 0.14,
            },
            {
                "id": "b06", "location": "sky_pow", "camera": "medium", "speaker": "milo",
                "text": "His head inflated so huge it literally blocked the sun! Officer Brick called an emergency code red!",
                "chars": [
                    {"id": "milo", "slot": "center", "anim": "run", "expr": "shocked"},
                ],
                "vfx": "comic_pow", "badge": {"text": "CODE RED!", "color": "#FF2E54", "style": "shout", "start_rel": 1.4, "end_rel": 4.2},
                "sfx": [("comic_pow", 0.3), ("siren", 1.8)], "gap_after": 0.12,
            },
            {
                "id": "b07", "location": "gizmo_lab", "camera": "two_shot", "speaker": "gizmo",
                "text": "Brilliant! There is only one cure to shrink a mega-lie head: make him confess every single secret on a megaphone!",
                "chars": [
                    {"id": "gizmo", "slot": "left", "anim": "point_smirk", "expr": "happy_wink"},
                    {"id": "milo", "slot": "right", "anim": "jump_cheer", "expr": "happy"},
                ],
                "vfx": "laser_glow", "badge": {"text": "TRUTH CURE!", "color": "#00E5A0", "style": "pill", "start_rel": 2.2, "end_rel": 5.2},
                "sfx": [("ding", 0.4), ("ding", 2.5)], "gap_after": 0.12,
            },
            {
                "id": "b08", "location": "courtroom", "camera": "two_shot", "speaker": "milo",
                "text": "We dragged Mayor Sterling straight into courtroom live on TV. I handed him the mic and asked where the town budget went.",
                "chars": [
                    {"id": "milo", "slot": "left", "anim": "point_smirk", "expr": "cool_shades"},
                    {"id": "mayor", "slot": "right", "anim": "angry_shake", "expr": "shocked", "head_scale": 2.5},
                    {"id": "officer", "slot": "center", "anim": "idle", "expr": "stern"},
                ],
                "vfx": "none", "badge": {"text": "CONFESS!", "color": "#FFE01B", "style": "shout", "start_rel": 2.0, "end_rel": 5.0},
                "sfx": [("gavel", 0.2), ("whoosh", 1.2)], "gap_after": 0.14,
            },
            {
                "id": "b09", "location": "courtroom", "camera": "closeup", "speaker": "mayor",
                "text": "FINE! I spent two million town dollars on golden bowling shoes and secret donuts! Happy now?!",
                "chars": [
                    {"id": "mayor", "slot": "center", "anim": "sad_facepalm", "expr": "sad_closed", "head_scale": 1.0},
                ],
                "vfx": "cash_rain", "badge": {"text": "EXPOSED!!", "color": "#22C55E", "style": "shout", "start_rel": 2.2, "end_rel": 5.0},
                "sfx": [("pop", 0.3), ("chaching", 2.0), ("cheer", 3.1)], "gap_after": 0.14,
            },
            {
                "id": "b10", "location": "town_jail", "camera": "medium", "speaker": "milo",
                "text": "His head popped right back to normal size — just small enough to fit cleanly inside County Jail cell number four!",
                "chars": [
                    {"id": "mayor", "slot": "center", "anim": "angry_shake", "expr": "angry"},
                    {"id": "officer", "slot": "right", "anim": "point_smirk", "expr": "happy_wink"},
                ],
                "vfx": "none", "badge": {"text": "LOCKED UP!", "color": "#FF6B35", "style": "shout", "start_rel": 2.2, "end_rel": 4.8},
                "sfx": [("fail", 2.4)], "gap_after": 0.14,
            },
            {
                "id": "b11", "location": "downtown_square", "camera": "low_hero", "speaker": "milo",
                "text": "The sun came back out, every citizen got their refund, and I became the most honest kid in Blockville! How big would YOUR head get? Comment below!",
                "chars": [
                    {"id": "milo", "slot": "center", "anim": "victory_dance", "expr": "cool_shades"},
                    {"id": "grandma", "slot": "left", "anim": "throw_cash", "expr": "happy"},
                    {"id": "gizmo", "slot": "right", "anim": "jump_cheer", "expr": "happy_wink"},
                ],
                "vfx": "cash_rain", "badge": {"text": "100% HONEST!", "color": "#FFE01B", "style": "pill", "start_rel": 0.6, "end_rel": 6.2},
                "sfx": [("cheer", 0.5), ("chaching", 1.8), ("ding", 4.5)], "gap_after": 0.45,
            },
        ],
    },
    {
        "episode_id": "bv_fifty_words_003",
        "title": "In Blockville, You Only Get 50 Words a Day...",
        "hook": "In Blockville, everyone only gets 50 words a day — and I wasted 49 of them on a scam caller.",
        "bgm_style": "pizzicato",
        "debate_question": "What would your LAST 1 word of the day be? Drop it below!",
        "hashtags": ["#blockville", "#3danimation", "#storytime", "#funny", "#fyp", "#tiktokusa"],
        "beats": [
            {
                "id": "b01", "location": "suburb_street", "camera": "medium", "speaker": "milo",
                "text": "In Blockville, every morning you wake up with a glowing counter above your head: exactly fifty words for the whole day.",
                "chars": [
                    {"id": "milo", "slot": "center", "anim": "walk", "expr": "happy", "float_tag": "50 WORDS"},
                ],
                "vfx": "none", "badge": {"text": "50 WORDS LEFT", "color": "#38BDF8", "style": "pill", "start_rel": 2.0, "end_rel": 5.0},
                "sfx": [("whoosh", 0.0), ("ding", 2.1)], "gap_after": 0.12,
            },
            {
                "id": "b02", "location": "suburb_street", "camera": "closeup", "speaker": "milo",
                "text": "Once you hit zero, your voice locks completely until midnight. So at seven AM my phone rang — a robot asked about my car warranty.",
                "chars": [
                    {"id": "milo", "slot": "center", "anim": "angry_shake", "expr": "angry", "float_tag": "1 WORD"},
                ],
                "vfx": "red_alert", "badge": {"text": "1 WORD LEFT!!", "color": "#FF2E54", "style": "shout", "start_rel": 3.4, "end_rel": 6.0},
                "sfx": [("ring", 1.8), ("vine_boom", 3.5), ("fail", 4.2)], "gap_after": 0.14,
            },
            {
                "id": "b03", "location": "high_school", "camera": "two_shot", "speaker": "milo",
                "text": "I roasted that scammer for thirty seconds straight — then looked up. I had literally ONE single word left for the entire day!",
                "chars": [
                    {"id": "milo", "slot": "left", "anim": "panic_flail", "expr": "shocked", "float_tag": "1 WORD"},
                    {"id": "chad", "slot": "right", "anim": "point_smirk", "expr": "happy_wink", "float_tag": "48 WORDS"},
                ],
                "vfx": "none", "badge": {"text": "COOKED!", "color": "#FF6B35", "style": "shout", "start_rel": 2.8, "end_rel": 5.2},
                "sfx": [("sad_pop", 2.8)], "gap_after": 0.14,
            },
            {
                "id": "b04", "location": "mega_mart", "camera": "two_shot", "speaker": "karen",
                "text": "Aha! Milo only has one word left! Hey Officer Brick, Milo just stole a giant diamond from Mega-Mart! Defend yourself, kid!",
                "chars": [
                    {"id": "karen", "slot": "left", "anim": "point_smirk", "expr": "smirk", "float_tag": "22 WORDS"},
                    {"id": "milo", "slot": "right", "anim": "panic_flail", "expr": "shocked", "float_tag": "1 WORD"},
                    {"id": "officer", "slot": "center", "anim": "walk", "expr": "stern"},
                ],
                "vfx": "red_alert", "badge": {"text": "FRAMED!!", "color": "#FF3B5C", "style": "shout", "start_rel": 2.4, "end_rel": 5.4},
                "sfx": [("siren", 2.2), ("vine_boom", 3.4)], "gap_after": 0.14,
            },
            {
                "id": "b05", "location": "courtroom", "camera": "two_shot", "speaker": "mayor",
                "text": "Silent kids are guilty kids! Unless you prove your innocence right now with ONE word, you get ten years in county jail!",
                "chars": [
                    {"id": "mayor", "slot": "center", "anim": "court_slam", "expr": "angry"},
                    {"id": "milo", "slot": "left", "anim": "sad_facepalm", "expr": "sad_closed", "float_tag": "1 WORD"},
                    {"id": "karen", "slot": "right", "anim": "jump_cheer", "expr": "happy_wink"},
                ],
                "vfx": "none", "badge": {"text": "10 YEARS?!", "color": "#FF2E54", "style": "shout", "start_rel": 2.6, "end_rel": 5.2},
                "sfx": [("gavel", 0.3), ("gavel", 2.6)], "gap_after": 0.14,
            },
            {
                "id": "b06", "location": "sky_pow", "camera": "medium", "speaker": "milo",
                "text": "My heart stopped. One single word to beat a whole courtroom? Then Professor Gizmo flashed me a secret signal from row two!",
                "chars": [
                    {"id": "milo", "slot": "center", "anim": "jump_cheer", "expr": "shocked"},
                ],
                "vfx": "comic_pow", "badge": {"text": "BIG BRAIN!", "color": "#00F5D4", "style": "shout", "start_rel": 2.2, "end_rel": 4.8},
                "sfx": [("whoosh", 0.0), ("comic_pow", 0.5), ("ding", 2.4)], "gap_after": 0.12,
            },
            {
                "id": "b07", "location": "courtroom", "camera": "closeup", "speaker": "milo",
                "text": "I stared straight at Karen, pointed up at the Mega-Mart ceiling, and dropped my final word of the day: CAMERAS!",
                "chars": [
                    {"id": "milo", "slot": "center", "anim": "point_smirk", "expr": "cool_shades", "float_tag": "0 WORDS"},
                ],
                "vfx": "laser_glow", "badge": {"text": "\"CAMERAS!\"", "color": "#FFE01B", "style": "pill", "start_rel": 3.2, "end_rel": 5.4},
                "sfx": [("riser", 1.8), ("vine_boom", 3.3), ("ding", 3.9)], "gap_after": 0.14,
            },
            {
                "id": "b08", "location": "gizmo_lab", "camera": "two_shot", "speaker": "gizmo",
                "text": "Playing security footage in 4K right now! Look — Karen stuffed twelve free rotisserie chickens inside her own purse!",
                "chars": [
                    {"id": "gizmo", "slot": "left", "anim": "point_smirk", "expr": "happy_wink"},
                    {"id": "officer", "slot": "right", "anim": "angry_shake", "expr": "shocked"},
                ],
                "vfx": "laser_glow", "badge": {"text": "CAUGHT IN 4K!", "color": "#22C55E", "style": "shout", "start_rel": 1.6, "end_rel": 5.0},
                "sfx": [("pop", 0.4), ("cheer", 2.6)], "gap_after": 0.14,
            },
            {
                "id": "b09", "location": "town_jail", "camera": "medium", "speaker": "karen",
                "text": "Wait, I want to speak to the prison manager! Oh no — I just hit zero words too!",
                "chars": [
                    {"id": "karen", "slot": "center", "anim": "panic_flail", "expr": "angry", "float_tag": "0 WORDS"},
                    {"id": "officer", "slot": "right", "anim": "point_smirk", "expr": "happy"},
                ],
                "vfx": "none", "badge": {"text": "MUTED!", "color": "#FF6B35", "style": "shout", "start_rel": 2.4, "end_rel": 4.8},
                "sfx": [("fail", 2.4)], "gap_after": 0.14,
            },
            {
                "id": "b10", "location": "downtown_square", "camera": "low_hero", "speaker": "milo",
                "text": "One single word won me a hundred-thousand-dollar reward and total peace and quiet! What would YOUR last word be? Comment it below!",
                "chars": [
                    {"id": "milo", "slot": "center", "anim": "victory_dance", "expr": "cool_shades", "float_tag": "$100,000"},
                    {"id": "gizmo", "slot": "left", "anim": "jump_cheer", "expr": "happy"},
                    {"id": "grandma", "slot": "right", "anim": "throw_cash", "expr": "happy_wink"},
                ],
                "vfx": "cash_rain", "badge": {"text": "$100,000!", "color": "#FFE01B", "style": "pill", "start_rel": 0.6, "end_rel": 6.0},
                "sfx": [("chaching", 0.8), ("cheer", 1.3), ("ding", 4.2)], "gap_after": 0.45,
            },
        ],
    },
]


def _load_history(history_path):
    if os.path.exists(history_path):
        try:
            with open(history_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"used_ids": [], "used_premises": [], "episodes": []}


def _validate_and_clean_episode(ep, fallback_id):
    """Strictly validates LLM output so stage_3d.html NEVER crashes on bad enums."""
    if not isinstance(ep, dict) or not isinstance(ep.get("beats"), list) or len(ep["beats"]) < 8:
        return None
    clean_beats = []
    for i, b in enumerate(ep["beats"][:13], 1):
        txt = str(b.get("text", "")).strip()
        if len(txt.split()) < 5:
            continue
        loc = b.get("location", "suburb_street")
        if loc not in VALID_LOCATIONS:
            loc = "suburb_street"
        cam = b.get("camera", "medium")
        if cam not in VALID_CAMERAS:
            cam = "medium"
        spk = b.get("speaker", "milo")
        if spk not in VALID_CHARS:
            spk = "milo"
        vfx = b.get("vfx", "none")
        if vfx not in VALID_VFX:
            vfx = "none"

        chars = []
        raw_chars = b.get("chars") or [{"id": spk, "slot": "center", "anim": "walk", "expr": "happy"}]
        used_slots = set()
        for c in raw_chars[:3]:
            cid = c.get("id", "milo")
            if cid not in VALID_CHARS:
                cid = "milo"
            slot = c.get("slot", "center")
            if slot not in ("left", "center", "right") or slot in used_slots:
                for cand in ("center", "left", "right"):
                    if cand not in used_slots:
                        slot = cand
                        break
            used_slots.add(slot)
            anim = c.get("anim", "idle")
            if anim not in VALID_ANIMS:
                anim = "idle"
            expr = c.get("expr", "happy")
            if expr not in VALID_EXPRS:
                expr = "happy"
            cd = {"id": cid, "slot": slot, "anim": anim, "expr": expr}
            if c.get("float_tag"):
                cd["float_tag"] = str(c["float_tag"])[:14]
            if c.get("head_scale"):
                try:
                    cd["head_scale"] = max(0.9, min(2.8, float(c["head_scale"])))
                except Exception:
                    pass
            chars.append(cd)

        badge = None
        if isinstance(b.get("badge"), dict) and b["badge"].get("text"):
            bd = b["badge"]
            badge = {
                "text": str(bd["text"])[:20].upper(),
                "color": str(bd.get("color", "#FFE01B")),
                "style": bd.get("style", "shout") if bd.get("style") in ("shout", "pill", "bubble") else "shout",
                "start_rel": float(bd.get("start_rel", 1.2)),
                "end_rel": float(bd.get("end_rel", 4.2)),
            }

        sfx = []
        for s in (b.get("sfx") or []):
            if isinstance(s, (list, tuple)) and len(s) >= 2 and s[0] in VALID_SFX:
                sfx.append([s[0], max(0.0, float(s[1]))])
        if not sfx:
            sfx = [["pop", 0.3]]

        clean_beats.append({
            "id": f"b{i:02d}",
            "location": loc,
            "camera": cam,
            "speaker": spk,
            "text": txt,
            "chars": chars,
            "vfx": vfx,
            "badge": badge,
            "sfx": sfx,
            "gap_after": 0.45 if i == len(ep["beats"][:13]) else 0.13,
        })

    if len(clean_beats) < 8:
        return None
    total_words = sum(len(b["text"].split()) for b in clean_beats)
    if total_words < 155:
        return None

    return {
        "episode_id": str(ep.get("episode_id") or fallback_id),
        "title": str(ep.get("title") or "In Blockville..."),
        "hook": str(ep.get("hook") or clean_beats[0]["text"]),
        "bgm_style": ep.get("bgm_style") if ep.get("bgm_style") in ("pizzicato", "sneak", "upbeat") else "pizzicato",
        "debate_question": str(ep.get("debate_question") or "Would you survive in Blockville? Comment below!"),
        "hashtags": ep.get("hashtags") or ["#blockville", "#3danimation", "#storytime", "#funny", "#fyp", "#usa"],
        "beats": clean_beats,
    }


def _extract_json_obj(raw_text):
    txt = re.sub(r"<think>[\s\S]*?</think>", "", str(raw_text or ""), flags=re.I).strip()
    txt = re.sub(r"^```json\s*|\s*```$", "", txt).strip()
    m = re.search(r"\{[\s\S]*\}", txt)
    if not m:
        raise ValueError("No JSON object found in Groq response")
    return json.loads(m.group(0))


def _call_groq_story(premise_key, premise_line):
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        return None
    prompt = f"""You are the head viral comedy writer for BLOCKVILLE, a high-retention US 3D animated YouTube Shorts series (65–80 seconds per episode, ~195–220 spoken words total).

Write ONE hilarious, punchy, 100% original American episode built around this exact premise:
"{premise_line}"

STRICT VIRAL HOOK + MINIATURE + RETENTION RULES:
- BEAT 1 (0-3s SCROLL-STOPPER HOOK & MINIATURE): The VERY FIRST 8 words must explode straight into the shocking law/price/punishment (NEVER say "Welcome" or "In Blockville today"!). Beat 1 MUST include a massive visual `badge` starting at `"start_rel": 0.0, "end_rel": 3.5` (2-4 ALL-CAPS premise-specific shock words tailored to THIS episode — NEVER generic filler!) so the 1.8s YouTube Shorts miniature stops thumbs instantly!
- Total spoken text across ALL beats MUST be 195–225 words so the video runs 65–80 seconds.
- Return EXACTLY 11 or 12 beats as pure JSON (NO markdown fences).
- Story arc:
  * Beat 1–2: Explosive 0-3s hook & show the absurd Blockville law in action.
  * Beat 3–5: Hero MILO suffers hilariously from the law (conflict with Karen, Mayor Sterling, or Officer Brick).
  * Beat 6: sky_pow dramatic mid-video retention twist!
  * Beat 7–8: Professor Gizmo (in gizmo_lab) or Grandma Bess reveals a genius loophole!
  * Beat 9–10: Explosive climax in bank_vault / courtroom / mega_mart / downtown_square — villain gets instant karma in town_jail!
  * Beat 11–12: Victory celebration + comment-war question ("Team Milo or Team Mayor? Comment below!").
- Use ONLY these exact enum values:
  * location: suburb_street | high_school | mega_mart | courtroom | town_jail | gizmo_lab | bank_vault | downtown_square | sky_pow
  * chars id & speaker: milo | chad | mayor | officer | grandma | karen | gizmo | ceo
  * anim: idle | walk | run | jump_cheer | panic_flail | angry_shake | sad_facepalm | sit_box | point_smirk | throw_cash | court_slam | victory_dance
  * expr: happy | happy_wink | shocked | angry | sad_closed | stern | cool_shades | smirk
  * camera: medium | closeup | two_shot | wide | low_hero | dramatic_zoom
  * vfx: none | cash_rain | gold_rain | red_alert | giant_head | comic_pow | laser_glow
  * sfx: pop | sad_pop | bounce | chaching | whoosh | vine_boom | fail | comic_pow | ring | ding | riser | cheer | siren | gavel

Return strict JSON object:
{{
  "episode_id": "bv_{premise_key}",
  "title": "short high-CTR title <= 58 chars",
  "hook": "explosive first sentence hook",
  "bgm_style": "pizzicato",
  "debate_question": "comment war question",
  "hashtags": ["#blockville", "#3danimation", "#storytime", "#comedy", "#shorts"],
  "beats": [
    {{
      "location": "suburb_street",
      "camera": "closeup",
      "speaker": "milo",
      "text": "16-22 punchy spoken words here.",
      "chars": [{{"id": "milo", "slot": "center", "anim": "panic_flail", "expr": "shocked", "float_tag": "OPTIONAL"}}],
      "vfx": "red_alert",
      "badge": {{"text": "SHORT POP!", "color": "#FFE01B", "style": "shout", "start_rel": 0.0, "end_rel": 3.5}},
      "sfx": [["vine_boom", 0.0], ["ding", 1.5]]
    }}
  ]
}}"""

    for model in ("qwen/qwen3.8-27b", "openai/gpt-oss-120b"):
        payload = {
            "model": model,
            "temperature": 0.82,
            "max_tokens": 3600,
            "messages": [
                {"role": "system", "content": "You output ONLY valid JSON for 3D animated US comedy episodes."},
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
                "User-Agent": "BlockvilleDirector/2.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                resp = json.loads(r.read().decode("utf-8"))
                txt = resp["choices"][0]["message"].get("content", "")
                raw = _extract_json_obj(txt)
                ep = _validate_and_clean_episode(raw, f"bv_{premise_key}")
                if ep:
                    print(f"[DIRECTOR] Groq {model} generated {ep['episode_id']} ({len(ep['beats'])} beats)!", flush=True)
                    return ep
                print(f"[DIRECTOR] Groq {model} output too short/invalid, trying backup...", flush=True)
        except Exception as e:
            print(f"[DIRECTOR] Groq {model} skipped ({e})", flush=True)
    return None


def _call_gemini_story(premise_key, premise_line):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    prompt = f"""Create a viral 65-second US TikTok 3D cartoon episode JSON for BLOCKVILLE about: "{premise_line}".
Total words MUST be 195-225 across 11-12 beats. Return ONLY JSON with keys: episode_id, title, hook, bgm_style (pizzicato|sneak|upbeat), debate_question, hashtags, beats[{{"location","camera","speaker","text","chars":[{{"id","slot","anim","expr"}}],"vfx","badge":{{"text","color","style","start_rel","end_rel"}},"sfx":[["pop",0.4]]}}].
Locations: suburb_street,high_school,mega_mart,courtroom,town_jail,gizmo_lab,bank_vault,downtown_square,sky_pow.
Chars: milo,chad,mayor,officer,grandma,karen,gizmo,ceo."""
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.85},
    }).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=35) as r:
            resp = json.loads(r.read().decode("utf-8"))
            txt = resp["candidates"][0]["content"]["parts"][0]["text"]
            txt = re.sub(r"^```json\s*|\s*```$", "", txt.strip())
            return _validate_and_clean_episode(json.loads(txt), f"bv_{premise_key}")
    except Exception as e:
        print(f"[DIRECTOR] Gemini fallback ({e})", flush=True)
        return None


def generate_next_episode(history_path, episode_id_override="", force_vault=False):
    hist = _load_history(history_path)
    used_ids = set(hist.get("used_ids", []))
    used_premises = set(hist.get("used_premises", []))

    # Explicit override from vault
    if episode_id_override:
        for ep in HANDCRAFTED_VAULT:
            if ep["episode_id"] == episode_id_override:
                return ep

    # Prefer unused AI-generated fresh premise when Groq/Gemini keys exist (unless force_vault)
    if not force_vault and (os.environ.get("GROQ_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        unused_seeds = [p for p in PREMISE_SEEDS if p[0] not in used_premises]
        if not unused_seeds:
            unused_seeds = list(PREMISE_SEEDS)
        pkey, pline = random.choice(unused_seeds)
        ep = _call_groq_story(pkey, pline) or _call_gemini_story(pkey, pline)
        if ep:
            ep["premise_key"] = pkey
            return ep

    # Clean handcrafted vault fallback (never repeats until cycled!)
    unused_vault = [ep for ep in HANDCRAFTED_VAULT if ep["episode_id"] not in used_ids]
    if unused_vault:
        return unused_vault[0]
    return random.choice(HANDCRAFTED_VAULT)


def build_tiktok_caption(ep):
    hook = ep.get("hook", ep["title"]).strip()
    q = ep.get("debate_question", "Comment below!").strip()
    tags = " ".join(ep.get("hashtags", ["#blockville", "#3danimation", "#storytime", "#fyp"]))
    return f"{hook}\n\n{q}\n\n{tags}"





# --------------------------------------------------------------------------- #
# Per-episode script cache
# --------------------------------------------------------------------------- #
# The script (title + beats) is written by an LLM, so two runs of the same
# episode used to produce two *different* stories under the same "S1 EP11" label.
# Caching by episode key makes one episode == one script forever, which is what
# "the same episode" has to mean for a channel.
STORY_CACHE_ENV = "BLOCKVILLE_STORY_CACHE"
STORY_CACHE_DEFAULT = "state/blockville_story_cache.json"


def story_cache_path():
    from pathlib import Path as _Path

    return _Path(os.environ.get(STORY_CACHE_ENV) or STORY_CACHE_DEFAULT)


def load_story_cache() -> dict:
    path = story_cache_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_story_cache(cache: dict) -> None:
    path = story_cache_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cache, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    except OSError:
        pass  # a read-only checkout must never break a publication


def episode_cache_key(season_num: int, ep_num: int) -> str:
    return f"S{int(season_num):02d}EP{int(ep_num):02d}"


def generate_season_short(season: dict, slot: dict) -> dict:
    """
    Generates a fast-paced 65-85s 3D YouTube Short paired to Season N • EP k (1..28),
    acting as the explosive viral highlight/summary of that Season's episode using the
    Season's brand-new cast names, genre, world theme & outfit palette!
    """
    s_num = season["season_num"]
    ep_num = slot["ep_num"]
    cast_desc = "; ".join(f"{k}={v}" for k, v in (season.get("cast_names") or {}).items())
    finale_note = " THIS IS THE GRAND SEASON FINALE (EPISODE 28) — deliver the ultimate climax wrapping up this season and teasing that a brand-new Season with new characters starts next!" if slot.get("is_finale") else ""
    rich_premise = (
        f"[SEASON {s_num}: {season['title']} | EPISODE {ep_num}/28 | GENRE: {season['genre']}] "
        f"SPEAK THESE SEASON {s_num} CHARACTER NAMES IN DIALOGUE (keep JSON char ids as milo/mayor/karen/officer/grandma/gizmo/chad/ceo): {cast_desc}. "
        f"STORY: {slot['premise']}.{finale_note}"
    )

    cache_key = episode_cache_key(s_num, ep_num)
    cache = load_story_cache()
    cached = cache.get(cache_key)
    if isinstance(cached, dict) and cached.get("beats"):
        ep = dict(cached)
        print(f"[STORY] reusing the cached script for {cache_key}", flush=True)
    else:
        ep = None
        if os.environ.get("GROQ_API_KEY"):
            ep = _call_groq_story(slot["ep_slug"], rich_premise)
        if not ep and os.environ.get("GEMINI_API_KEY"):
            ep = _call_gemini_story(slot["ep_slug"], rich_premise)
        if not ep:
            ep = dict(HANDCRAFTED_VAULT[(ep_num - 1) % len(HANDCRAFTED_VAULT)])
        if isinstance(ep, dict) and ep.get("beats"):
            cache[cache_key] = {k: ep.get(k) for k in ("title", "hash_hook", "hook", "beats", "bgm_style", "debate_question", "hashtags") if k in ep}
            save_story_cache(cache)

    ep["episode_id"] = slot["ep_slug"]
    ep["season_num"] = s_num
    ep["ep_num"] = ep_num
    ep["season_title"] = season["title"]
    ep["brand_pill"] = season["brand_pill"]
    ep["miniature_style"] = season.get("miniature_style", slot.get("miniature_style", "pixar_comic"))
    ep["world_theme"] = season.get("world_theme")
    ep["cast_palette"] = season.get("cast_palette")
    ep["playlist_title"] = slot["playlist_title"]
    ep["thumb_top"] = slot["thumb_top"]
    ep["thumb_bottom"] = slot["thumb_bottom"]
    ep["thumb_stamp"] = slot["thumb_stamp"]
    ep["thumb_sub"] = (season.get("world_theme") or {}).get("thumb_sub", f"SEASON {s_num} • EP {ep_num:02d}")
    base_t = str(ep.get("title") or slot["premise"][:54]).strip()
    if f"EP{ep_num}" not in base_t.upper() and f"EP {ep_num}" not in base_t.upper():
        prefix = f"S{s_num} EP{ep_num:02d} FINALE: " if slot.get("is_finale") else f"S{s_num} EP{ep_num:02d}: "
        ep["title"] = (prefix + base_t)[:78]
    return ep


def _empire_v30_boost() -> str:
    try:
        from empire_brain_core import get_brain_prompt_boost
        return get_brain_prompt_boost()
    except Exception:
        return ""


if __name__ == "__main__":
    ep = generate_next_episode("/tmp/test_hist.json", force_vault=True)
    words = sum(len(b["text"].split()) for b in ep["beats"])
    print(f"TEST EPISODE: {ep['episode_id']} | beats={len(ep['beats'])} | words={words}")
    print(build_tiktok_caption(ep))
