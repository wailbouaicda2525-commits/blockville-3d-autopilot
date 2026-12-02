# The heartbeat: a 24/7 clock that does not depend on GitHub's scheduler

## Why
GitHub's `schedule:` trigger is best-effort. On this repository it failed twice
in two days:

| Date | What happened |
|---|---|
| 2026-12-01 | **Zero** scheduled runs for the TikTok and YouTube streams; EP03 and EP09 needed a manual dispatch. |
| 2026-12-02 | The TikTok stream idled **11.7 h** (S1 EP04) until it was dispatched by hand. |

A *running* workflow can dispatch another workflow with the job's own
`GITHUB_TOKEN` (`actions: write`). That is the clock.

## How it works
`.github/workflows/blockville_heartbeat.yml` keeps exactly **one link** alive:

```
link starts (hours=5, interval=15)
  every ~15 min: git fetch origin/main → blockville_watchdog.py
                 → dispatch a stream's own workflow ONLY if that stream is >5h stale
  after ~5h     : dispatch a fresh link, then exit
```

The dispatched stream still runs `blockville_cadence.py`, so the randomized
**4 h–5 h** window is always the authority: the heartbeat can only unstick a
starved stream, never publish faster than the 4 h floor.

Links are ~5 h because a GitHub job may not run longer than 6 h. The handoff
happens 20 minutes before the budget ends, and `concurrency` keeps one link at a
time. A `41 */5 * * *` cron only **re-seeds** the chain if a handoff ever fails.

## Stopping it
Set the repository variable `BLOCKVILLE_HEARTBEAT=off`
(Settings → Secrets and variables → Actions → **Variables**). The next link
exits without handing over, and the running link stops at its kill-switch check.

To restart: delete the variable (or set it to `on`) and either wait for the
re-seed cron or run once by hand:

```bash
gh workflow run blockville_heartbeat.yml --ref main
```

## Bounded test
```bash
gh workflow run blockville_heartbeat.yml --ref main \
  -f hours=0.05 -f interval_minutes=1 -f no_handoff=true
```
Runs a few checks and stops without chaining.

## Watching it
```bash
gh run list --workflow=blockville_heartbeat.yml --limit 5
gh run list --workflow=blockville_tiktok_4h.yml --limit 5
gh run list --workflow=blockville_youtube_4h.yml --limit 5
```

Healthy: one heartbeat run `in_progress` at all times, plus one publishing run
per stream per 4–5 h window.

## Cost
The repository is **public**, so GitHub-hosted minutes are not billed. Even so,
the chain only does a `git fetch` + a few API calls per 15 minutes.
