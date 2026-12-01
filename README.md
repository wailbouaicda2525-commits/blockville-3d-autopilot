# 🎬 WATCH BLOCK VILLE — Permanent YouTube Shorts Autopilot

Automated end-to-end 3D voxel-cartoon production and direct YouTube publishing engine for **Watch Block Ville**.

## Permanent publication policy
- **Exactly 2 YouTube Shorts per day, indefinitely.**
- Shorts only: the long-form and complete-season movie workflows are disabled and also fail closed in workflow code.
- Each vertical Short runs at least 62.5 seconds and receives a professional 9:16 frame-zero miniature.
- The two daily Shorts are scheduled exactly eight hours apart in US daytime/peak windows, with one shared organic timing shift.
- Facebook also publishes exactly **2 Reels/day**, permanently, on independent slots eight hours apart.
- YouTube and Facebook keep separate history pointers and never cross-post.
- Story progression continues across seasons, so both daily systems have no finite campaign end date.

## TikTok: one episode every 4–5 hours, at a random minute (single-frame clean cover)
- **Cadence:** `.github/workflows/blockville_tiktok_4h.yml` wakes every 30 minutes
  and `blockville_cadence.py` publishes **one TikTok episode randomly between 4 h
  and 5 h after the previous one** — never faster than 4 h, never slower than the
  5 h ceiling (a missed run books an honest late recovery instead of stopping).
  The stream restarts at **S1 EP01**. Ledger: `state/blockville_tiktok_4h_history.json`.
- **Why 30-minute wakeups:** runs inside the 4 h floor exit in seconds without
  installing anything; the run that opens the 4 h–5 h window sleeps a random
  amount and lands the post inside it, so the grid never shows a machine pattern.
- **Cover:** `blockville_cover_clean.py` renders the owner's clean poster —
  the real 3D frame, one thin inset frame, small brand line, one huge name in the
  violet house palette (`clean-poster-v1`). No badges, pills or emoji.
- **Frame zero trick:** `blockville_frame_zero.py` bakes the poster as
  **exactly one frame at `0.000 s` (`1/30 s`)** and pins `thumbnailOffset = 0`,
  so the platform shows the cover while the live scene and audio start on the
  next frame — the miniature is never perceived as a static intro.
  `verify_single_frame_cover()` decodes the finished MP4 and fails closed if the
  poster holds more than one frame.
- **Isolation:** since 2026-12-01 the unified YouTube/Facebook run hands TikTok
  over (`BLOCKVILLE_SOCIAL_TIKTOK_HANDOFF=1`), so the 4-hourly stream is the only
  TikTok publisher and covers never collide (`clean-poster-v1` recipes are
  unique per episode and fingerprint-checked against every ledger).
- Manual dry run: `gh workflow run blockville_tiktok_4h.yml -f mode=dry-run`
  (renders, bakes and verifies, posts nothing).
- Immediate publication (owner override of the 4h–5h window):
  `gh workflow run blockville_tiktok_4h.yml -f mode=live -f force=true`.
- Inspect the next randomized slot locally: `python3 blockville_cadence.py`.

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

## Scheduling authority
The YouTube workflow is invoked once daily through **cron-job.org** using GitHub `workflow_dispatch` with `count=2`; one run uploads both Shorts and YouTube `publishAt` keeps them eight hours apart. The Facebook workflow is invoked at `15:05` and `23:05 UTC`, publishing one isolated Reel per run for the same permanent two-per-day, eight-hour policy.
