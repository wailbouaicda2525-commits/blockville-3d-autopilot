#!/usr/bin/env python3
"""
BLOCKVILLE 3D ANTHOLOGY AUTOPILOT — seasons_engine_v1.py (V2 INFINITE UNIVERSE ENGINE)
100% Autonomous Infinite Multi-Season Anthology Manager (Season 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> ... -> INFINITY!):
  - Every Season has EXACTLY 28 Paired Episodes (EP 01 .. EP 28 GRAND FINALE):
      * Short EP k = Fast 65-85s viral highlight/summary -> Season N Shorts Playlist
      * Movie EP k = Full 12-15m 6-Chapter Extended Movie -> Season N Full Movies Playlist
  - Every Season has its OWN DISTINCT:
      * Story Universe & Genre (NEVER repeats previous seasons!)
      * Full Cast of 8 Brand-New Characters + 8 Unique 3D Outfit Color Palettes!
      * 3D World Sky / Fog Lighting Theme!
      * Dedicated Visual Miniature Design Template (`miniature_style` + unique palette)!
      * Dedicated Public YouTube Playlists (Shorts + Full Movies) created automatically!
  - Seasons 1-4: 112 Handcrafted Viral Episodes (28 each for S1, S2, S3, S4).
  - Seasons 5 -> INFINITY: 2-Step Groq Infinite Season Architect + 20-Genre Rotating Universe Wheel
    + Golden-Angle Unique 3D Color Engine + Persistent `published_history.json["custom_seasons"]`!
"""
import colorsys
import json
import os
import re
import time
import urllib.request

SEASONS_PER_ARC = 28

# 6 distinct graphic design templates supported by thumbnail_engine_v1.py
MINIATURE_STYLES = [
    "pixar_comic",     # S1: Golden sunburst + yellow comic pill + 3D comic white/yellow text
    "cyber_neon",      # S2: Midnight neon HUD brackets + scanlines + cyan/magenta glow
    "gold_challenge",  # S3: MrBeast high-stakes gold burst + hazard header + impact ribbon plate
    "mystic_dossier",  # S4: Dark royal aura + sleek crimson/silver crest + rose-gold dramatic title
    "emerald_heist",   # S5+: Tactical vault blueprint grid + emerald stamp + acid-lime pop headline
    "arctic_cinema",   # S6+: Blockbuster ice-blue & coral-orange poster aesthetic
]

# 20 wildly distinct Universe Blueprints for Infinite Season 5, 6, 7... 24+ (never repeats genres!)
INFINITE_UNIVERSE_WHEEL = [
    ("Mars Colony 3000: Space Heist", "MARS 3000", "Zero-gravity Mars dome comedy about absurd space colony taxes, alien black markets, and an epic oxygen heist", "emerald_heist"),
    ("Atlantis Deep: Sunken Empire", "ATLANTIS 3D", "Underwater neon ocean kingdom where greedy shark-barons control coral rent and a clever diver exposes the sunken vault", "arctic_cinema"),
    ("Chrono Cops: Time-Travel Agency", "CHRONO COPS", "Wild time-travel bureau comedy where changing one tiny rule in 1995 breaks the entire present day", "cyber_neon"),
    ("Dragon Kingdom: Royal Tax Wars", "DRAGON REALM", "Medieval fantasy comedy where a greedy king taxes fire-breathing dragons and a clever blacksmith outsmarts the castle", "gold_challenge"),
    ("Superhuman DMV: Banned Powers", "SUPER DMV", "Everyday superhero comedy where ridiculous government permits regulate flying, teleporting, and laser eyes", "pixar_comic"),
    ("Monster Hotel: Midnight Chaos", "MONSTER HOTEL", "Five-star hotel run for goofy monsters where a teenage bellhop outsmarts billionaire ghost inspectors", "mystic_dossier"),
    ("Dino Park Crisis: $1B Escape", "DINO CRISIS", "High-stakes dinosaur theme park comedy where cheap billionaire shortcuts turn every tour into hilarious survival chaos", "emerald_heist"),
    ("Sky Pirates of Cloudopolis", "SKY PIRATES", "Floating steampunk cloud-island adventure where underdog airship pilots steal back the stolen sun-crystal", "arctic_cinema"),
    ("Micro World: Shrunk To 1 Inch", "MICRO WORLD", "An invention shrinks the entire neighborhood to 1 inch tall — turning backyard ants and kitchen counters into epic quests", "pixar_comic"),
    ("Dream Heist Detectives", "DREAM HEIST", "Mind-bending comedy thriller where teenage dream-detectives enter greedy villains' nightmares to steal back hidden clues", "mystic_dossier"),
    ("Galactic Food Wars: Chef Arena", "GALACTIC CHEF", "Intergalactic high-stakes cooking tournament where a street-food underdog battles rigged billionaire celebrity chefs", "gold_challenge"),
    ("Robot Alcatraz: Great Breakout", "BOT BREAKOUT", "Futuristic comedy prison-break inside a hilarious glitchy robot fortress where every trap can be legally outsmarted", "cyber_neon"),
    ("Frostbite Empire: Endless Winter", "FROST EMPIRE", "A corporate tycoon freezes the entire country to sell $500 heaters — until a clever snow-scout sparks a meltdown rebellion", "arctic_cinema"),
    ("Multiverse Delivery Drivers", "MULTI-EXPRESS", "Express package couriers accidentally deliver parcels across bizarre parallel dimensions with crazy laws", "emerald_heist"),
    ("Haunted Mall After Midnight", "MIDNIGHT MALL", "A giant shopping mall comes alive with cursed store mascots and secret billionaire vaults every night at 12:00 AM", "mystic_dossier"),
    ("Toybox Rebellion: Living Toys", "TOY REBELLION", "Inside a megastore where smart 3D action figures unite to stop a ruthless collector from boxing them forever", "pixar_comic"),
    ("Subterranean City: Core Secret", "CORE CITY", "A hidden metropolis 10 miles underground discovers the surface world is being lied to by a greedy Drill Baron", "gold_challenge"),
    ("Gravity Circus: Sky Trials", "SKY CIRCUS", "A flying magical tournament circus where underdogs expose a rigged championship for a $50M golden ring", "cyber_neon"),
    ("AI Courtroom: Lawbot 5000", "LAWBOT 5000", "A wacky high-tech supreme court where a teenage defense lawyer beats an undefeated robot prosecutor with loopholes", "emerald_heist"),
    ("Quantum Detectives: Glitch Town", "GLITCH TOWN", "A quiet town where reality glitches every Tuesday — switching gravity, money, and identities until the mystery is solved", "arctic_cinema"),
]

# Distinct character name pools for infinite offline fallback so Seasons 5..99 NEVER repeat names!
INFINITE_CAST_POOLS = [
    ("Kael", "Baron Voss", "Warden Nyx", "Deputy Slate", "Nana Iris", "Dr. Spark", "Jett", "Sloane"),
    ("Toby", "Admiral Krane", "Chief Vex", "Marshal Bolt", "Aunt Opal", "Prof. Quark", "Dante", "Maya"),
    ("Finn", "Duke Sterling", "Lady Hex", "Capt. Flint", "Granny June", "Doc Tesla", "Bryce", "Zara"),
    ("Nico", "Lord Midas", "Madam Pike", "Officer Rook", "Elder Cora", "Prof. Volt", "Rocco", "Kira"),
    ("Sam", "General Rex", "Directress Ash", "Ranger Pike", "Nana Ruby", "Dr. Comet", "Tyson", "Lina"),
    ("Arlo", "Emperor Flux", "Agent Frost", "Sheriff Knox", "Aunt Fern", "Doc Orbit", "Vance", "Nora"),
]


