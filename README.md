# 🎬 WATCH BLOCK VILLE — Permanent YouTube Shorts Autopilot

Automated end-to-end 3D voxel-cartoon production and direct YouTube publishing engine for **Watch Block Ville**.

## Permanent publication policy (owner, 2026-12-03)
- **Three videos a day per platform, on US Eastern time: 08:00 · 12:30 · 19:00 ET.**
  That is the morning, the lunch break and the dinner window of the American
  audience; daylight saving is handled automatically (`America/New_York`).
  → 13:00 · 17:30 · 00:00 UTC in winter.
- **Two independent streams, each on those three slots:**
  **YouTube Shorts** and **TikTok**. Each owns its own ledger, its own episode
  pointer and its own clock — the phase difference between them is irrelevant,
  and neither ever waits for the other.
- **TikTok never stops:** `blockville_tiktok_4h.yml` keeps publishing its own
  sequence (S1 EP01, EP02, …) three times a day at 08:00, 12:30 and 19:00 US Eastern time.
- **YouTube runs alone:** `blockville_youtube_4h.yml` continues from the next
  unpublished episode in its own ledger (the Dec 1 bridge left it at S1 EP07, so
  EP08 is next) and then keeps going on the same three-a-day rhythm.
- **Facebook is disabled** for good: every Facebook entry point fails closed
  (`blockville_shorts_only.assert_facebook_enabled`, override only via
  `BLOCKVILLE_FACEBOOK_ENABLED=1`, never set by any workflow), and the old
  unified 3-then-4 daily cross-post workflow is retired.
- Shorts only: the long-form and complete-season movie workflows are disabled and also fail closed in workflow code.
- Each vertical Short runs at least 62.5 seconds, is validated against the
  official spec of the platform it is going to, and receives a never-reused
  professional miniature (9:16 cover + 1280x720 YouTube thumbnail).
- Story progression continues across seasons, so neither stream has a finite end date.

## YouTube Shorts: its own independent three-a-day stream (US Eastern slots)
- **Cadence:** `.github/workflows/blockville_youtube_4h.yml` is pinged every 15
  minutes by cron-job.org and `blockville_cadence.py` publishes **one Short per
  slot — 08:00, 12:30 and 19:00 ET**. A ping between slots exits in ~10 seconds.
  A missed slot is caught up once (never two at the same time: a 3 h minimum gap
  is enforced).
- **Independent ledger:** the planner anchors on the real YouTube publication
  history in `state/blockville_social_history.json`, so YouTube continues from
  its own next unpublished episode and never borrows TikTok's counter.
- **No Facebook:** the run publishes YouTube only; requesting anything else fails
  closed in `blockville_social_episode.resolve_platform_cap`.
- **Same miniature law:** a brand-new 9:16 cover is generated per episode
  (fingerprint-gated against every published miniature), and the upload also
  carries the official 1280x720 thumbnail.
- Dry run (renders, gates, proves the spec, uploads nothing — and carries no
  YouTube credentials at all):
  `gh workflow run blockville_youtube_4h.yml -f mode=dry-run`.

## TikTok: three episodes a day on US Eastern slots (single-frame clean cover)
- **Cadence:** `.github/workflows/blockville_tiktok_4h.yml` is pinged every 15
  minutes and publishes **one TikTok episode per slot — 08:00, 12:30 and 19:00 ET**.
  Ledger: `state/blockville_tiktok_4h_history.json`.
- **Why 15-minute pings:** the post lands a few minutes after its slot, and a ping
  that arrives between slots costs ~10 seconds and uploads nothing.
- **Cover — generated, never a rotating template:** `blockville_cover_clean.py`
  builds each poster from a continuous genome (structure, title position,
  alignment, accent line, hue, grading, zoom, framing, inset, type scale,
  decorations) keyed by season + episode + slug + a nonce (`clean-poster-v2`).
  There is **no template cycle**: the publisher regenerates with a new nonce until
  the perceptual fingerprint is clearly unlike **every** cover ever published
  (house margin 0.88, fail closed after 16 attempts), so no miniature ever
  resembles its siblings — indefinitely.
- **Season + episode are written on every poster** (`S1 · EP 04` chip plus a
  `SEASON 1 • EPISODE 04` microline) and in the ledger, receipt and caption.
- **Frame zero trick:** `blockville_frame_zero.py` bakes the poster as
  **exactly one frame at `0.000 s` (`1/30 s`)** and pins `thumbnailOffset = 0`,
  so the platform shows the cover while the live scene and audio start on the
  next frame — the miniature is never perceived as a static intro.
  `verify_single_frame_cover()` decodes the finished MP4 and fails closed if the
  poster holds more than one frame.
- **Isolation:** since 2026-12-01 TikTok is published only by this stream, and
  YouTube has its own separate three-a-day stream; covers are fingerprint-checked
  against every ledger of every platform.
- Manual dry run: `gh workflow run blockville_tiktok_4h.yml -f mode=dry-run`
  (renders, bakes and verifies, posts nothing).
