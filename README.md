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
