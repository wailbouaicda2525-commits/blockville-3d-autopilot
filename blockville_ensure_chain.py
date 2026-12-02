#!/usr/bin/env python3
"""Re-seed the heartbeat chain from a scheduler that actually fires.

The self-chaining heartbeat (``blockville_heartbeat.yml``) never depends on
GitHub's ``schedule:`` while the chain is intact — but if a handoff is ever
dropped, something has to start it again. The two workflows whose daily crons
*do* fire on this repository (``retroactive_multilang_seo.yml`` and
``v30_apex_watchdog.yml``) therefore end with this script:

    no heartbeat link alive  ->  dispatch one
    a link is alive/queued   ->  do nothing
    kill switch engaged      ->  do nothing

Usage::

    python3 blockville_ensure_chain.py            # dispatch when needed
    python3 blockville_ensure_chain.py --dry-run  # report only
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

HEARTBEAT_WORKFLOW = "blockville_heartbeat.yml"
KILL_SWITCH = "BLOCKVILLE_HEARTBEAT"
DEFAULT_HOURS = "5"
DEFAULT_INTERVAL = "15"


def kill_switch_engaged() -> bool:
    value = os.environ.get(KILL_SWITCH, "").strip().lower()
    return value in {"off", "0", "false", "no", "stop", "disabled"}


def needs_reseed(active: list, queued: list) -> bool:
    """True only when the chain is completely gone."""
    return not active and not queued


def _runs() -> list[dict]:
    """Recent heartbeat runs (any state). ``--status`` does not exist in old gh."""
    result = subprocess.run(
        ["gh", "run", "list", "--workflow", HEARTBEAT_WORKFLOW,
         "--json", "databaseId,status", "--limit", "20"],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        print(f"[RESEED] could not list heartbeat runs: "
              f"{result.stderr.strip()[:160]}", flush=True)
        return []
    try:
        runs = json.loads(result.stdout or "[]")
    except json.JSONDecodeError:
        return []
    return runs if isinstance(runs, list) else []


def _run_ids(status: str) -> list:
    return [run.get("databaseId") for run in _runs() if str(run.get("status")) == status]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--hours", default=DEFAULT_HOURS)
    parser.add_argument("--interval-minutes", default=DEFAULT_INTERVAL)
    args = parser.parse_args(argv)

    if kill_switch_engaged():
        print(f"[RESEED] {KILL_SWITCH}={os.environ.get(KILL_SWITCH)!r}; chain stays stopped.",
              flush=True)
        return 0

    active, queued = _run_ids("in_progress"), _run_ids("queued")
    print(f"[RESEED] heartbeat links: in_progress={active} queued={queued}", flush=True)
    if not needs_reseed(active, queued):
        print("[RESEED] chain is alive; nothing to do.", flush=True)
        return 0

    print("[RESEED] no heartbeat link is alive — dispatching a fresh one.", flush=True)
    if args.dry_run:
        print("[RESEED] dry run: not dispatched.", flush=True)
        return 0
    subprocess.run(
        ["gh", "workflow", "run", HEARTBEAT_WORKFLOW, "--ref", "main",
         "-f", f"hours={args.hours}", "-f", f"interval_minutes={args.interval_minutes}"],
        check=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
