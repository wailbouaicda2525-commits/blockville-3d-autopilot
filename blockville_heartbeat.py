#!/usr/bin/env python3
"""Self-chaining heartbeat: the 24/7 clock GitHub's scheduler refuses to be.

Why this exists
---------------
GitHub's ``schedule:`` trigger is best-effort. Measured on this repository:

* 2026-12-01 — **zero** scheduled runs for the TikTok and YouTube streams;
* 2026-12-02 — the TikTok stream idled 11.7 h (S1 EP04) until a human
  dispatched it.

A running workflow can dispatch another workflow with the job's own
``GITHUB_TOKEN``, so one link at a time is enough to keep the chain alive without
ever depending on the scheduler again::

    link starts -> a watchdog check every ``--interval-minutes``
                -> shortly before its time budget ends, dispatch a fresh link

Each check runs :mod:`blockville_watchdog`, which dispatches a stream's own
workflow only when that stream is past its 5 h ceiling; the stream re-applies the
randomized 4 h–5 h planner, so nothing can publish faster than the floor.

Safety rails
------------
* kill switch: repository variable ``BLOCKVILLE_HEARTBEAT=off``;
* a link shorter than :data:`MIN_HANDOFF_HOURS` refuses to chain (this is what
  stops an accidental one-run-per-minute loop) unless ``--allow-short-links``;
* handoff is skipped when another heartbeat run is already in progress;
* ``--no-handoff`` / ``--checks`` for bounded manual tests;
* ledger data is re-fetched from ``origin/main`` before every check.

Usage::

    python3 blockville_heartbeat.py --hours 5 --interval-minutes 15
    python3 blockville_heartbeat.py --hours 0.2 --interval-minutes 1 --no-handoff
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import random
import subprocess
import sys
import time

UTC = dt.timezone.utc
WORKFLOW = "blockville_heartbeat.yml"
KILL_SWITCH = "BLOCKVILLE_HEARTBEAT"
MIN_HANDOFF_HOURS = 1.0
HANDOFF_MARGIN_MINUTES = 20.0


def _now() -> dt.datetime:
    """Clock indirection so tests can run a multi-hour link in milliseconds."""
    return dt.datetime.now(UTC)


def _sleep(seconds: float) -> None:
    """Sleep indirection, paired with :func:`_now` for the tests."""
    time.sleep(seconds)


def _say(message: str) -> None:
    stamp = _now().strftime("%H:%M:%S")
    print(f"[HEARTBEAT {stamp}] {message}", flush=True)


def kill_switch_engaged() -> bool:
    value = os.environ.get(KILL_SWITCH, "").strip().lower()
    return value in {"off", "0", "false", "no", "stop", "disabled"}


def handoff_margin(hours: float) -> dt.timedelta:
    """Leave room for the handoff, scaled to how long this link actually lives."""
    budget_minutes = max(0.0, float(hours)) * 60.0
    return dt.timedelta(minutes=min(HANDOFF_MARGIN_MINUTES, budget_minutes / 6.0))


def refresh_ledgers() -> None:
    """Make sure the 5 h decision uses the newest committed ledgers."""
    for command in (
        ["git", "fetch", "-q", "origin", "main"],
        ["git", "checkout", "-q", "origin/main", "--", "state/"],
    ):
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode != 0:
            _say(f"ledger refresh skipped ({' '.join(command[:2])}): "
                 f"{(result.stderr or '').strip()[:200]}")


def run_watchdog(dry_run: bool = False) -> int:
    command = [sys.executable, "blockville_watchdog.py"]
    if dry_run:
        command.append("--dry-run")
    return subprocess.run(command).returncode


def other_links_running(current_run_id: str = "") -> list[int]:
    """Heartbeat links already alive or queued — used to avoid double chains."""
    found: list[int] = []
    for status in ("in_progress", "queued"):
        result = subprocess.run(
            ["gh", "run", "list", "--workflow", WORKFLOW, "--status", status,
             "--json", "databaseId", "--limit", "20"],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            _say(f"could not list {status} heartbeat runs "
                 f"({result.stderr.strip()[:120]}); assuming none")
            continue
        try:
            runs = json.loads(result.stdout or "[]")
        except json.JSONDecodeError:
            continue
        for run in runs:
            run_id = str(run.get("databaseId"))
            if run_id == str(current_run_id):
                continue
            if run_id.isdigit() and int(run_id) not in found:
                found.append(int(run_id))
    return found


def hand_over(hours: float, interval_minutes: float, current_run_id: str = "") -> bool:
    busy = other_links_running(current_run_id)
    if busy:
        _say(f"another heartbeat link is already alive {busy}; not chaining (avoids doubles)")
        return False
    _say(f"handing the chain over (hours={hours}, interval={interval_minutes}m)")
    subprocess.run(
        [
            "gh", "workflow", "run", WORKFLOW, "--ref", "main",
            "-f", f"hours={hours}",
            "-f", f"interval_minutes={interval_minutes}",
        ],
        check=True,
    )
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hours", type=float, default=5.0,
                        help="how long this link stays alive before handing over")
    parser.add_argument("--interval-minutes", type=float, default=15.0,
                        help="gap between watchdog checks")
    parser.add_argument("--no-handoff", action="store_true",
                        help="stop when the time budget is used up (manual tests)")
    parser.add_argument("--allow-short-links", action="store_true",
                        help="permit chaining from a link shorter than 1 hour (tests only)")
    parser.add_argument("--checks", type=int, default=0,
                        help="stop after N checks (0 = until the budget ends)")
    parser.add_argument("--run-id", default=os.environ.get("GITHUB_RUN_ID", ""),
                        help="this run's id, used by the duplicate-link guard")
    args = parser.parse_args(argv)

    if kill_switch_engaged():
        _say(f"kill switch {KILL_SWITCH}={os.environ.get(KILL_SWITCH)!r}; not chaining.")
        return 0

    interval = dt.timedelta(minutes=max(0.2, float(args.interval_minutes)))
    started = _now()
    budget_end = started + dt.timedelta(hours=float(args.hours))
    margin = handoff_margin(args.hours)
    handoff_at = budget_end - margin

    chain_ok = args.hours >= MIN_HANDOFF_HOURS or args.allow_short_links
    if not args.no_handoff and not chain_ok:
        _say(f"refusing to chain from a {args.hours}h link "
             f"(< {MIN_HANDOFF_HOURS}h): that would spawn links too fast. "
             f"Use --allow-short-links for a deliberate test.")

    _say(f"link up: {args.hours}h budget, a check every {interval.total_seconds()/60:.1f} min, "
         f"handoff_at={handoff_at.strftime('%H:%M:%SZ')}, "
         f"handoff={'no' if args.no_handoff else ('yes' if chain_ok else 'refused')}")

    checks = 0
    while True:
        if kill_switch_engaged():
            _say("kill switch engaged mid-link; stopping without handoff.")
            return 0
        refresh_ledgers()
        code = run_watchdog()
        checks += 1
        if code != 0:
            _say(f"watchdog exited {code}; continuing the chain anyway")
        if args.checks and checks >= args.checks:
            _say(f"reached {checks} checks; stopping without handoff (--checks)")
            return 0

        now = _now()
        if now >= handoff_at:
            break
        # Slight jitter keeps the chain from locking to the same second forever.
        sleep_for = interval * random.uniform(0.96, 1.04)
        remaining = (handoff_at - now).total_seconds()
        sleep_seconds = min(sleep_for.total_seconds(), max(0.0, remaining))
        if sleep_seconds < 1:
            break
        _say(f"check #{checks} done; sleeping {sleep_seconds/60:.1f} min")
        _sleep(sleep_seconds)

    if args.no_handoff:
        _say("budget used up; --no-handoff so the chain stops here.")
        return 0
    if not chain_ok:
        _say("budget used up; short link, no handoff.")
        return 0
    hand_over(args.hours, args.interval_minutes, current_run_id=args.run_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
