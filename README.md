# 🎬 WATCH BLOCK VILLE — Permanent YouTube Shorts Autopilot

Automated end-to-end 3D voxel-cartoon production and direct YouTube publishing engine for **Watch Block Ville**.

## Permanent publication policy (owner, 2026-12-01)
- **Two independent streams, both on a random 4 h–5 h cadence:**
  **YouTube Shorts** and **TikTok**. Each owns its own ledger, its own episode
  pointer and its own clock — the phase difference between them is irrelevant,
  and neither ever waits for the other.
- **TikTok never stops:** `blockville_tiktok_4h.yml` keeps publishing its own
  sequence (S1 EP01, EP02, …) every 4–5 hours.
- **YouTube runs alone:** `blockville_youtube_4h.yml` continues from the next
  unpublished episode in its own ledger (the Dec 1 bridge left it at S1 EP07, so
  EP08 is next) and then keeps going at the same 4–5 hour rhythm.
- **Facebook is disabled** for good: every Facebook entry point fails closed
  (`blockville_shorts_only.assert_facebook_enabled`, override only via
  `BLOCKVILLE_FACEBOOK_ENABLED=1`, never set by any workflow), and the old
  unified 3-then-4 daily cross-post workflow is retired.
- Shorts only: the long-form and complete-season movie workflows are disabled and also fail closed in workflow code.
- Each vertical Short runs at least 62.5 seconds, is validated against the
  official spec of the platform it is going to, and receives a never-reused
  professional miniature (9:16 cover + 1280x720 YouTube thumbnail).
- Story progression continues across seasons, so neither stream has a finite end date.

## YouTube Shorts: its own independent 4–5 hour stream
- **Cadence:** `.github/workflows/blockville_youtube_4h.yml` wakes every 30
  minutes and `blockville_cadence.py` publishes **one YouTube Short randomly
  between 4 h and 5 h after the previous upload** (hard 4 h floor, hard 5 h
  ceiling, honest late recovery when a run is missed).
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

## TikTok: one episode every 4–5 hours, at a random minute (single-frame clean cover)
- **Cadence:** `.github/workflows/blockville_tiktok_4h.yml` wakes every 30 minutes
  and `blockville_cadence.py` publishes **one TikTok episode randomly between 4 h
  and 5 h after the previous one** — never faster than 4 h, never slower than the
  5 h ceiling (a missed run books an honest late recovery instead of stopping).
  The stream restarts at **S1 EP01**. Ledger: `state/blockville_tiktok_4h_history.json`.
- **Why 30-minute wakeups:** runs inside the 4 h floor exit in seconds without
  installing anything; the run that opens the 4 h–5 h window sleeps a random
  amount and lands the post inside it, so the grid never shows a machine pattern.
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
  YouTube has its own separate 4–5 hourly stream; covers are fingerprint-checked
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

## Heartbeat (the 24/7 clock)
`.github/workflows/blockville_heartbeat.yml` + `blockville_heartbeat.py` keep one
link alive at all times: every ~15 minutes the link re-fetches `origin/main`,
runs `blockville_watchdog.py`, and — when it is ~5 h old — dispatches a fresh
link. Nothing depends on GitHub's scheduler except a `41 */5 * * *` re-seed.
Stop it with the repository variable `BLOCKVILLE_HEARTBEAT=off`.
Details: [`docs/heartbeat.md`](docs/heartbeat.md).

## Publish watchdog (safety net)
`.github/workflows/blockville_publish_watchdog.yml` runs hourly (minute 29) and
calls `blockville_watchdog.py`: it reads both ledgers and, for any stream whose
last published episode is older than the **5 h ceiling**, dispatches that
stream's own workflow with `mode=live`. The stream still applies its randomized
4 h–5 h planner, so the watchdog can unstick a starved stream but can never
publish faster than the 4 h floor. It is a backstop for GitHub's scheduler, not
the primary clock.

## Scheduling authority (and its one known weakness)

GitHub Actions is the only publisher. Both streams are self-gating: each run asks
`blockville_cadence.py` whether **its own** window is open, and runs that are not
due exit in seconds without installing anything. The published minute stays
random inside the 4 h–5 h window; a wakeup that arrives after the 5 h ceiling
publishes immediately (late recovery) instead of silently stopping.

**Measured on 2026-12-01:** GitHub silently dropped the old `*/30` cron pair —
zero scheduled runs all day, only manual dispatches — while the daily crons fired
with 30 min–3 h delay. That is why the two streams now use plain **hourly** crons
(`13 * * * *` for TikTok, `17 * * * *` for YouTube, plus two extra windows each),
and why both workflows print a `::warning::` when a stream is overdue.

If GitHub starves the schedule again, the window is only ever missed until the
next tick; nothing drifts permanently, because the ledger timestamp is the only
input to the cadence. For a hard guarantee, point an external trigger
(**cron-job.org** — the owner's choice — or UptimeRobot) at the two workflows. A
15-minute heartbeat is safe: `mode=live` is re-checked inside the workflow, so a
ping outside the 4 h–5 h window renders nothing, publishes nothing and exits in
about 20 seconds. Full step-by-step recipe:
[`docs/external-trigger-cron-job-org.md`](docs/external-trigger-cron-job-org.md).

```bash
# TikTok — publish only if the 4-5h window is open (recommended every 30 min)
curl -X POST -H "Authorization: Bearer $GH_PAT" \
  -H "Accept: application/vnd.github+json" \
  https://api.github.com/repos/OWNER/REPO/actions/workflows/blockville_tiktok_4h.yml/dispatches \
  -d '{"ref":"main","inputs":{"mode":"live"}}'

# YouTube — same idea
curl -X POST -H "Authorization: Bearer $GH_PAT" \
  -H "Accept: application/vnd.github+json" \
  https://api.github.com/repos/OWNER/REPO/actions/workflows/blockville_youtube_4h.yml/dispatches \
  -d '{"ref":"main","inputs":{"mode":"live"}}'
```

`mode=live` honours the 4 h floor: the workflow re-runs `blockville_cadence.py`
and a dispatch that lands too early exits without publishing (verified
2026-12-01: a `mode=live, force=false` ping outside the window finishes in ~25 s
with zero uploads). To publish this second, send `"force":"true"`; `mode=dry-run`
renders and proves the spec but never uploads.
