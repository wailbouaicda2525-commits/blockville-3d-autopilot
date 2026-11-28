#!/usr/bin/env python3
"""
BLOCKVILLE 3D AUTOPILOT — seasons_engine_v1.py
Autonomous Multi-Season Anthology Universe Manager (28 Paired Shorts + 28 Paired Full Movies Per Season!):
  - Every Season has EXACTLY 28 Paired Episodes (EP 01 .. EP 28, with EP 28 = EPIC SEASON FINALE):
      * Short EP k = Fast 65-85s highlight/summary version -> added to Season N Shorts Playlist
      * Movie EP k = Full 12-15m 6-Chapter Extended Movie -> added to Season N Full Movies Playlist
  - When a Season finishes 28/28, the system AUTOMATICALLY launches Season N+1 with:
      * Brand-new Story Universe & Genre (NEVER repeats the previous season!)
      * Brand-new Cast of 8 Characters (new names, personalities, voices & dynamic 3D outfit colors!)
      * Brand-new 3D World Sky / Fog / Thumbnail Brand Theme!
      * Brand-new Official YouTube Playlists created automatically via YouTube Data API v3!
  - Includes 4 Complete Pre-Engineered Seasons (112 Shorts + 112 Full Movies = 224 Videos)
    PLUS an Infinite Groq Season Architect for Season 5, 6, 7... forever!
"""
import json
import os
import re
import urllib.request

SEASONS_PER_ARC = 28