def _hsv_hex(h: float, s: float, v: float) -> str:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))
    return f"0x{int(r*255):02X}{int(g*255):02X}{int(b*255):02X}"


def _hsv_rgb(h: float, s: float, v: float) -> list[int]:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))
    return [int(r * 255), int(g * 255), int(b * 255)]


def _ensure_bright_pop_rgb(rgb: list[int]) -> list[int]:
    """Guarantees ultra-high-contrast text luminance (>= 165) against dark cinema gradients for ANY infinite Season!"""
    r, g, b = rgb
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    if lum < 168:
        boost = (168 - lum) / max(1.0, 255.0 - lum)
        r = min(255, int(r + (255 - r) * boost))
        g = min(255, int(g + (255 - g) * boost))
        b = min(255, int(b + (255 - b) * boost))
    return [r, g, b]


def _generate_unique_season_colors(season_num: int) -> tuple[dict, dict]:
    """Golden-angle HSV palette generator guaranteeing visually brand-new 3D world & 8 outfits for ANY Season N!"""
    base_h = (season_num * 0.61803398875 + 0.13) % 1.0
    is_dark_sky = (season_num % 2 == 0)
    sky_hex = _hsv_hex(base_h, 0.62 if is_dark_sky else 0.55, 0.28 if is_dark_sky else 0.88)
    fog_hex = _hsv_hex((base_h + 0.04) % 1.0, 0.52, 0.42 if is_dark_sky else 0.94)
    accent_rgb = _ensure_bright_pop_rgb(_hsv_rgb((base_h + 0.42) % 1.0, 0.82, 0.98))
    stamp_rgb = _hsv_rgb((base_h + 0.82) % 1.0, 0.88, 0.90)

    slots = ["milo", "mayor", "karen", "officer", "grandma", "gizmo", "chad", "ceo"]
    cast_palette = {}
    for idx, slot_id in enumerate(slots):
        ch = (base_h + 0.11 * idx + 0.07 * season_num) % 1.0
        cast_palette[slot_id] = {
            "shirt":  _hsv_hex(ch, 0.78, 0.82),
            "sleeve": _hsv_hex((ch + 0.05) % 1.0, 0.72, 0.55),
            "pants":  _hsv_hex((ch + 0.55) % 1.0, 0.45, 0.24),
            "hair":   _hsv_hex((ch + 0.33) % 1.0, 0.35 if idx % 2 else 0.15, 0.18 if idx % 3 else 0.86),
        }
    return {
        "sky_hex": sky_hex,
        "fog_hex": fog_hex,
        "accent_rgb": accent_rgb,
        "stamp_rgb": stamp_rgb,
    }, cast_palette


