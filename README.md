# 🎬 WATCH BLOCK VILLE — Permanent YouTube Shorts Autopilot

Automated end-to-end 3D voxel-cartoon production and direct YouTube publishing engine for **Watch Block Ville**.

## Permanent publication policy
- **Exactly 2 YouTube Shorts per day, indefinitely.**
- Shorts only: the long-form and complete-season movie workflows are disabled and also fail closed in workflow code.
- Each vertical Short runs at least 62.5 seconds and receives a professional 9:16 frame-zero miniature.
- The two daily Shorts are scheduled roughly four hours apart in US daytime/peak windows, with small organic timing variation.
- YouTube is isolated from the independent Facebook Reels workflow.
- Story progression continues across seasons, so the daily system has no finite campaign end date.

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
The workflow `.github/workflows/blockville_youtube_autopilot.yml` is invoked once daily through **cron-job.org** using GitHub `workflow_dispatch` with `count=2`. One run renders and uploads both Shorts, while YouTube `publishAt` keeps their public release times separated.
