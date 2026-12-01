# Reliable triggering with an external scheduler (cron-job.org)

GitHub's own `schedule:` trigger is best-effort: on busy minutes it delays or
silently drops runs. On 2026-12-01 **not a single scheduled run of the TikTok or
YouTube stream fired** — both episodes that day had to be dispatched by hand.

The fix is a dumb, reliable external heartbeat that pings GitHub every few
minutes. The workflows stay self-gating, so a heartbeat can never publish faster
than the owner's 4 h–5 h window.

## How the gate works

| Trigger | `due` | Publishes? |
|---|---|---|
| `schedule` (GitHub cron) | from `blockville_cadence.py` | only inside the 4 h–5 h window |
| `workflow_dispatch` `mode=live` | from `blockville_cadence.py` | only inside the window |
| `workflow_dispatch` `mode=live` + `force=true` | always | immediately (owner override) |
| `workflow_dispatch` `mode=dry-run` | always | never (render + spec proof only) |

So an external pinger should always use **`mode=live`** and **`force=false`**.

## Two jobs to create in cron-job.org

Both jobs: **enabled**, **every 15 minutes**, method **POST**, and the header

```
Authorization: Bearer <FINE_GRAINED_PAT>
Accept: application/vnd.github+json
X-GitHub-Api-Version: 2022-11-28
```

The token is a GitHub fine-grained personal access token limited to
`wailbouaicda2525-commits/blockville-3d-autopilot` with **Actions: Read and write**
(and *nothing* else). Store it in cron-job.org's *Advanced → Headers* field — never
in the repository.

### Job 1 — TikTok stream

- URL: `https://api.github.com/repos/wailbouaicda2525-commits/blockville-3d-autopilot/actions/workflows/blockville_tiktok_4h.yml/dispatches`
- Body (`Content-Type: application/json`):

```json
{"ref": "main", "inputs": {"mode": "live", "force": "false"}}
```

- Expected answer: `204 No Content` (a run was queued; it exits in ~20 s when the
  window is closed).

### Job 2 — YouTube Shorts stream

- URL: `https://api.github.com/repos/wailbouaicda2525-commits/blockville-3d-autopilot/actions/workflows/blockville_youtube_4h.yml/dispatches`
- Body:

```json
{"ref": "main", "inputs": {"mode": "live", "force": "false"}}
```

## Same thing from a shell

```bash
export GH_DISPATCH_TOKEN=...   # fine-grained PAT, Actions: write

curl -sS -X POST \
  -H "Authorization: Bearer $GH_DISPATCH_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  -H "X-GitHub-Api-Version: 2022-11-28" \
  https://api.github.com/repos/wailbouaicda2525-commits/blockville-3d-autopilot/actions/workflows/blockville_tiktok_4h.yml/dispatches \
  -d '{"ref":"main","inputs":{"mode":"live","force":"false"}}'

curl -sS -X POST \
  -H "Authorization: Bearer $GH_DISPATCH_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  -H "X-GitHub-Api-Version: 2022-11-28" \
  https://api.github.com/repos/wailbouaicda2525-commits/blockville-3d-autopilot/actions/workflows/blockville_youtube_4h.yml/dispatches \
  -d '{"ref":"main","inputs":{"mode":"live","force":"false"}}'
```

## Why 15 minutes is safe

- The 4 h floor is enforced inside the workflow (`blockville_cadence.py`), not by
  the pinger, so extra pings cost ~20 seconds and publish nothing.
- A ping that lands inside the open window sleeps the random remainder and then
  publishes exactly one episode; the next ping re-reads the fresh ledger.
- `force=true` stays available for an owner "publish now", but the heartbeat
  never sends it.

## Checking that it works

```bash
gh run list --workflow=blockville_tiktok_4h.yml --limit 5   # expect schedule/dispatch rows every 15 min
gh run list --workflow=blockville_youtube_4h.yml --limit 5
```

A healthy setup shows `workflow_dispatch` rows from cron-job.org every 15 minutes
plus one publishing run per window per platform.