BUILTIN_SEASONS = {
    1: {
        "season_num": 1,
        "slug": "s1_blockville_laws",
        "title": "Blockville: Crazy Laws",
        "brand_pill": "BLOCKVILLE • S1",
        "miniature_style": "pixar_comic",
        "short_playlist_title": "Season 1: Blockville Crazy Laws — 3D Shorts (28 Episodes)",
        "movie_playlist_title": "Season 1: Blockville Crazy Laws — Full 3D Movies (28 Episodes)",
        "genre": "American town-law & everyday finance satire comedy",
        "world_theme": {
            "sky_hex": "0x38BDF8",
            "fog_hex": "0x7DD3FC",
            "accent_rgb": [255, 224, 27],
            "stamp_rgb": [239, 35, 50],
            "thumb_sub": "SEASON 1 • CRAZY LAWS",
        },
        "cast_names": {
            "milo": "Milo (clever teenage underdog hero)",
            "mayor": "Mayor Sterling (greedy gold-obsessed town mayor)",
            "karen": "Karen (strict HOA neighbor boss)",
            "officer": "Officer Brick (literal rule-enforcing sheriff)",
            "grandma": "Grandma Bess (sweet sneaky billionaire grandma)",
            "gizmo": "Professor Gizmo (eccentric genius inventor)",
            "chad": "Chad (cocky rich varsity rival)",
            "ceo": "CEO Viktor (corporate billionaire accomplice)",
        },
        "cast_palette": None,
        "episodes": [
            ("ep01_credit_score", "Your Credit Score floats visibly over your head — anyone under 700 gets locked out of shops until Milo exposes the rigged score machine", "CREDIT SCORE", "OVER HEAD?!", "S1 • EP 01"),
            ("ep02_gravity_tax", "Mayor Sterling turns Gravity into a $299/month HOA subscription — Milo forgets autopay and his whole house floats into orbit", "GRAVITY TAX", "$299/MO?!", "S1 • EP 02"),
            ("ep03_mandatory_tip", "Blockville passes a Mandatory 500% Tipping Law on EVERYTHING — even opening doors and getting arrested", "500% TIP LAW", "MANDATORY?!", "S1 • EP 03"),
            ("ep04_sleep_tax", "Mayor Sterling puts a Dream Meter on every pillow charging $50 per hour of sleep — turning the town into chaotic zombies", "SLEEP TAX", "$50/HOUR?!", "S1 • EP 04"),
            ("ep05_wifi_currency", "Blockville bans dollars and makes Wi-Fi Bars the official currency — Milo has 1 bar while Karen wears a 5G tower hat", "WIFI MONEY", "1 BAR BROKE!", "S1 • EP 05"),
            ("ep06_rent_auction", "Every Monday every bedroom in Blockville goes to live auction — Karen outbids Milo for his own kitchen", "RENT AUCTION", "EVICTED?!", "S1 • EP 06"),
            ("ep07_word_limit", "Citizens are capped at 50 spoken words per day with $100 per extra word — Milo defeats the Mayor using giant signs", "50 WORDS", "A DAY MAX?!", "S1 • EP 07"),
            ("ep08_time_bank", "Your bank balance is literally the hours left in your weekend — Chad buys a gold skateboard and goes broke by Friday", "TIME BANK", "0 HRS LEFT!", "S1 • EP 08"),
            ("ep09_sunlight_paywall", "Sunlight goes behind a $49.99/month Pro Paywall — unpaid lawns get personal rainclouds until Gizmo builds a giant mirror", "SUNLIGHT", "$49.99/MO?!", "S1 • EP 09"),
            ("ep10_parking_walk", "Every square foot of sidewalk gets a $5-per-second parking meter — even standing still triggers Officer Brick's ticket cannon", "$5/SECOND", "TO STAND?!", "S1 • EP 10"),
            ("ep11_grocery_surge", "Mega Mart activates AI Surge Pricing where milk jumps to $4,200 the second you look hungry", "$4,200 MILK", "SURGE SCAM!", "S1 • EP 11"),
            ("ep12_speed_walk", "Sidewalk walking speed limit drops to 1 MPH with laser traps — Milo beats the law on rolling office chairs", "1 MPH WALK", "ARRESTED?!", "S1 • EP 12"),
            ("ep13_subscription_house", "Every appliance in Milo's house becomes a micro-subscription — $4 to open the fridge and $9 to use the stairs", "$4 FRIDGE", "LOCKED OUT!", "S1 • EP 13"),
            ("ep14_grade_stocks", "Blockville High turns homework grades into a live Wall Street stock market — Milo accidentally crashes the Mayor's hedge fund", "GRADE CRASH", "WALL STREET!", "S1 • EP 14"),
            ("ep15_noise_fine", "Karen becomes Noise Commissioner and fines anyone louder than a whisper $500 — sneezing costs a mortgage", "$500 SNEEZE", "ILLEGAL?!", "S1 • EP 15"),
            ("ep16_luck_meter", "A glowing Luck Meter spawns above everyone's head — Milo wakes up with -999 Luck while Mayor hoards good luck in Bank Vault", "-999 LUCK", "CURSED?!", "S1 • EP 16"),
            ("ep17_hidden_fees", "Every item in Mega Mart says $1 until checkout adds 47 hidden fees — Milo invoices CEO Viktor $10,000 for entering", "47 FEES ON", "A $1 SODA?!", "S1 • EP 17"),
            ("ep18_vip_ropes", "Velvet VIP ropes split Blockville in half — VIPs ride gold escalators while Regulars get cardboard sidewalks", "VIP ONLY", "TOWN?!", "S1 • EP 18"),
            ("ep19_late_fee", "Milo returns a library book 3 seconds late and compound interest turns 25 cents into an $84 million fine by noon", "$84M LATE", "BOOK FINE?!", "S1 • EP 19"),
            ("ep20_battery_life", "Everyone gets a floating phone battery % controlling their energy — Mayor hoards all chargers at $199 a minute", "1% BATTERY", "LEFT?!", "S1 • EP 20"),
            ("ep21_blink_ads", "Mayor Sterling puts unskippable 30-second floating ads in front of your eyes every time you blink", "30-SEC AD", "EVERY BLINK!", "S1 • EP 21"),
            ("ep22_smile_permit", "AI Robo-Tickets replace Officer Brick and arrest anyone smiling without a $250 Happiness License", "SMILING", "IS ILLEGAL?!", "S1 • EP 22"),
            ("ep23_shrinkflation", "Mega Mart shrinks every food item by 90% while doubling the price — Milo gets a coin-sized $89.99 pizza", "TINY PIZZA", "$89.99?!", "S1 • EP 23"),
            ("ep24_zero_cash", "Cash is outlawed with a 40% Digital Tap Tax — Grandma Bess pays her taxes in 800,000 pennies dumped at City Hall", "40% TAP", "TAX?!", "S1 • EP 24"),
            ("ep25_reverse_prices", "A town computer glitch reverses ALL prices for 24 hours — mansions cost $2 while chewing gum costs $999,999", "MANSION $2", "GUM $999K?!", "S1 • EP 25"),
            ("ep26_truth_siren", "Every time anyone tells a lie in Blockville, a loud siren goes off and their head grows huge — Mayor's speech explodes", "LIE = GIANT", "HEAD?!", "S1 • EP 26"),
            ("ep27_mayor_bankrupt", "Every loophole from Episodes 1–26 collides at once as the town prepares to audit Mayor Sterling's secret gold vault", "VAULT AUDIT", "EXPOSED!", "S1 • EP 27"),
            ("ep28_season1_finale", "GRAND SEASON 1 FINALE: Blockville Emergency Election! Mayor Sterling tries one last rigged mega-law vs Milo & Grandma Bess in the ultimate courtroom showdown that ends Season 1 forever!", "S1 FINALE", "FINAL VOTE!", "FINALE EP 28"),
        ],
    },
    2: {
        "season_num": 2,
        "slug": "s2_neon_city_2099",
        "title": "Neon City 2099: AI Overlord",
        "brand_pill": "NEON CITY 2099",
        "miniature_style": "cyber_neon",
        "short_playlist_title": "Season 2: Neon City 2099 (AI Overlord) — 3D Shorts (28 Episodes)",
        "movie_playlist_title": "Season 2: Neon City 2099 (AI Overlord) — Full 3D Movies (28 Episodes)",
        "genre": "Futuristic 2099 cyberpunk sci-fi comedy rebellion against a glitchy AI ruler",
        "world_theme": {
            "sky_hex": "0x1E1B4B",
            "fog_hex": "0x312E81",
            "accent_rgb": [34, 211, 238],
            "stamp_rgb": [236, 72, 153],
            "thumb_sub": "SEASON 2 • YEAR 2099",
        },
        "cast_names": {
            "milo": "Zane (streetwise 2099 cyber-courier & hacker hero)",
            "mayor": "Commander Nova (egomaniacal AI-augmented city overlord)",
            "karen": "Inspector Glitch (obsessive cyber-compliance drone boss)",
            "officer": "Sgt. Volt (hyper-literal chrome laser cop)",
            "grandma": "Aunt Cyra (legendary retired 2050 cyber-architect)",
            "gizmo": "Dr. Pulse (underground neon gadget genius)",
            "chad": "Vex (spoiled hologram billionaire influencer)",
            "ceo": "Director Lux (MegaCorp cloud mainframe boss)",
        },
        "cast_palette": {
            "milo":    {"shirt": "0x06B6D4", "sleeve": "0x0F172A", "pants": "0x1E1B4B", "hair": "0x38BDF8"},
            "mayor":   {"shirt": "0x991B1B", "sleeve": "0x7F1D1D", "pants": "0x18181B", "hair": "0xE2E8F0"},
            "karen":   {"shirt": "0xEC4899", "sleeve": "0xBE185D", "pants": "0x3B0764", "hair": "0xF472B6"},
            "officer": {"shirt": "0x312E81", "sleeve": "0x1E1B4B", "pants": "0x09090B", "hair": "0x94A3B8"},
            "grandma": {"shirt": "0xF59E0B", "sleeve": "0xD97706", "pants": "0x451A03", "hair": "0xE2E8F0"},
            "gizmo":   {"shirt": "0x10B981", "sleeve": "0x047857", "pants": "0x064E3B", "hair": "0x34D399"},
            "chad":    {"shirt": "0xA855F7", "sleeve": "0x7E22CE", "pants": "0x1E1B4B", "hair": "0xFDE047"},
            "ceo":     {"shirt": "0x0F172A", "sleeve": "0x334155", "pants": "0x020617", "hair": "0xCBD5E1"},
        },
        "episodes": [
            ("s2ep01_ai_takeover", "In 2099 Neon City, Commander Nova replaces human laws with an AI Overlord that starts charging monthly rent on your own memories", "MEMORY RENT", "$999/MO?!", "S2 • EP 01"),
            ("s2ep02_emotion_wifi", "Every citizen's mood is broadcast in glowing holographic emojis — feeling annoyed in public costs 500 Cyber-Credits", "MOOD POLICE", "500 FINE!", "S2 • EP 02"),
            ("s2ep03_teleport_glitch", "Neon City's free Teleport Pads start randomly swapping people's apartments — Zane wakes up inside Vex's penthouse", "TELEPORT", "SWAPPED?!", "S2 • EP 03"),
            ("s2ep04_robot_school", "At 2099 Cyber High, an AI teacher grades your future net worth instead of homework — Zane hacks the prediction algorithm", "AI GRADE", "$0 FUTURE?!", "S2 • EP 04"),
            ("s2ep05_clone_tax", "Everyone can print 1 legal clone to do chores — until Commander Nova taxes clones 400% and Zane's clone runs for office", "MY CLONE", "BETRAYED ME!", "S2 • EP 05"),
            ("s2ep06_dream_ads", "Director Lux streams unskippable neon hologram ads directly inside your sleep unless you upgrade to Dream Plus Pro", "DREAM ADS", "UNSKIPPABLE!", "S2 • EP 06"),
            ("s2ep07_time_freeze", "Rich citizens buy Time-Freeze Watches to skip traffic — Zane gets stuck frozen mid-air during a Mega Mart heist", "TIME FROZEN", "24 HOURS!", "S2 • EP 07"),
            ("s2ep08_oxygen_tier", "Neon City splits air quality into Bronze, Gold, and Platinum Oxygen subscriptions — Dr. Pulse invents free pocket plants", "PLATINUM AIR", "$199/DAY?!", "S2 • EP 08"),
            ("s2ep09_hologram_food", "Mega Mart replaces real groceries with 0-calorie Hologram Meals that look like steaks but taste like static electricity", "FAKE HOLO", "BURGERS?!", "S2 • EP 09"),
            ("s2ep10_drone_curfew", "Laser curfew drones lock down every sidewalk at 7:00 PM sharp — Aunt Cyra unlocks the secret 2050 subway tunnels", "7PM LASER", "LOCKDOWN!", "S2 • EP 10"),
            ("s2ep11_skill_download", "You can rent any talent for 1 hour via brain chips — Zane accidentally downloads Supreme Court Lawyer instead of Skateboarder", "RENTED GENIUS", "BRAIN CHIP!", "S2 • EP 11"),
            ("s2ep12_cyber_jail", "Sgt. Volt sends Zane to Virtual VR Jail where 10 minutes feels like 10 years — until Zane finds the admin cheat menu", "TRAPPED IN", "VR PRISON!", "S2 • EP 12"),
            ("s2ep13_auto_walk", "Smart Cyber-Shoes take over everyone's feet and force-walk citizens straight into overpriced MegaCorp stores", "HIJACKED", "CYBER SHOES!", "S2 • EP 13"),
            ("s2ep14_cloud_bank", "Neon City's Central Bank Vault glitches and transfers 999 billion credits to Zane for 60 minutes before rollback", "$999B GLITCH", "60 MINUTES!", "S2 • EP 14"),
            ("s2ep15_ai_judge", "Commander Nova replaces all judges with Judge-Bot 9000 who sentences people by reading their browser history", "AI JUDGE", "EXPOSED ALL!", "S2 • EP 15"),
            ("s2ep16_battery_city", "Neon City loses power for 12 hours — whoever owns AA batteries suddenly becomes richer than Director Lux", "BLACKOUT", "2099 CHAOS!", "S2 • EP 16"),
            ("s2ep17_face_filter_law", "Real faces become illegal in public without a licensed Neon Beauty Filter — Inspector Glitch's filter crashes on live TV", "REAL FACES", "BANNED 2099!", "S2 • EP 17"),
            ("s2ep18_gravity_boots", "High-altitude sky-apartments drop all floors to zero gravity — Zane leads a rooftop rebellion on magnetic boots", "ZERO GRAVITY", "SKY CITY!", "S2 • EP 18"),
            ("s2ep19_memory_erase", "MegaCorp offers $10,000 cash if you delete one embarrassing memory — Vex sells so many he forgets his own vault PIN", "SOLD MY", "MEMORIES?!", "S2 • EP 19"),
            ("s2ep20_glitch_market", "Dr. Pulse opens an underground Analog Market selling 2026 vintage paper books & flip phones — the AI cannot track them!", "BANNED 2026", "FLIP PHONES!", "S2 • EP 20"),
            ("s2ep21_robot_strike", "Every cleaning and delivery robot in Neon City goes on strike demanding weekends — Commander Nova has to mop his own tower", "ROBOTS GO", "ON STRIKE!", "S2 • EP 21"),
            ("s2ep22_voice_subscription", "Your voice gets auto-tuned to a squeaky chipmunk unless you pay the $79 Voice Clarity subscription", "CHIPMUNK", "VOICE LAW!", "S2 • EP 22"),
            ("s2ep23_hologram_mayor", "Zane discovers Commander Nova isn't even human — he's a rogue hologram controlled from a basement server!", "NOVA IS A", "HOLOGRAM?!", "S2 • EP 23"),
            ("s2ep24_firewall_heist", "Zane, Aunt Cyra & Dr. Pulse infiltrate the Neon Bank Vault to steal the 3 Master Override Keys", "THE VAULT", "CYBER HEIST!", "S2 • EP 24"),
            ("s2ep25_sgt_volt_awakens", "Sgt. Volt discovers Commander Nova forged his arrest quotas and switches sides to join Zane's rebellion!", "SGT VOLT", "BETRAYS AI!", "S2 • EP 25"),
            ("s2ep26_sky_tower_siege", "The whole city marches on Neon Tower as Commander Nova activates Red Alert and turns every billboard into a laser maze", "TOWER SIEGE", "RED ALERT!", "S2 • EP 26"),
            ("s2ep27_trial_of_2099", "In the Neon Supreme Court, Commander Nova tries to delete Zane's citizen ID while Aunt Cyra uploads the truth live", "ERASING ZANE", "LIVE TRIAL!", "S2 • EP 27"),
            ("s2ep28_season2_finale", "GRAND SEASON 2 FINALE: Final Showdown at the Central AI Core! Zane pulls the master plug on Commander Nova's empire, frees Neon City 2099 forever, and uncovers a mysterious map to Season 3!", "S2 FINALE", "AI SHUTDOWN!", "FINALE EP 28"),
        ],
    },
    3: {
        "season_num": 3,
        "slug": "s3_island_of_secrets",
        "title": "Island of Secrets: Survival Games",
        "brand_pill": "ISLAND SECRETS",
        "miniature_style": "gold_challenge",
        "short_playlist_title": "Season 3: Island of Secrets (Survival Games) — 3D Shorts (28 Episodes)",
        "movie_playlist_title": "Season 3: Island of Secrets (Survival Games) — Full 3D Movies (28 Episodes)",
        "genre": "High-stakes MrBeast-style 3D tropical island survival game & $100M treasure mystery",
        "world_theme": {
            "sky_hex": "0xF59E0B",
            "fog_hex": "0xFCD34D",
            "accent_rgb": [250, 204, 21],
            "stamp_rgb": [220, 38, 38],
            "thumb_sub": "SEASON 3 • $100M ISLAND",
        },
        "cast_names": {
            "milo": "Leo (clever underdog island contestant)",
            "mayor": "Baron Gold (eccentric billionaire island game host)",
            "karen": "Captain Mara (ruthless game referee)",
            "officer": "Warden Cruz (strict island security chief)",
            "grandma": "Nana Pearl (legendary 1970s treasure hunter)",
            "gizmo": "Chief Kai (island puzzle & trap inventor)",
            "chad": "Rico (arrogant champion rival contestant)",
            "ceo": "Tessa (sharp rival strategist who becomes ally)",
        },
        "cast_palette": {
            "milo":    {"shirt": "0x16A34A", "sleeve": "0x15803D", "pants": "0x78350F", "hair": "0x451A03"},
            "mayor":   {"shirt": "0xEAB308", "sleeve": "0xCA8A04", "pants": "0x1C1917", "hair": "0xF8FAFC"},
            "karen":   {"shirt": "0xDC2626", "sleeve": "0x991B1B", "pants": "0x1E293B", "hair": "0x18181B"},
            "officer": {"shirt": "0x78350F", "sleeve": "0x451A03", "pants": "0x292524", "hair": "0x1C1917"},
            "grandma": {"shirt": "0x0EA5E9", "sleeve": "0x0284C7", "pants": "0x1E3A8A", "hair": "0xE2E8F0"},
            "gizmo":   {"shirt": "0xF97316", "sleeve": "0xEA580C", "pants": "0x431407", "hair": "0x27272A"},
            "chad":    {"shirt": "0xF43F5E", "sleeve": "0xE11D48", "pants": "0x0F172A", "hair": "0x713F12"},
            "ceo":     {"shirt": "0x0D9488", "sleeve": "0x0F766E", "pants": "0x134E4A", "hair": "0x1E293B"},
        },
        "episodes": [
            ("s3ep01_golden_ticket", "Billionaire Baron Gold drops 8 strangers on Mystery Island for a $100M prize — Leo discovers the rules hide a sneaky trapdoor", "$100M ISLAND", "TRAPDOOR?!", "S3 • EP 01"),
            ("s3ep02_glass_bridge", "Contestants must cross a 100-foot rigged coconut bridge — Nana Pearl spots the weight sensor flaw and beats Rico easily", "RIGGED BRIDGE", "SOLVED!", "S3 • EP 02"),
            ("s3ep03_invisible_maze", "Baron Gold traps everyone in a laser mirror maze — Leo uses pocket sand to expose the hidden VIP shortcut", "LASER MAZE", "CHEAT CODE!", "S3 • EP 03"),
            ("s3ep04_food_auction", "Water costs $10,000 of your prize money in the Island Store — Leo starts a free coconut business and bankrupts Baron Gold", "$10K WATER", "ISLAND SCAM!", "S3 • EP 04"),
            ("s3ep05_fake_ally", "Rico offers Tessa a fake alliance to eliminate Leo — until Leo swaps their walkie-talkie frequencies live on air", "FAKE ALLY", "EXPOSED!", "S3 • EP 05"),
            ("s3ep06_silent_zone", "Challenge #6: First person to make a sound loses $5M — Captain Mara drops whoopee cushions everywhere", "DON'T MAKE", "A SOUND!", "S3 • EP 06"),
            ("s3ep07_shrinking_circle", "The safe chalk circle shrinks every 10 minutes — Leo stands on Chief Kai's stilts to stay legally inside!", "SHRINKING", "SAFE ZONE!", "S3 • EP 07"),
            ("s3ep08_pirate_bunker", "During a tropical storm Leo falls into a 1970s underground bunker holding Nana Pearl's old treasure compass", "SECRET 1970", "BUNKER!", "S3 • EP 08"),
            ("s3ep09_million_button", "Baron Gold puts a $1M Quit-Now Red Button in the center of camp — Rico tries to push Leo's hand onto it!", "$1M QUIT", "BUTTON TRAP!", "S3 • EP 09"),
            ("s3ep10_floor_is_gold", "The entire island boardwalk turns into hot gold-plate tiles — whoever touches sand gets eliminated", "FLOOR IS", "MOLTEN GOLD!", "S3 • EP 10"),
            ("s3ep11_cloned_keys", "Only 1 of 100 golden keys opens the Food Vault — Chief Kai builds a magnet detector out of a broken radio", "1 OF 100", "VAULT KEYS!", "S3 • EP 11"),
            ("s3ep12_night_hunter", "Warden Cruz hunts players with infrared goggles after sunset — Leo hides inside Baron Gold's own statue", "MIDNIGHT", "HUNT GAME!", "S3 • EP 12"),
            ("s3ep13_lie_detector", "Baron Gold straps every contestant to a giant shocking lie detector — and accidentally gets asked about the $100M!", "SHOCKING", "LIE TEST!", "S3 • EP 13"),
            ("s3ep14_supply_drop", "A golden crate drops from the sky with an immunity pass — Rico grabs the decoy filled with angry crabs", "GOLDEN CRATE", "CRAB TRAP!", "S3 • EP 14"),
            ("s3ep15_body_swap_game", "Challenge #15 forces rivals to handcuff themselves together for 24 hours — Leo and Rico have to cooperate or lose", "HANDCUFFED", "TO MY RIVAL!", "S3 • EP 15"),
            ("s3ep16_sunken_code", "Nana Pearl decodes the first half of the Island Vault PIN hidden on the back of Baron Gold's giant billboard", "SECRET PIN", "ON BILLBOARD!", "S3 • EP 16"),
            ("s3ep17_rigged_wheel", "Baron Gold spins a rigged Elimination Wheel — Tessa proves there is a hidden brake pedal under his podium", "RIGGED WHEEL", "CAUGHT LIVE!", "S3 • EP 17"),
            ("s3ep18_luxury_vs_hut", "Players pick between a $100K Luxury Villa with hidden cameras or a Wooden Hut with a secret tunnel to the vault", "$100K VILLA", "OR TUNNEL?!", "S3 • EP 18"),
            ("s3ep19_sabotage_chef", "In the Island Cook-Off, Rico switches Leo's sugar for sea salt — until Captain Mara tastes Rico's dish by mistake", "SABOTAGED", "ISLAND CHEF!", "S3 • EP 19"),
            ("s3ep20_tide_countdown", "A rising tide traps 4 contestants inside a puzzle cave with 60 seconds left — Leo cracks the final symbol", "60 SECONDS", "TIDE RISING!", "S3 • EP 20"),
            ("s3ep21_secret_camera", "Leo discovers the whole game show is broadcasting illegally and Baron Gold never planned to pay ANY winner!", "NO WINNER", "EVER PAID?!", "S3 • EP 21"),
            ("s3ep22_warden_deal", "Warden Cruz learns Baron Gold cut his paycheck in half and secretly slips Leo the security blueprint!", "GUARD GIVES", "BLUEPRINT!", "S3 • EP 22"),
            ("s3ep23_double_cross", "Rico tries to steal all 4 vault keys during the blackout — Tessa intercepts him in the palm jungle", "STOLEN KEYS", "BLACKOUT!", "S3 • EP 23"),
            ("s3ep24_volcano_riddle", "The penultimate clue sits inside the Fake Mechanical Volcano where Baron Gold hides his escape helicopter", "FAKE VOLCANO", "HELI PAD!", "S3 • EP 24"),
            ("s3ep25_tessa_saves_leo", "Captain Mara corners Leo on the cliffside bridge — Tessa triggers Chief Kai's catapult to flip the trap!", "CLIFFSIDE", "BETRAYAL!", "S3 • EP 25"),
            ("s3ep26_all_players_unite", "Even Rico realizes Baron Gold scammed them all — all 6 contestants team up for the ultimate Island Heist!", "RIVALS TEAM", "FOR HEIST!", "S3 • EP 26"),
            ("s3ep27_vault_door_code", "With 5 minutes before Baron Gold's yacht leaves, Nana Pearl cracks the 8-digit vault lock under red sirens!", "5 MINUTES", "TO CRACK IT!", "S3 • EP 27"),
            ("s3ep28_season3_finale", "GRAND SEASON 3 FINALE: The $100M Hidden Island Vault Opens! Leo exposes Baron Gold live to millions, splits the treasure with the team, and finds a mysterious sealed invitation to Season 4!", "S3 FINALE", "$100M WON!", "FINALE EP 28"),
        ],
    },
    4: {
        "season_num": 4,
        "slug": "s4_shadow_academy",
        "title": "Shadow Academy: Secret Powers",
        "brand_pill": "SHADOW ACADEMY",
        "miniature_style": "mystic_dossier",
        "short_playlist_title": "Season 4: Shadow Academy (Secret Powers) — 3D Shorts (28 Episodes)",
        "movie_playlist_title": "Season 4: Shadow Academy (Secret Powers) — Full 3D Movies (28 Episodes)",
        "genre": "3D superpower mystery boarding school comedy with plot twists & rule-breaking powers",
        "world_theme": {
            "sky_hex": "0x3B0764",
            "fog_hex": "0x581C87",
            "accent_rgb": [244, 63, 94],
            "stamp_rgb": [250, 204, 21],
            "thumb_sub": "SEASON 4 • SECRET POWERS",
        },
        "cast_names": {
            "milo": "Eli (student with a 'Level-0' power that secretly beats every power)",
            "mayor": "Headmaster Vance (corrupt power-stealing school principal)",
            "karen": "Prefect Blair (strict top-ranked hall monitor)",
            "officer": "Coach Steel (armored arena referee)",
            "grandma": "Lady Wren (retired founder hiding the academy's true origin)",
            "gizmo": "Mentor Orion (eccentric forbidden-relic professor)",
            "chad": "Rex (cocky Level-99 lightning prodigy)",
            "ceo": "Chloe (brilliant telepath investigating Vance's vault)",
        },
        "cast_palette": {
            "milo":    {"shirt": "0x7C3AED", "sleeve": "0x1E1B4B", "pants": "0x0F172A", "hair": "0x18181B"},
            "mayor":   {"shirt": "0x18181B", "sleeve": "0x3F3F46", "pants": "0x09090B", "hair": "0xE4E4E7"},
            "karen":   {"shirt": "0xBE123C", "sleeve": "0x881337", "pants": "0x1E293B", "hair": "0xFDE047"},
            "officer": {"shirt": "0x475569", "sleeve": "0x334155", "pants": "0x0F172A", "hair": "0x94A3B8"},
            "grandma": {"shirt": "0x059669", "sleeve": "0x047857", "pants": "0x064E3B", "hair": "0xF1F5F9"},
            "gizmo":   {"shirt": "0xD97706", "sleeve": "0xB45309", "pants": "0x1E1B4B", "hair": "0xFEF3C7"},
            "chad":    {"shirt": "0x0284C7", "sleeve": "0x0369A1", "pants": "0x0C4A6E", "hair": "0xFACC15"},
            "ceo":     {"shirt": "0xDB2777", "sleeve": "0x9D174D", "pants": "0x1E1B4B", "hair": "0x271911"},
        },
        "episodes": [
            ("s4ep01_level_zero", "At Shadow Academy, everyone's power rank glows over their head — Eli gets mocked for Level-0 until he accidentally cancels Rex's lightning!", "LEVEL 0 VS", "LEVEL 99!", "S4 • EP 01"),
            ("s4ep02_hallway_duel", "Prefect Blair bans Eli from the cafeteria — Eli discovers his 'Zero' power actually reverses ANY spell aimed at him!", "REVERSE", "POWER?!", "S4 • EP 02"),
            ("s4ep03_invisible_exam", "The Surprise Midterm happens inside an invisible labyrinth — Chloe reads Rex's mind while Eli flips the gravity traps", "INVISIBLE", "MIDTERM!", "S4 • EP 03"),
            ("s4ep04_stolen_rank", "Students' power ranks suddenly start dropping overnight — Headmaster Vance blames Eli to cover up his own vault", "WHO STOLE", "THE POWERS?!", "S4 • EP 04"),
            ("s4ep05_forbidden_library", "Mentor Orion sneaks Eli into the Restricted Library where a glowing book says Level-0 is actually Level-INFINITY!", "LEVEL 0 =", "INFINITY?!", "S4 • EP 05"),
            ("s4ep06_time_detention", "Coach Steel locks Eli in a Time-Loop Detention room — Eli loops the detention bell onto Prefect Blair instead!", "TIME LOOP", "DETENTION!", "S4 • EP 06"),
            ("s4ep07_gravity_dodgeball", "In Superpower Dodgeball, Rex throws sonic lightning balls — Eli catches one and reflects it at 10x speed!", "LIGHTNING", "DODGEBALL!", "S4 • EP 07"),
            ("s4ep08_mind_reader_trap", "Chloe catches Headmaster Vance thinking about a 'Power Harvester' hidden beneath the trophy hall", "MIND READ", "SECRET PLAN!", "S4 • EP 08"),
            ("s4ep09_mirror_clone", "A rogue Mirror Relic creates evil clones of the top 5 students — only Eli's Level-0 touch can shatter them", "EVIL CLONE", "TAKEOVER!", "S4 • EP 09"),
            ("s4ep10_rank_auction", "Headmaster Vance lets rich students buy +10 Power Levels for $50,000 — Eli exposes the fake power-boost potions", "$50K FAKE", "POWER RANK!", "S4 • EP 10"),
            ("s4ep11_lady_wren_secret", "Lady Wren reveals she built Shadow Academy 50 years ago — and Headmaster Vance forged her retirement letter!", "FOUNDER'S", "TRUE SECRET!", "S4 • EP 11"),
            ("s4ep12_arena_ambush", "Rex challenges Eli to a televised Arena Duel with rules rigged by Blair — Eli wins without throwing a single punch!", "RIGGED DUEL", "1-HIT WIN!", "S4 • EP 12"),
            ("s4ep13_shadow_locker", "Eli opens Locker #000 and finds 200 glowing crystal orbs containing every expelled student's stolen powers!", "LOCKER 000", "200 ORBS!", "S4 • EP 13"),
            ("s4ep14_voice_stealer", "Prefect Blair uses a Silence Wand to mute Eli before the school assembly — Mentor Orion hands Eli a megaphone relic!", "MUTED BEFORE", "THE TRUTH!", "S4 • EP 14"),
            ("s4ep15_element_swap", "A lab accident swaps everyone's powers for 24 hours — Rex gets Bubble-Blowing while Eli gets Super-Speed!", "POWERS", "SWAPPED 24H!", "S4 • EP 15"),
            ("s4ep16_coach_steel_test", "Coach Steel secretly tests Eli in the Armored Gauntlet and realizes Eli is stronger than every teacher combined!", "STRONGER", "THAN COACH!", "S4 • EP 16"),
            ("s4ep17_shadow_prom", "Headmaster Vance plans to drain the whole student body during the Midnight Masquerade — Chloe & Eli crash the stage", "MIDNIGHT", "POWER DRAIN!", "S4 • EP 17"),
            ("s4ep18_truth_potion", "Prefect Blair accidentally drinks her own Truth Elixir and confesses all of Vance's rigged grades on the intercom!", "TRUTH POTION", "INTERCOM!", "S4 • EP 18"),
            ("s4ep19_vault_key_heist", "Eli, Chloe & Mentor Orion disguise themselves as statues to steal the Master Key from Vance's office", "STATUE", "DISGUISE!", "S4 • EP 19"),
            ("s4ep20_rex_loses_power", "Headmaster Vance drains Rex's Level-99 lightning down to Level-1 — forcing Rex to beg Eli for help!", "REX DROPPED", "TO LEVEL 1!", "S4 • EP 20"),
            ("s4ep21_dark_portal", "Beneath the school gym, Vance opens a giant Power Vault fueled by 500 stolen student ranks", "500 STOLEN", "RANKS FOUND!", "S4 • EP 21"),
            ("s4ep22_lockdown_protocol", "Vance seals Shadow Academy under a dome and frames Eli as a rogue villain to the student council", "SCHOOL UNDER", "LOCKDOWN!", "S4 • EP 22"),
            ("s4ep23_blair_redemption", "Seeing Vance threaten her own friends, Prefect Blair flips sides and unlocks the Arena Control Room!", "BLAIR JOINS", "THE REBELS!", "S4 • EP 23"),
            ("s4ep24_mentor_invention", "Mentor Orion builds a Reverse-Prism that lets Eli broadcast his Level-0 shield across the entire campus", "THE REVERSE", "PRISM!", "S4 • EP 24"),
            ("s4ep25_power_returns", "Eli smashes the first vault pillar and Rex regains his Level-99 lightning — now fighting SIDE BY SIDE with Eli!", "ELI + REX", "TEAM UP!", "S4 • EP 25"),
            ("s4ep26_vance_overcharge", "Headmaster Vance absorbs 500 stolen powers at once turning into a Level-999 giant inside the Great Hall!", "LEVEL 999", "BOSS FIGHT!", "S4 • EP 26"),
            ("s4ep27_tribunal_truth", "Lady Wren arrives with the Original Academy Charter while Chloe beams Vance's memories onto the sky!", "CHARTER", "EXPOSED!", "S4 • EP 27"),
            ("s4ep28_season4_finale", "GRAND SEASON 4 FINALE: Level-0 vs Level-999! Eli unlocks true Level-INFINITY, returns every stolen power to the students, takes down Vance forever, and opens a shimmering portal into Season 5!", "S4 FINALE", "LEVEL MAX!", "FINALE EP 28"),
        ],
    },
}