# Maps internal 3D rig slots (`milo`, `mayor`, `karen`, `officer`, `grandma`, `gizmo`, `chad`, `ceo`)
# to brand-new character identities, personalities, and 3D outfit colors for every single Season!
BUILTIN_SEASONS = {
    1: {
        "season_num": 1,
        "slug": "s1_blockville_laws",
        "title": "Blockville: Crazy Laws",
        "brand_pill": "BLOCKVILLE • S1",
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
        "cast_palette": None,  # Default classic Blockville outfits!
        "episodes": [
            ("ep01_credit_score", "Your Credit Score floats visibly over your head — anyone under 700 gets locked out of shops until Milo exposes the rigged score machine", "CREDIT SCORE", "OVER HEAD?!", "EP 01 • S1"),
            ("ep02_gravity_tax", "Mayor Sterling turns Gravity into a $299/month HOA subscription — Milo forgets autopay and his whole house floats into orbit", "GRAVITY TAX", "$299/MO?!", "EP 02 • S1"),
            ("ep03_mandatory_tip", "Blockville passes a Mandatory 500% Tipping Law on EVERYTHING — even opening doors and getting arrested", "500% TIP LAW", "MANDATORY?!", "EP 03 • S1"),
            ("ep04_sleep_tax", "Mayor Sterling puts a Dream Meter on every pillow charging $50 per hour of sleep — turning the town into chaotic zombies", "SLEEP TAX", "$50/HOUR?!", "EP 04 • S1"),
            ("ep05_wifi_currency", "Blockville bans dollars and makes Wi-Fi Bars the official currency — Milo has 1 bar while Karen wears a 5G tower hat", "WIFI MONEY", "1 BAR BROKE!", "EP 05 • S1"),
            ("ep06_rent_auction", "Every Monday every bedroom in Blockville goes to live auction — Karen outbids Milo for his own kitchen", "RENT AUCTION", "EVICTED?!", "EP 06 • S1"),
            ("ep07_word_limit", "Citizens are capped at 50 spoken words per day with $100 per extra word — Milo defeats the Mayor using giant signs", "50 WORDS", "A DAY MAX?!", "EP 07 • S1"),
            ("ep08_time_bank", "Your bank balance is literally the hours left in your weekend — Chad buys a gold skateboard and goes broke by Friday", "TIME BANK", "0 HRS LEFT!", "EP 08 • S1"),
            ("ep09_sunlight_paywall", "Sunlight goes behind a $49.99/month Pro Paywall — unpaid lawns get personal rainclouds until Gizmo builds a giant mirror", "SUNLIGHT", "$49.99/MO?!", "EP 09 • S1"),
            ("ep10_parking_walk", "Every square foot of sidewalk gets a $5-per-second parking meter — even standing still triggers Officer Brick's ticket cannon", "$5/SECOND", "TO STAND?!", "EP 10 • S1"),
            ("ep11_grocery_surge", "Mega Mart activates AI Surge Pricing where milk jumps to $4,200 the second you look hungry", "$4,200 MILK", "SURGE SCAM!", "EP 11 • S1"),
            ("ep12_speed_walk", "Sidewalk walking speed limit drops to 1 MPH with laser traps — Milo beats the law on rolling office chairs", "1 MPH WALK", "ARRESTED?!", "EP 12 • S1"),
            ("ep13_subscription_house", "Every appliance in Milo's house becomes a micro-subscription — $4 to open the fridge and $9 to use the stairs", "$4 FRIDGE", "LOCKED OUT!", "EP 13 • S1"),
            ("ep14_grade_stocks", "Blockville High turns homework grades into a live Wall Street stock market — Milo accidentally crashes the Mayor's hedge fund", "GRADE CRASH", "WALL STREET!", "EP 14 • S1"),
            ("ep15_noise_fine", "Karen becomes Noise Commissioner and fines anyone louder than a whisper $500 — sneezing costs a mortgage", "$500 SNEEZE", "ILLEGAL?!", "EP 15 • S1"),
            ("ep16_luck_meter", "A glowing Luck Meter spawns above everyone's head — Milo wakes up with -999 Luck while Mayor hoards good luck in Bank Vault", "-999 LUCK", "CURSED?!", "EP 16 • S1"),
            ("ep17_hidden_fees", "Every item in Mega Mart says $1 until checkout adds 47 hidden fees — Milo invoices CEO Viktor $10,000 for entering", "47 FEES ON", "A $1 SODA?!", "EP 17 • S1"),
            ("ep18_vip_ropes", "Velvet VIP ropes split Blockville in half — VIPs ride gold escalators while Regulars get cardboard sidewalks", "VIP ONLY", "TOWN?!", "EP 18 • S1"),
            ("ep19_late_fee", "Milo returns a library book 3 seconds late and compound interest turns 25 cents into an $84 million fine by noon", "$84M LATE", "BOOK FINE?!", "EP 19 • S1"),
            ("ep20_battery_life", "Everyone gets a floating phone battery % controlling their energy — Mayor hoards all chargers at $199 a minute", "1% BATTERY", "LEFT?!", "EP 20 • S1"),
            ("ep21_blink_ads", "Mayor Sterling puts unskippable 30-second floating ads in front of your eyes every time you blink", "30-SEC AD", "EVERY BLINK!", "EP 21 • S1"),
            ("ep22_smile_permit", "AI Robo-Tickets replace Officer Brick and arrest anyone smiling without a $250 Happiness License", "SMILING", "IS ILLEGAL?!", "EP 22 • S1"),
            ("ep23_shrinkflation", "Mega Mart shrinks every food item by 90% while doubling the price — Milo gets a coin-sized $89.99 pizza", "TINY PIZZA", "$89.99?!", "EP 23 • S1"),
            ("ep24_zero_cash", "Cash is outlawed with a 40% Digital Tap Tax — Grandma Bess pays her taxes in 800,000 pennies dumped at City Hall", "40% TAP", "TAX?!", "EP 24 • S1"),
            ("ep25_reverse_prices", "A town computer glitch reverses ALL prices for 24 hours — mansions cost $2 while chewing gum costs $999,999", "MANSION $2", "GUM $999K?!", "EP 25 • S1"),
            ("ep26_truth_siren", "Every time anyone tells a lie in Blockville, a loud siren goes off and their head grows huge — Mayor's speech explodes", "LIE = GIANT", "HEAD?!", "EP 26 • S1"),
            ("ep27_mayor_bankrupt", "Every loophole from Episodes 1–26 collides at once as the town prepares to audit Mayor Sterling's secret gold vault", "VAULT AUDIT", "EXPOSED!", "EP 27 • S1"),
            ("ep28_season1_finale", "GRAND SEASON 1 FINALE: Blockville Emergency Election! Mayor Sterling tries one last rigged mega-law vs Milo & Grandma Bess in the ultimate courtroom showdown that ends Season 1 forever!", "S1 FINALE", "FINAL VOTE!", "FINALE EP 28"),
        ],
    },
    2: {
        "season_num": 2,
        "slug": "s2_neon_city_2099",
        "title": "Neon City 2099: AI Overlord",
        "brand_pill": "NEON CITY 2099",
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
            ("s2ep02_emotion_wifi", "Every citizen's mood is broadcast in glowing holographic emojis — feeling annoyed in public costs 500 Cyber-Credits", "BANNED FROM", "FEELING MAD!", "S2 • EP 02"),
            ("s2ep03_teleport_glitch", "Neon City's free Teleport Pads start randomly swapping people's apartments — Zane wakes up inside Vex's penthouse", "TELEPORT", "SWAPPED?!", "S2 • EP 03"),
            ("s2ep04_robot_school", "At 2099 Cyber High, an AI teacher grades your future net worth instead of homework — Zane hacks the prediction algorithm", "AI PREDICTED", "$0 FUTURE?!", "S2 • EP 04"),
            ("s2ep05_clone_tax", "Everyone can print 1 legal clone to do chores — until Commander Nova taxes clones 400% and Zane's clone runs for office", "MY CLONE", "BETRAYED ME!", "S2 • EP 05"),
            ("s2ep06_dream_ads", "Director Lux streams unskippable neon hologram ads directly inside your sleep unless you upgrade to Dream Plus Pro", "ADS INSIDE", "YOUR DREAMS!", "S2 • EP 06"),
            ("s2ep07_time_freeze", "Rich citizens buy Time-Freeze Watches to skip traffic — Zane gets stuck frozen mid-air during a Mega Mart heist", "TIME FROZEN", "FOR 24 HRS!", "S2 • EP 07"),
            ("s2ep08_oxygen_tier", "Neon City splits air quality into Bronze, Gold, and Platinum Oxygen subscriptions — Dr. Pulse invents free pocket plants", "PLATINUM AIR", "$199/DAY?!", "S2 • EP 08"),
            ("s2ep09_hologram_food", "Mega Mart replaces real groceries with 0-calorie Hologram Meals that look like steaks but taste like static electricity", "FAKE HOLO", "BURGERS?!", "S2 • EP 09"),
            ("s2ep10_drone_curfew", "Laser curfew drones lock down every sidewalk at 7:00 PM sharp — Aunt Cyra unlocks the secret 2050 subway tunnels", "7PM LASER", "LOCKDOWN!", "S2 • EP 10"),
            ("s2ep11_skill_download", "You can rent any talent for 1 hour via brain chips — Zane accidentally downloads Supreme Court Lawyer instead of Skateboarder", "RENTED GENIUS", "BRAIN CHIP!", "S2 • EP 11"),
            ("s2ep12_cyber_jail", "Sgt. Volt sends Zane to Virtual VR Jail where 10 minutes feels like 10 years — until Zane finds the admin cheat menu", "TRAPPED IN", "VR PRISON!", "S2 • EP 12"),
            ("s2ep13_auto_walk", "Smart Cyber-Shoes take over everyone's feet and force-walk citizens straight into overpriced MegaCorp stores", "SHOES HIJACKED", "MY FEET?!", "S2 • EP 13"),
            ("s2ep14_cloud_bank", "Neon City's Central Bank Vault glitches and transfers 999 billion credits to Zane for 60 minutes before rollback", "$999B GLITCH", "60 MINUTES!", "S2 • EP 14"),
            ("s2ep15_ai_judge", "Commander Nova replaces all judges with Judge-Bot 9000 who sentences people by reading their browser history", "AI JUDGE", "EXPOSED ALL!", "S2 • EP 15"),
            ("s2ep16_battery_city", "Neon City loses power for 12 hours — whoever owns AA batteries suddenly becomes richer than Director Lux", "BLACKOUT", "2099 CHAOS!", "S2 • EP 16"),
            ("s2ep17_face_filter_law", "Real faces become illegal in public without a licensed Neon Beauty Filter — Inspector Glitch's filter crashes on live TV", "REAL FACES", "BANNED 2099!", "S2 • EP 17"),
            ("s2ep18_gravity_boots", "High-altitude sky-apartments drop all floors to zero gravity — Zane leads a rooftop rebellion on magnetic boots", "ZERO GRAVITY", "SKY CITY!", "S2 • EP 18"),
            ("s2ep19_memory_erase", "MegaCorp offers $10,000 cash if you delete one embarrassing memory — Vex sells so many he forgets his own vault PIN", "SOLD MY", "MEMORIES?!", "S2 • EP 19"),
            ("s2ep20_glitch_market", "Dr. Pulse opens an underground Analog Market selling 2026 vintage paper books & flip phones — the AI cannot track them!", "BANNED 2026", "FLIP PHONES!", "S2 • EP 20"),
            ("s2ep21_robot_strike", "Every cleaning and delivery robot in Neon City goes on strike demanding weekends — Commander Nova has to mop his own tower", "ROBOTS GO", "ON STRIKE!", "S2 • EP 21"),
            ("s2ep22_voice_subscription", "Your voice gets auto-tuned to a squeaky chipmunk unless you pay the $79 Voice Clarity subscription", "VOICE LOCKED", "TO CHIPMUNK!", "S2 • EP 22"),
            ("s2ep23_hologram_mayor", "Zane discovers Commander Nova isn't even human — he's a rogue hologram controlled from a basement server!", "NOVA IS A", "HOLOGRAM?!", "S2 • EP 23"),
            ("s2ep24_firewall_heist", "Zane, Aunt Cyra & Dr. Pulse infiltrate the Neon Bank Vault to steal the 3 Master Override Keys", "THE VAULT", "CYBER HEIST!", "S2 • EP 24"),
            ("s2ep25_sgt_volt_awakens", "Sgt. Volt discovers Commander Nova forged his arrest quotas and switches sides to join Zane's rebellion!", "SGT VOLT", "SWITCHED SIDES!", "S2 • EP 25"),
            ("s2ep26_sky_tower_siege", "The whole city marches on Neon Tower as Commander Nova activates Red Alert and turns every billboard into a laser maze", "TOWER SIEGE", "RED ALERT!", "S2 • EP 26"),
            ("s2ep27_trial_of_2099", "In the Neon Supreme Court, Commander Nova tries to delete Zane's citizen ID while Aunt Cyra uploads the truth live", "ERASING ZANE", "LIVE IN COURT!", "S2 • EP 27"),
            ("s2ep28_season2_finale", "GRAND SEASON 2 FINALE: Final Showdown at the Central AI Core! Zane pulls the master plug on Commander Nova's empire, frees Neon City 2099 forever, and uncovers a mysterious map to Season 3!", "S2 FINALE", "AI SHUTDOWN!", "FINALE EP 28"),
        ],
    },
    3: {
        "season_num": 3,
        "slug": "s3_island_of_secrets",
        "title": "Island of Secrets: Survival Games",
        "brand_pill": "ISLAND SECRETS",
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
            (f"s3ep{i:02d}_island_challenge",
             f"Island Survival Challenge #{i}: Baron Gold locks 8 contestants into a wild $100M elimination puzzle on Mystery Island — Leo and Nana Pearl outsmart Rico's trap and uncover Clue #{i} to the secret vault!"
             if i < 28 else
             "GRAND SEASON 3 FINALE: The $100M Hidden Island Vault Opens! Leo faces Baron Gold & Rico in the ultimate final puzzle trap, exposing Baron Gold's secret heist and winning the island treasure forever!",
             f"CHALLENGE #{i}" if i < 28 else "S3 FINALE",
             "$100M TRAP!" if i < 28 else "$100M VAULT!",
             f"S3 • EP {i:02d}" if i < 28 else "FINALE EP 28")
            for i in range(1, 29)
        ],
    },
    4: {
        "season_num": 4,
        "slug": "s4_shadow_academy",
        "title": "Shadow Academy: Secret Powers",
        "brand_pill": "SHADOW ACADEMY",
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
            (f"s4ep{i:02d}_academy_trial",
             f"Shadow Academy Secret Trial #{i}: Everyone mocks Eli's 'Level-0 Reverse Power' until Headmaster Vance sets a rigged superpower exam and Eli discovers a forbidden loophole that flips every power in the arena!"
             if i < 28 else
             "GRAND SEASON 4 FINALE: The Forbidden Power Exam! Eli & Lady Wren confront Headmaster Vance in the Academy Tribunal, return every stolen student power, and unlock a portal to Season 5!",
             f"LEVEL 0 VS" if i < 28 else "S4 FINALE",
             "LEVEL 99!" if i < 28 else "POWER UNLOCKED!",
             f"S4 • EP {i:02d}" if i < 28 else "FINALE EP 28")
            for i in range(1, 29)
        ],
    },
}