- Immediate publication (owner override of the 4h–5h window):
  `gh workflow run blockville_tiktok_4h.yml -f mode=live -f force=true`.
- Inspect the next randomized slot locally: `python3 blockville_cadence.py`.

## Platform specs — Shorts · Reels · TikTok only
One vertical master is rendered once and **validated against each platform's
official measurements** before any upload (`blockville_platform_specs.py`,
fail closed):

| Platform | Frame | Duration | Cover / thumbnail | Text limit |
|---|---|---|---|---|
| **TikTok** | 1080x1920 (9:16), ≤4 GB | 3 s – 10 min | 1080x1920 cover, `thumbnailOffset = 0` | caption ≤ 2200 |
| **YouTube Shorts** | 1080x1920 (9:16) | 60 s – 3 min (Shorts) | 1280x720 (16:9) JPEG/PNG ≤ 2 MB | title ≤ 100, description ≤ 5000 |
| **Facebook Reels** *(disabled)* | 1080x1920 (9:16), ≤4 GB | 3 s – 90 s | 1080x1920 cover | caption ≤ 2200 |

The shared render target is **62.5 s – 88 s at 1080x1920 / 30 fps**, so one
master satisfies all three platforms (the audio engine tightens inter-beat
breaths instead of exceeding the ceiling). The YouTube upload receives the
1280x720 thumbnail; Facebook and TikTok receive the native vertical cover.

## Long-form is disabled
`blockville_shorts_only.assert_shorts_only()` guards every long-form entry point
(`run_daily_blockville --mode longform`, `season_complete_movie.py`,
`longform_director_v1.generate_longform_movie`) and the two long-form workflows
fail closed on their first step. Only `BLOCKVILLE_LONGFORM_ENABLED=1` (never set
by any workflow) can bypass it.

## Original IP and cast
- **Hero:** `MILO` (crimson/white American varsity letterman jacket, backward teal cap, cheek band-aid, expressive cartoon eyes).
- **Supporting cast:** `Chad`, `Mayor Sterling`, `Officer Brick`, `Grandma Bess`, `Karen`, `Professor Gizmo`, and `CEO Vex`.
- Original 3D American sets, dynamic lip-sync, projected counters, visual comedy effects, captions, and recurring season progression.

## Required GitHub repository secrets
1. `YOUTUBE_CLIENT_ID`
2. `YOUTUBE_CLIENT_SECRET`
3. `YOUTUBE_REFRESH_TOKEN`
4. `GROQ_API_KEY`
5. `GEMINI_API_KEY` (optional backup)
6. `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` (optional status reports)

## cron-job.org triggers, owned from the repo
`sync_cronjob_org.py` + `.github/workflows/sync_cronjob_org.yml` upsert the
external cron jobs through the cron-job.org API (the owner's proven pattern),
so the triggers are versioned in git. Every job dispatches `mode=live,
force=false`, which the workflow re-checks against the 4 h–5 h window.
Setup, secrets and the run command: [`docs/cronjob-org-setup.md`](docs/cronjob-org-setup.md).

## 20 voices + 20 montage templates
`blockville_variety.py` ships **20 voice packs** (a complete cast each: milo, chad, mayor, officer, ceo,
gizmo, karen, grandma) and **20 montage templates** (shot rhythm, VFX accents, badge style, pacing).

They are dealt like a shuffled deck: all 20 are used once before anything repeats, a new deck never
starts with the pack that just played, and the voice and the edit rotate independently — 400 possible
combinations before a repeat. The assignment for an episode is stored in `state/blockville_variety.json`,
so the same episode keeps its voice and its edit (a retry never re-rolls them), and both platforms render
the same look for the same episode.

## One episode, one publication, one script
Three independent defences keep a single episode from reaching the channel twice:

1. **Fresh ledger** — each stream run re-syncs `state/` to `origin/main` before planning
   (`actions/checkout` otherwise hands a queued run the commit of the ping that queued it).
2. **Episode identity** — `blockville_social_policy.assert_episode_not_published()` refuses to
   render `S1 EP11` when a *published* row for `S1 EP11` already exists. The old guard compared
   `social_slot`, which is a new timestamp on every run, so it could never match.
3. **Script cache** — `state/blockville_story_cache.json` stores the LLM script per episode, so
   EP11 is always the same story. Without it, two runs invented two different scripts under the
   same episode number.

Partial rows (a render that died before the upload) still resume, so a crash never freezes the stream.

## Scheduling authority
**cron-job.org is the first and main trigger.** `sync_cronjob_org.py` +
`.github/workflows/sync_cronjob_org.yml` own the two external jobs through the
cron-job.org API (they dispatch `blockville_tiktok_4h.yml` and
`blockville_youtube_4h.yml` every 15 minutes with `mode=live, force=false`), so
the stream workflows decide with `blockville_cadence.py` whether their 4 h–5 h
window is open. An off-window ping renders nothing and exits in ~20 s.

GitHub's own `schedule:` entries stay as a harmless backup, but they have never
fired on this repository. Setup: [`docs/cronjob-org-setup.md`](docs/cronjob-org-setup.md).