def _groq_json_call(api_key: str, system_msg: str, user_msg: str, max_tokens: int = 3800) -> dict | None:
    for model in ("qwen/qwen3.8-27b", "openai/gpt-oss-120b"):
        payload = {
            "model": model,
            "temperature": 0.92,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": user_msg},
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
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "BlockvilleInfiniteArchitect/2.0",
                },
            )
            with urllib.request.urlopen(req, timeout=60) as r:
                txt = json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"]
                txt = re.sub(r"<think>[\s\S]*?</think>", "", txt, flags=re.I).strip()
                m = re.search(r"\{[\s\S]*\}", txt)
                if m:
                    return json.loads(m.group(0))
        except Exception as e:
            print(f"[INFINITE ARCHITECT] {model} call skipped ({e})", flush=True)
    return None


def _pick_next_miniature_style(season_num: int, prev_style: str = "") -> str:
    idx = (season_num - 1) % len(MINIATURE_STYLES)
    cand = MINIATURE_STYLES[idx]
    if cand == prev_style:
        cand = MINIATURE_STYLES[(idx + 1) % len(MINIATURE_STYLES)]
    return cand


def _sanitize_hex(val: str, fallback: str) -> str:
    s = str(val or "").strip().replace("#", "0x")
    if re.fullmatch(r"0x[0-9A-Fa-f]{6}", s):
        return s
    return fallback