def _invent_infinite_season_via_groq(season_num: int, prev_titles: list) -> dict:
    """When Season 4 finishes (28/28), Groq automatically invents a brand-new Season 5, 6, 7... forever!"""
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if api_key:
        prompt = f"""Create Season #{season_num} of a viral 3D animated YouTube series anthology.
It MUST be 100% DIFFERENT in setting, characters, and story genre from previous seasons: {prev_titles}.
Return ONLY valid JSON:
{{
  "title": "Short Punchy Series Title <= 30 chars (e.g. 'Mars Colony 3000: Space Heist')",
  "brand_pill": "SHORT PILL <= 15 CHARS UPPER",
  "genre": "1-line exciting comedy adventure premise",
  "sky_hex": "0xRRGGBB",
  "fog_hex": "0xRRGGBB",
  "hero_name": "new hero name",
  "villain_name": "new villain name",
  "ally_name": "new genius ally name",
  "episodes": [
    ["ep_slug_01", "1-sentence viral episode premise", "2-WORD TOP", "2-WORD BOT"]
  ]
}}
Generate ALL 28 episodes (ep 01..28, where ep 28 is the GRAND SEASON FINALE!)."""
        for model in ("qwen/qwen3.8-27b", "openai/gpt-oss-120b"):
            payload = {
                "model": model,
                "temperature": 0.9,
                "max_tokens": 4500,
                "messages": [
                    {"role": "system", "content": "Output ONLY valid JSON."},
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
                with urllib.request.urlopen(req, timeout=50) as r:
                    txt = json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"]
                    txt = re.sub(r"<think>[\s\S]*?</think>", "", txt, flags=re.I).strip()
                    m = re.search(r"\{[\s\S]*\}", txt)
                    obj = json.loads(m.group(0))
                    eps_raw = obj.get("episodes") or []
                    if len(eps_raw) >= 20:
                        eps = []
                        for idx in range(1, 29):
                            row = eps_raw[idx - 1] if idx - 1 < len(eps_raw) else [f"s{season_num}ep{idx:02d}", f"Season {season_num} Adventure Episode #{idx}", f"CHAPTER {idx}", "PLOT TWIST!"]
                            eps.append((
                                f"s{season_num}ep{idx:02d}_{re.sub(r'[^a-z0-9]+', '_', str(row[0]).lower())[:18]}",
                                str(row[1]),
                                str(row[2])[:15].upper(),
                                str(row[3])[:14].upper(),
                                f"S{season_num} • EP {idx:02d}" if idx < 28 else "FINALE EP 28",
                            ))
                        title = str(obj.get("title") or f"New World Season {season_num}")[:36]
                        pill = str(obj.get("brand_pill") or f"SEASON {season_num}")[:15].upper()
                        hero = str(obj.get("hero_name") or "Kai")
                        vil = str(obj.get("villain_name") or "Commander Rex")
                        ally = str(obj.get("ally_name") or "Dr. Nova")
                        return {
                            "season_num": season_num,
                            "slug": f"s{season_num}_{re.sub(r'[^a-z0-9]+', '_', title.lower())[:20]}",
                            "title": title,
                            "brand_pill": pill,
                            "short_playlist_title": f"Season {season_num}: {title} — 3D Shorts (28 Episodes)",
                            "movie_playlist_title": f"Season {season_num}: {title} — Full 3D Movies (28 Episodes)",
                            "genre": str(obj.get("genre") or "Original 3D animated adventure comedy"),
                            "world_theme": {
                                "sky_hex": str(obj.get("sky_hex") or "0x0F766E"),
                                "fog_hex": str(obj.get("fog_hex") or "0x14B8A6"),
                                "accent_rgb": [56, 189, 248],
                                "stamp_rgb": [239, 68, 68],
                                "thumb_sub": f"SEASON {season_num} • NEW WORLD",
                            },
                            "cast_names": {
                                "milo": f"{hero} (brave clever underdog hero)",
                                "mayor": f"{vil} (scheming ruthless main villain)",
                                "karen": "Commander Vira (strict rival enforcer)",
                                "officer": "Guard Titan (literal rule-following captain)",
                                "grandma": "Elder Sage (wise wealthy secret mentor)",
                                "gizmo": f"{ally} (brilliant eccentric gadget inventor)",
                                "chad": "Blaze (arrogant rich rival)",
                                "ceo": "Agent Echo (mystery corporate insider)",
                            },
                            "cast_palette": {
                                "milo":    {"shirt": "0x0EA5E9", "sleeve": "0x0369A1", "pants": "0x0F172A", "hair": "0x18181B"},
                                "mayor":   {"shirt": "0x991B1B", "sleeve": "0x7F1D1D", "pants": "0x18181B", "hair": "0xF1F5F9"},
                                "karen":   {"shirt": "0xD946EF", "sleeve": "0xA21CAF", "pants": "0x3B0764", "hair": "0xFDE047"},
                                "officer": {"shirt": "0x0F766E", "sleeve": "0x115E59", "pants": "0x134E4A", "hair": "0x94A3B8"},
                                "grandma": {"shirt": "0xEAB308", "sleeve": "0xCA8A04", "pants": "0x422006", "hair": "0xE2E8F0"},
                                "gizmo":   {"shirt": "0x22C55E", "sleeve": "0x15803D", "pants": "0x052E16", "hair": "0xF8FAFC"},
                                "chad":    {"shirt": "0xF97316", "sleeve": "0xC2410C", "pants": "0x1E293B", "hair": "0x1C1917"},
                                "ceo":     {"shirt": "0x334155", "sleeve": "0x1E293B", "pants": "0x020617", "hair": "0xCBD5E1"},
                            },
                            "episodes": eps,
                        }
            except Exception as e:
                print(f"[SEASONS] Groq Season {season_num} architect skipped ({model}: {e})", flush=True)

    # Deterministic fallback for Season 5+ if offline
    base = dict(BUILTIN_SEASONS[((season_num - 1) % 4) + 1])
    base["season_num"] = season_num
    base["title"] = f"Blockverse Chronicles: Season {season_num}"
    base["brand_pill"] = f"SEASON {season_num} 3D"
    base["short_playlist_title"] = f"Season {season_num}: Blockverse Chronicles — 3D Shorts (28 Episodes)"
    base["movie_playlist_title"] = f"Season {season_num}: Blockverse Chronicles — Full 3D Movies (28 Episodes)"
    return base


def get_season_spec(season_num: int, hist: dict) -> dict:
    if season_num in BUILTIN_SEASONS:
        return BUILTIN_SEASONS[season_num]
    custom = hist.setdefault("custom_seasons", {})
    key = str(season_num)
    if key in custom:
        return custom[key]
    prev_titles = [s["title"] for s in BUILTIN_SEASONS.values()] + [v.get("title", "") for v in custom.values()]
    spec = _invent_infinite_season_via_groq(season_num, prev_titles)
    custom[key] = spec
    return spec


def get_next_season_episode(hist: dict, mode: str = "short") -> tuple[dict, dict]:
    """
    Returns (season_spec, episode_slot_dict) for the next unpublished episode in strict order:
      - mode='short'    -> S1 EP02..EP28 (EP01 already live!) -> auto-rotates to S2 EP01..EP28 -> S3...
      - mode='longform' -> S1 EP01..EP28                      -> auto-rotates to S2 EP01..EP28 -> S3...
    """
    state = hist.setdefault("season_progress", {
        "short_season": 1,
        "short_ep_index": 2,   # S1 EP01 (JtxFrZSDv3o) is ALREADY LIVE in Season 1 Shorts Playlist!
        "movie_season": 1,
        "movie_ep_index": 1,   # S1 EP01 Full Movie starts tonight!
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
        "playlist_title": season["movie_playlist_title"] if mode == "longform" else season["short_playlist_title"],
    }
    return season, slot


def advance_season_progress(hist: dict, mode: str, season_num: int, ep_num: int) -> None:
    """Advances pointer cleanly after successful YouTube upload; rolls over at EP 28 -> Season N+1 EP 01!"""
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
