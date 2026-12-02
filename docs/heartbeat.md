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

## Guards against a runaway chain
A first live test with a 12-minute link spawned a new link every minute — the
handoff margin (20 min) was longer than the whole budget. Fixed and now covered by
tests:

| Guard | Behaviour |
|---|---|
| **Minimum link length** | a link shorter than **1 h** refuses to chain (override with `--allow-short-links`, tests only) |
| **Scaled margin** | the handoff margin is `min(20 min, budget/6)`, so short links never hand over immediately |
| **Duplicate-link check** | before dispatching, the link asks GitHub for other `in_progress` **and** `queued` heartbeat runs; if any exist it does not chain |
| **Kill switch** | `BLOCKVILLE_HEARTBEAT=off` stops the running link and the next one |
| **`--no-handoff` / `--checks N`** | bounded manual tests |

## Re-seeding when the chain dies
`blockville_ensure_chain.py` runs as the **last step** of the two workflows whose
daily crons do fire on this repository
(`retroactive_multilang_seo.yml` at 09:40 and `v30_apex_watchdog.yml` at
09:35/21:35). If **no** heartbeat link is `in_progress` or `queued`, it dispatches
one. The kill switch still wins: with `BLOCKVILLE_HEARTBEAT=off` nothing is
re-seeded.

That gives three independent layers:

| Layer | Clock | Role |
|---|---|---|
| Stream workflow | `13 * * * *` / `17 * * * *` (+2 windows) | publish when due (rarely fires today) |
| Heartbeat chain | self-dispatch, 5 h links, 15 min checks | the real 24/7 clock |
| Re-seed step | daily crons of SEO/V30 workflows | resurrects a dead chain |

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