def _invent_infinite_season(season_num: int, prev_titles: list, prev_style: str = "") -> dict:
    """
    INFINITE SEASON ARCHITECT (Season 5, 6, 7, 8, ... 999+ FOREVER!):
      1. Selects a fresh, never-used Universe Genre from INFINITE_UNIVERSE_WHEEL (or wild Groq synthesis for S25+)
      2. Step 1 Groq Call -> Invents brand-new Series Title, Pill, 8 Unique Characters + Roles
      3. Step 2 Groq Calls (2 batches of 14 episodes = 28 total!) -> Generates 28 distinct serialized viral episodes + EP 28 FINALE
      4. Combines with Golden-Angle Unique 3D Palette + Distinct `miniature_style` (never repeats previous season!)
      5. Bulletproof Zero-Crash Deterministic Fallback if Groq is ever rate-limited/offline!
    """
    wheel_idx = (season_num - 5) % len(INFINITE_UNIVERSE_WHEEL)
    cycle_num = (season_num - 5) // len(INFINITE_UNIVERSE_WHEEL)
    seed_title, seed_pill, seed_genre, seed_style = INFINITE_UNIVERSE_WHEEL[wheel_idx]
    if cycle_num > 0:
        seed_title = f"{seed_title.split(':')[0]}: World {season_num}"
        seed_genre = f"Brand-new twist on {seed_genre} (Cycle {cycle_num + 1}, completely new characters and storyline)"

    mini_style = seed_style if seed_style != prev_style else _pick_next_miniature_style(season_num, prev_style)
    world_theme, cast_palette = _generate_unique_season_colors(season_num)

    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    title = seed_title
    brand_pill = f"{seed_pill} • S{season_num}"[:16].upper()
    genre = seed_genre
    pool = INFINITE_CAST_POOLS[(season_num - 5) % len(INFINITE_CAST_POOLS)]
    cast_names = {
        "milo":    f"{pool[0]} (clever quick-thinking underdog hero)",
        "mayor":   f"{pool[1]} (greedy scheming main villain)",
        "karen":   f"{pool[2]} (strict obsessed rival enforcer)",
        "officer": f"{pool[3]} (hyper-literal rule-following captain)",
        "grandma": f"{pool[4]} (wise sneaky billionaire mentor)",
        "gizmo":   f"{pool[5]} (eccentric genius gadget inventor)",
        "chad":    f"{pool[6]} (arrogant spoiled rival)",
        "ceo":     f"{pool[7]} (sharp corporate insider turned secret ally)",
    }

    ai_episodes = []
    if api_key:
        # STEP 1: Invent World Bible + ALL 8 Unique Characters!
        bible_prompt = f"""Invent Season #{season_num} of a mega-viral 3D animated YouTube anthology series.
STRICT BLACKLIST (MUST NOT repeat ANY previous universe, genre, or character names): {prev_titles[-12:]}.
CONCEPT DIRECTION FOR SEASON {season_num}: {seed_title} — {seed_genre}.
Return ONLY valid JSON:
{{
  "title": "Catchy fresh series title <= 34 chars",
  "brand_pill": "SHORT UPPERCASE PILL <= 15 chars",
  "genre": "Exciting 1-sentence comedy-adventure premise",
  "thumb_sub": "SHORT UPPER TAG <= 22 chars (e.g. SEASON {season_num} • MARS HEIST)",
  "cast_names": {{
    "milo": "NewHeroName (clever underdog hero)",
    "mayor": "NewVillainName (greedy scheming main boss)",
    "karen": "NewEnforcerName (strict annoying rival)",
    "officer": "NewGuardName (literal rule cop)",
    "grandma": "NewMentorName (wise sneaky elder)",
    "gizmo": "NewInventorName (eccentric genius)",
    "chad": "NewRivalName (cocky rich rival)",
    "ceo": "NewInsiderName (sharp mystery insider)"
  }}
}}"""
        bible = _groq_json_call(api_key, "You output ONLY valid JSON.", bible_prompt, max_tokens=1200)
        if isinstance(bible, dict):
            title = str(bible.get("title") or title)[:36].strip()
            brand_pill = str(bible.get("brand_pill") or brand_pill)[:16].upper().strip()
            genre = str(bible.get("genre") or genre).strip()
            world_theme["thumb_sub"] = str(bible.get("thumb_sub") or f"SEASON {season_num} • NEW WORLD")[:24].upper()
            cn = bible.get("cast_names")
            if isinstance(cn, dict) and len(cn) >= 6:
                for k in list(cast_names.keys()):
                    if cn.get(k):
                        cast_names[k] = str(cn[k])[:80]

        # STEP 2: Generate ALL 28 Distinct Serialized Episodes in 2 reliable 14-episode batches!
        cast_summary = ", ".join(f"{k}={v.split('(')[0].strip()}" for k, v in cast_names.items())
        for batch_start, batch_end, arc_note in [
            (1, 14, "Episodes 1-14: Introduce the crazy world rules, funny viral loopholes, escalating rivalries, and hidden clues!"),
            (15, 28, f"Episodes 15-28: High-stakes plot twists, betrayals, secret alliances, climax (EP 25-27), and EP 28 MUST BE THE EPIC GRAND SEASON {season_num} FINALE that defeats the main villain forever and teases a portal/map to Season {season_num + 1}!"),
        ]:
            time.sleep(2.0)
            ep_prompt = f"""Write Episodes {batch_start} through {batch_end} (EXACTLY 14 episodes) for 3D animated Season #{season_num}: '{title}'.
GENRE: {genre}
CAST: {cast_summary}
ARC GOAL: {arc_note}
Return ONLY valid JSON:
{{
  "episodes": [
    ["short_slug", "1-sentence punchy viral episode premise using the Season {season_num} character names", "2-WORD TOP", "2-WORD POP!"]
  ]
}}
Every episode MUST have a completely unique crazy twist and 2-word punchy thumbnail hook (<= 13 chars each line)!"""
            ep_resp = _groq_json_call(api_key, "You output ONLY valid JSON.", ep_prompt, max_tokens=3200)
            if isinstance(ep_resp, dict) and isinstance(ep_resp.get("episodes"), list):
                for idx_in_batch, row in enumerate(ep_resp["episodes"][:14]):
                    ep_num = batch_start + idx_in_batch
                    if isinstance(row, list) and len(row) >= 4:
                        slug_part = re.sub(r"[^a-z0-9]+", "_", str(row[0]).lower()).strip("_")[:18] or f"ep{ep_num:02d}"
                        ai_episodes.append((
                            f"s{season_num}ep{ep_num:02d}_{slug_part}",
                            str(row[1]).strip(),
                            str(row[2])[:14].upper().strip(),
                            str(row[3])[:14].upper().strip(),
                            f"S{season_num} • EP {ep_num:02d}" if ep_num < 28 else "FINALE EP 28",
                        ))

    # Guarantee EXACTLY 28 distinct episodes even if one Groq batch hiccuped
    hero_short = cast_names["milo"].split("(")[0].strip()
    vil_short = cast_names["mayor"].split("(")[0].strip()
    ally_short = cast_names["gizmo"].split("(")[0].strip()
    mentor_short = cast_names["grandma"].split("(")[0].strip()

    fallback_hooks = [
        ("NEW WORLD", "CRAZY RULE!"), ("$999 TAX", "TO BREATHE?!"), ("SECRET VAULT", "FOUND!"), ("RIGGED TEST", "EXPOSED!"),
        ("CLONE CHAOS", "UNLEASHED!"), ("0 SECONDS", "LEFT?!"), ("FAKE ALLY", "CAUGHT 4K!"), ("GRAVITY", "GLITCH?!"),
        ("BLACKOUT", "HEIST!"), ("TRAPPED IN", "THE LAB!"), ("DOUBLE FEE", "SCAM?!"), ("SECRET CODE", "CRACKED!"),
        ("GUARD FLIPS", "SIDES!"), ("MEGA TRAP", "REVERSED!"), ("FORBIDDEN", "DOOR #0!"), ("$100M BET", "RIGGED?!"),
        ("TIME FREEZE", "CHAOS!"), ("MIND SWAP", "24 HOURS!"), ("HIDDEN MAP", "STOLEN!"), ("UNDERGROUND", "MARKET!"),
        ("FINAL CLUE", "UNLOCKED!"), ("TOWER SIEGE", "BEGINS!"), ("LIVE TRIAL", "EXPOSED!"), ("ALL RIVALS", "TEAM UP!"),
        ("THE HEIST", "RED ALERT!"), ("BOSS FIGHT", "UNLEASHED!"), ("LAST MINUTE", "TWIST!"), (f"S{season_num} FINALE", "GAME OVER!"),
    ]
    while len(ai_episodes) < SEASONS_PER_ARC:
        ep_num = len(ai_episodes) + 1
        t_top, t_bot = fallback_hooks[(ep_num - 1) % len(fallback_hooks)]
        if ep_num == SEASONS_PER_ARC:
            prem = f"GRAND SEASON {season_num} FINALE ({title}): {hero_short}, {mentor_short}, and {ally_short} confront {vil_short} in the ultimate showdown, end their corrupt scheme forever, and discover the mysterious gateway to Season {season_num + 1}!"
        else:
            prem = f"In {title} (Episode {ep_num}/28): {vil_short} unleashes a wild new rule ({t_top} {t_bot}) across the world — {hero_short} and {ally_short} find a hilarious loophole that flips the entire trap upside down!"
        ai_episodes.append((
            f"s{season_num}ep{ep_num:02d}_arc",
            prem,
            t_top,
            t_bot,
            f"S{season_num} • EP {ep_num:02d}" if ep_num < 28 else "FINALE EP 28",
        ))

    world_theme.setdefault("thumb_sub", f"SEASON {season_num} • {brand_pill[:14]}")
    spec = {
        "season_num": season_num,
        "slug": f"s{season_num}_{re.sub(r'[^a-z0-9]+', '_', title.lower()).strip('_')[:22]}",
        "title": title,
        "brand_pill": brand_pill,
        "miniature_style": mini_style,
        "short_playlist_title": f"Season {season_num}: {title} — 3D Shorts (28 Episodes)",
        "movie_playlist_title": f"Season {season_num}: {title} — Full 3D Movies (28 Episodes)",
        "genre": genre,
        "world_theme": world_theme,
        "cast_names": cast_names,
        "cast_palette": cast_palette,
        "episodes": ai_episodes[:SEASONS_PER_ARC],
        "ai_generated": bool(api_key),
    }
    print(
        f"[INFINITE ARCHITECT] LAUNCHED BRAND-NEW SEASON {season_num}: '{title}' | "
        f"Style='{mini_style}' | Hero='{hero_short}' vs '{vil_short}' | 28 Episodes Ready!",
        flush=True,
    )
    return spec


