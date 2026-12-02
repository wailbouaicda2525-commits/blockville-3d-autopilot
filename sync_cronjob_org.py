#!/usr/bin/env python3
"""Upsert the cron-job.org triggers for the Watch Block Ville streams.

Copied from the owner's proven pattern in ``last-map-standing-v22``
(``sync_cronjob_org_*.py``): a small GitHub workflow owns the external cron
provider through its API, so the whole trigger setup lives in the repository
instead of in a browser tab.

What gets created (idempotent, matched by exact title):

===========================  ===============================  =====================
cron-job.org job             dispatches                        schedule (UTC)
===========================  ===============================  =====================
Blockville • TikTok …        blockville_tiktok_4h.yml          every 15 min (:02,:17,:32,:47)
Blockville • YouTube …       blockville_youtube_4h.yml         every 15 min (:05,:20,:35,:50)
===========================  ===============================  =====================

Every job posts the *same* safe body — ``mode=live``, ``force=false`` — so the
workflow itself still decides with ``blockville_cadence.py`` whether the 4 h–5 h
window is open. The external trigger can therefore only wake a stream up; it can
never publish faster than the owner's floor.

Secrets are read only from GitHub Actions and never printed, logged or written to
the receipt::

    CRONJOB_API_KEY   API key from console.cron-job.org
    GH_MONITOR_PAT    fine-grained PAT, "Actions: write" on this repository only

Usage::

    python3 sync_cronjob_org.py               # create/update jobs + verify
    python3 sync_cronjob_org.py --verify-only # report only, change nothing
    python3 sync_cronjob_org.py --dry-run     # show the plan, no HTTP at all
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

CRON_API = "https://api.cron-job.org"
GITHUB_API = "https://api.github.com"
OWNER = "wailbouaicda2525-commits"
REPO = "blockville-3d-autopilot"
RECEIPT = Path("state/cronjob_org_sync_receipt.json")

SAFE_INPUTS = {"mode": "live", "force": "false"}

# The owner may name the secrets slightly differently; accept the known spellings
# in priority order instead of failing on a naming difference.
CRON_KEY_NAMES = ("CRONJOB_API_KEY", "CRONJOB_ORG_API_KEY", "CRON_JOB_API_KEY", "CRONJOB_KEY")
PAT_NAMES = ("GH_DISPATCH_PAT", "GH_MONITOR_PAT", "DISPATCH_PAT", "GH_PAT")

JOB_SPECS: list[dict] = [
    {
        "title": "Blockville • TikTok 4-5h trigger",
        "workflow": "blockville_tiktok_4h.yml",
        "hours": [-1],
        "minutes": [2, 17, 32, 47],
        "inputs": dict(SAFE_INPUTS),
    },
    {
        "title": "Blockville • YouTube Shorts 4-5h trigger",
        "workflow": "blockville_youtube_4h.yml",
        "hours": [-1],
        "minutes": [5, 20, 35, 50],
        "inputs": dict(SAFE_INPUTS),
    },
    {
        # Housekeeping that used to live on a GitHub cron (now deleted): the daily
        # SEO/localisation pass. It never publishes anything.
        "title": "Blockville • SEO localize (daily)",
        "workflow": "retroactive_multilang_seo.yml",
        "hours": [9],
        "minutes": [42],
        "inputs": {"max_videos": "50", "force": "false"},
    },
    {
        # Housekeeping: apex long-form watchdog, twice a day. Publishes nothing
        # short-form; it only re-points long-form slots.
        "title": "Blockville • Apex watchdog",
        "workflow": "v30_apex_watchdog.yml",
        "hours": [9, 21],
        "minutes": [37],
        "inputs": {"mode": "watchdog"},
        "safe_modes": ["watchdog", "live"],
    },
]

# Workflows outside the publishing family that may still be pinged by cron-job.org.
# They are housekeeping: they cannot upload a Short.
HOUSEKEEPING_WORKFLOWS = {"retroactive_multilang_seo.yml", "v30_apex_watchdog.yml"}

# Any cron-job.org job whose title starts with this and is not in JOB_SPECS is a
# leftover from an older layout and gets deleted by the sync.
MANAGED_PREFIX = "Blockville • "


# --------------------------------------------------------------------------- #
# pure helpers (unit-tested, no network)
# --------------------------------------------------------------------------- #
def dispatch_url(workflow: str) -> str:
    return f"{GITHUB_API}/repos/{OWNER}/{REPO}/actions/workflows/{workflow}/dispatches"


def job_body(spec: dict) -> str:
    """The JSON cron-job.org will POST to GitHub."""
    return json.dumps({"ref": "main", "inputs": spec.get("inputs") or {}}, separators=(",", ":"))


def job_payload(spec: dict, github_pat: str) -> dict:
    return {
        "job": {
            "enabled": True,
            "title": spec["title"],
            "url": dispatch_url(spec["workflow"]),
            "saveResponses": True,
            "requestTimeout": 60,
            "redirectSuccess": False,
            "requestMethod": 1,  # POST
            "schedule": {
                "timezone": "UTC",
                "expiresAt": 0,
                "hours": list(spec["hours"]),
                "mdays": [-1],
                "minutes": list(spec["minutes"]),
                "months": [-1],
                "wdays": [-1],
            },
            "notification": {
                "onFailure": True,
                "onFailureCount": 3,
                "onSuccess": False,
                "onDisable": True,
                "onSslCertExpiry": False,
            },
            "extendedData": {
                "headers": {
                    "Accept": "application/vnd.github+json",
                    "Authorization": f"Bearer {github_pat}",
                    "Content-Type": "application/json",
                    "X-GitHub-Api-Version": "2022-11-28",
                },
                "body": job_body(spec),
            },
        }
    }


def assert_safe(specs: list[dict] | None = None) -> None:
    """Refuse to register anything that could publish without the cadence gate."""
    for spec in specs or JOB_SPECS:
        workflow = spec["workflow"]
        if not workflow.startswith("blockville_") and workflow not in HOUSEKEEPING_WORKFLOWS:
            raise RuntimeError(f"unexpected workflow in cron spec: {workflow}")
        inputs = spec.get("inputs") or {}
        if inputs.get("force") not in (None, "false"):
            raise RuntimeError(f"cron job {spec['title']} must never force a publish")
        allowed_modes = tuple(spec.get("safe_modes") or ("live",))
        if inputs.get("mode") not in (None, *allowed_modes):
            raise RuntimeError(
                f"cron job {spec['title']} must dispatch one of {allowed_modes}"
            )


def plan_job_actions(specs: list[dict], current_jobs: list[dict]) -> list[dict]:
    """Decide create / update / keep for every spec (idempotent by exact title)."""
    plan: list[dict] = []
    for spec in specs:
        matches = [
            job for job in current_jobs
            if str(job.get("title") or "").strip() == spec["title"]
        ]
        if not matches:
            plan.append({"action": "create", "title": spec["title"], "job_id": None})
            continue
        enabled = [job for job in matches if job.get("enabled")]
        primary = (enabled or matches)[0]
        plan.append(
            {
                "action": "update",
                "title": spec["title"],
                "job_id": int(primary["jobId"]),
                "duplicates": [int(job["jobId"]) for job in matches if job is not primary],
            }
        )
    return plan


def sanitized_receipt(entries: list[dict], secrets_used: list[str]) -> dict:
    """Receipt shape that can never leak a credential."""
    return {
        "synced_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "provider": "cron-job.org",
        "github_trigger_mode": "workflow_dispatch",
        "repository": f"{OWNER}/{REPO}",
        "secrets_used": sorted(secrets_used),
        "secrets_persisted_in_receipt": False,
        "jobs": entries,
    }


# --------------------------------------------------------------------------- #
# network helpers
# --------------------------------------------------------------------------- #
def require_any(names: tuple[str, ...], label: str) -> tuple[str, str]:
    """First configured secret of ``names`` — returns (name, value)."""
    for name in names:
        value = os.environ.get(name, "").strip()
        if value:
            return name, value
    raise RuntimeError(
        f"{label} is not configured — add ONE of {', '.join(names)} in "
        f"Settings → Secrets and variables → Actions"
    )


def _check(resp, label: str) -> dict:
    try:
        body = resp.json() if getattr(resp, "content", b"") else {}
    except Exception:  # pragma: no cover - non-JSON error page
        body = {"raw": str(getattr(resp, "text", ""))[:300]}
    if resp.status_code >= 400:
        raise RuntimeError(f"{label} failed ({resp.status_code}): {body}")
    return body


RETRY_BUDGET_SECONDS = float(os.environ.get("CRON_RETRY_BUDGET", "240"))


def cron_request(requests_mod, method: str, path: str, headers: dict, label: str,
                 json_body: dict | None = None) -> dict:
    """cron-job.org API call with 429/5xx backoff so the free tier stays happy.

    The free tier answers 429 for *minutes* when the quota bursts, so the backoff
    keeps trying inside a budget (default 4 min) instead of giving up after a few
    seconds and losing the whole sync.
    """
    url = f"{CRON_API}{path}"
    deadline = time.monotonic() + RETRY_BUDGET_SECONDS
    attempt = 0
    while True:
        attempt += 1
        resp = requests_mod.request(method, url, headers=headers, json=json_body, timeout=30)
        if resp.status_code in (429, 500, 502, 503, 504):
            if time.monotonic() >= deadline:
                break
            try:
                retry_after = float(resp.headers.get("Retry-After") or 0)
            except (TypeError, ValueError):
                retry_after = 0.0
            wait = retry_after or min(45.0, 5.0 * attempt)
            wait = max(3.0, min(60.0, wait))
            print(f"[CRON SYNC] {label}: HTTP {resp.status_code}, retry {attempt} in {wait:.0f}s",
                  flush=True)
            time.sleep(wait)
            continue
        return _check(resp, label)
    raise RuntimeError(
        f"{label} failed (cron-job.org rate limit / outage) after "
        f"{int(RETRY_BUDGET_SECONDS)}s of retries"
    )


def list_jobs(requests_mod, headers: dict) -> list[dict]:
    listing = cron_request(requests_mod, "GET", "/jobs", headers, "cron-job.org list")
    return list(listing.get("jobs") or [])


def sync(requests_mod, cron_key: str, github_pat: str,
         secrets_used: list[str] | None = None) -> dict:
    headers = {"Authorization": f"Bearer {cron_key}", "Content-Type": "application/json"}
    current = list_jobs(requests_mod, headers)
    print(f"[CRON SYNC] provider has {len(current)} job(s) before sync", flush=True)

    wanted = {spec["title"] for spec in JOB_SPECS}
    for job in current:
        title = str(job.get("title") or "").strip()
        if title.startswith(MANAGED_PREFIX) and title not in wanted:
            job_id = int(job["jobId"])
            time.sleep(1.1)
            cron_request(requests_mod, "DELETE", f"/jobs/{job_id}", headers,
                         f"delete stale job {job_id}")
            print(f"[CRON SYNC] deleted stale jobId={job_id} title={title}", flush=True)

    entries: list[dict] = []
    for step in plan_job_actions(JOB_SPECS, current):
        spec = next(s for s in JOB_SPECS if s["title"] == step["title"])
        payload = job_payload(spec, github_pat)
        if step["action"] == "create":
            created = cron_request(requests_mod, "PUT", "/jobs", headers,
                                   f"create {spec['title']}", json_body=payload)
            job_id = int(created.get("jobId"))
            print(f"[CRON SYNC] created jobId={job_id} title={spec['title']}", flush=True)
        else:
            job_id = step["job_id"]
            cron_request(requests_mod, "PATCH", f"/jobs/{job_id}", headers,
                         f"update {spec['title']}", json_body=payload)
            print(f"[CRON SYNC] updated jobId={job_id} title={spec['title']}", flush=True)
            for duplicate_id in step.get("duplicates", []):
                time.sleep(1.1)
                cron_request(requests_mod, "DELETE", f"/jobs/{duplicate_id}", headers,
                             f"delete duplicate {duplicate_id}")
                print(f"[CRON SYNC] deleted duplicate jobId={duplicate_id}", flush=True)
        time.sleep(1.3)
        entries.append(state_entry(requests_mod, headers, spec, job_id, step["action"]))

    _verify(requests_mod, headers, entries)
    receipt = sanitized_receipt(entries, secrets_used or ["CRONJOB_API_KEY", "GH_DISPATCH_PAT"])
    receipt["status"] = "ok"
    write_receipt(receipt)
    print(json.dumps(receipt, indent=2, ensure_ascii=False), flush=True)
    return receipt


def state_entry(requests_mod, headers: dict, spec: dict, job_id: int, action: str) -> dict:
    jobs = list_jobs(requests_mod, headers)
    job = next((row for row in jobs if int(row.get("jobId") or 0) == job_id), {})
    return {
        "job_id": job_id,
        "action": action,
        "title": spec["title"],
        "workflow": spec["workflow"],
        "enabled": bool(job.get("enabled")),
        "schedule_utc": f"hours={spec['hours']} minutes={spec['minutes']}",
        "next_execution": job.get("nextExecution"),
        "last_status": job.get("lastStatus"),
    }


def _verify(requests_mod, headers: dict, entries: list[dict]) -> None:
    jobs = list_jobs(requests_mod, headers)
    for entry in entries:
        exact = [
            job for job in jobs
            if str(job.get("title") or "").strip() == entry["title"] and job.get("enabled")
        ]
        if len(exact) != 1:
            raise RuntimeError(
                f"expected exactly one enabled cron job for {entry['title']}, found {len(exact)}"
            )


def verify_only(requests_mod, cron_key: str, github_pat: str,
                secrets_used: list[str] | None = None) -> dict:
    headers = {"Authorization": f"Bearer {cron_key}", "Content-Type": "application/json"}
    jobs = list_jobs(requests_mod, headers)
    entries = []
    for spec in JOB_SPECS:
        matches = [j for j in jobs if str(j.get("title") or "").strip() == spec["title"]]
        if not matches:
            entries.append({"title": spec["title"], "present": False})
            continue
        job = matches[0]
        job_id = int(job["jobId"])
        history = {}
        try:
            history = cron_request(requests_mod, "GET", f"/jobs/{job_id}/history", headers,
                                   f"history {job_id}")
        except Exception as exc:  # pragma: no cover - provider hiccup
            history = {"error": str(exc)[:200]}
        latest = (list(history.get("history") or []) or [{}])[0]
        entries.append(
            {
                "title": spec["title"],
                "present": True,
                "job_id": job_id,
                "enabled": bool(job.get("enabled")),
                "next_execution": job.get("nextExecution"),
                "last_execution": job.get("lastExecution"),
                "last_status": job.get("lastStatus"),
                "latest_http_status": latest.get("httpStatus"),
                "latest_planned": latest.get("datePlanned"),
            }
        )
        time.sleep(0.9)
    receipt = sanitized_receipt(entries, secrets_used or ["CRONJOB_API_KEY", "GH_DISPATCH_PAT"])
    receipt["mode"] = "verify_only"
    receipt["status"] = "ok"
    write_receipt(receipt)
    print(json.dumps(receipt, indent=2, ensure_ascii=False), flush=True)
    return receipt


def sanitize_error(message: str) -> str:
    """Keep the failure readable without ever echoing a credential."""
    text = str(message)
    for name in CRON_KEY_NAMES + PAT_NAMES:
        value = os.environ.get(name, "").strip()
        if value:
            text = text.replace(value, "***REDACTED***")
    return text[:500]


def write_receipt(receipt: dict) -> None:
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="print the plan and exit")
    args = parser.parse_args(argv)

    assert_safe()

    if args.dry_run:
        for spec in JOB_SPECS:
            print(f"[CRON SYNC] would upsert {spec['title']} -> {dispatch_url(spec['workflow'])} "
                  f"hours={spec['hours']} minutes={spec['minutes']} body={job_body(spec)}", flush=True)
        return 0

    import requests  # imported late so --dry-run and tests need no network stack

    try:
        cron_key_name, cron_key = require_any(CRON_KEY_NAMES, "the cron-job.org API key")
        pat_name, github_pat = require_any(PAT_NAMES, "the GitHub dispatch PAT")
        print(f"[CRON SYNC] using secrets {cron_key_name} + {pat_name}", flush=True)
        if args.verify_only:
            verify_only(requests, cron_key, github_pat, [cron_key_name, pat_name])
        else:
            sync(requests, cron_key, github_pat, [cron_key_name, pat_name])
    except Exception as exc:  # surfaced even when Actions logs are unreadable
        receipt = sanitized_receipt([], list(CRON_KEY_NAMES[:1]) + list(PAT_NAMES[:1]))
        receipt["status"] = "error"
        receipt["error"] = sanitize_error(str(exc))
        write_receipt(receipt)
        print(f"[CRON SYNC] FAILED: {receipt['error']}", flush=True)
        raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
