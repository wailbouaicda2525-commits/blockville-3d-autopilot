# cron-job.org triggers, owned from the repository

This is the owner's proven pattern from `last-map-standing-v22`, applied here: a
GitHub workflow talks to the cron-job.org API and **upserts** the external jobs,
so the trigger setup is versioned in git instead of living in a browser tab.

## What gets created

| cron-job.org job | Dispatches | Schedule (UTC) |
|---|---|---|
| `Blockville • TikTok 4-5h trigger` | `blockville_tiktok_4h.yml` | every 15 min at `:02 :17 :32 :47` |
| `Blockville • YouTube Shorts 4-5h trigger` | `blockville_youtube_4h.yml` | every 15 min at `:05 :20 :35 :50` |
| `Blockville • SEO localize (daily)` | `retroactive_multilang_seo.yml` | daily at `09:42` |
| `Blockville • Apex watchdog` | `v30_apex_watchdog.yml` | daily at `09:37` and `21:37` |

Every job POSTs the same body:

```json
{"ref": "main", "inputs": {"mode": "live", "force": "false"}}
```

`mode=live` is re-checked **inside** the workflow with `blockville_cadence.py`, so
a 15-minute ping can never publish faster than the owner's 4 h floor — an
off-window ping finishes in about 20 seconds and publishes nothing. `force` is
never sent; `assert_safe()` in the sync script refuses to register a job that
would.

## One-time setup (owner)

1. **cron-job.org API key** — console.cron-job.org → Settings → API key.
2. **GitHub fine-grained PAT** — this repository only, permission
   **Actions: Read and write**, nothing else.
3. Add both as repository secrets (*Settings → Secrets and variables → Actions*):

   | Secret | Value |
   |---|---|
   | `CRONJOB_API_KEY` | the cron-job.org API key |
   | `GH_MONITOR_PAT` | the fine-grained PAT |

   Rotate the API key if it was ever pasted into a chat or a screen share.

## Run the sync

```bash
gh workflow run sync_cronjob_org.yml --ref main -f confirm=SYNC_CRONJOB_ORG -f mode=sync
```

Report-only (no changes):

```bash
gh workflow run sync_cronjob_org.yml --ref main -f confirm=VERIFY_CRONJOB_ORG -f mode=verify_only
```

Locally, without any secret or network:

```bash
python3 sync_cronjob_org.py --dry-run
```

The run prints the plan, upserts by **exact title** (so re-running is
idempotent), deletes duplicate titles, verifies that exactly one *enabled* job
exists per trigger, and writes a sanitized receipt to
`state/cronjob_org_sync_receipt.json` — it contains no token, ever.