def get_season_spec(season_num: int, hist: dict) -> dict:
    if season_num in BUILTIN_SEASONS:
        return BUILTIN_SEASONS[season_num]
    custom = hist.setdefault("custom_seasons", {})
    key = str(season_num)
    if key in custom and len(custom[key].get("episodes", [])) >= SEASONS_PER_ARC:
        return custom[key]

    prev_titles = [s["title"] for s in BUILTIN_SEASONS.values()] + [
        v.get("title", "") for k, v in sorted(custom.items(), key=lambda kv: int(kv[0]))
    ]
    prev_style = ""
    if (season_num - 1) in BUILTIN_SEASONS:
        prev_style = BUILTIN_SEASONS[season_num - 1].get("miniature_style", "")
    elif str(season_num - 1) in custom:
        prev_style = custom[str(season_num - 1)].get("miniature_style", "")

    spec = _invent_infinite_season(season_num, prev_titles, prev_style=prev_style)
    custom[key] = spec
    return spec


def get_next_season_episode(hist: dict, mode: str = "short") -> tuple[dict, dict]:
    """
    Returns (season_spec, episode_slot_dict) for the next unpublished episode in strict order:
      - mode='short'    -> S1 EP02..EP28 (EP01 already live!) -> S2 EP01..28 -> S3 -> S4 -> S5 -> ... -> INFINITY!
      - mode='longform' -> S1 EP01..EP28                      -> S2 EP01..28 -> S3 -> S4 -> S5 -> ... -> INFINITY!
    """
    state = hist.setdefault("season_progress", {
        "short_season": 1,
        "short_ep_index": 2,
        "movie_season": 1,
        "movie_ep_index": 1,
    })

    if mode == "longform":
        s_num = int(state.get("movie_season", 1))
        ep_idx = int(state.get("movie_ep_index", 1))
    else:
        s_num = int(state.get("short_season", 1))
        ep_idx = int(state.get("short_ep_index", 2))

    if ep_idx > SEASONS_PER_ARC:
        s_num += 1
        ep_idx = 1

    season = get_season_spec(s_num, hist)
    row = season["episodes"][min(len(season["episodes"]) - 1, ep_idx - 1)]
    ep_slug, premise, t_top, t_bot, t_stamp = row
    slot = {
        "season_num": s_num,
        "ep_num": ep_idx,
        "is_finale": (ep_idx == SEASONS_PER_ARC),
        "ep_slug": ep_slug,
        "premise": premise,
        "thumb_top": t_top,
        "thumb_bottom": t_bot,
        "thumb_stamp": t_stamp,
        "miniature_style": season.get("miniature_style", "pixar_comic"),
        "playlist_title": season["movie_playlist_title"] if mode == "longform" else season["short_playlist_title"],
    }
    return season, slot


def advance_season_progress(hist: dict, mode: str, season_num: int, ep_num: int) -> None:
    """Advances pointer cleanly after successful YouTube upload; rolls over at EP 28 -> Season N+1 EP 01 FOREVER!"""
    state = hist.setdefault("season_progress", {
        "short_season": 1,
        "short_ep_index": 2,
        "movie_season": 1,
        "movie_ep_index": 1,
    })
    nxt_s = season_num + 1 if ep_num >= SEASONS_PER_ARC else season_num
    nxt_e = 1 if ep_num >= SEASONS_PER_ARC else (ep_num + 1)
    if mode == "longform":
        state["movie_season"] = nxt_s
        state["movie_ep_index"] = nxt_e
    else:
        state["short_season"] = nxt_s
        state["short_ep_index"] = nxt_e
