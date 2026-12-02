#!/usr/bin/env python3
"""Self-chaining heartbeat: the 24/7 clock GitHub's scheduler refuses to be.

Why this exists
---------------
GitHub's ``schedule:`` trigger is best-effort. Measured on this repository:

* 2026-12-01 — **zero** scheduled runs for the TikTok and YouTube streams;
* 2026-12-02 — the TikTok stream idled 11.7 h (S1 EP04) until a human
  dispatched it.

A workflow run, once started, can call ``gh workflow run`` itself. So one link
per few hours is enough to keep a chain alive without ever depending on the
scheduler again:

    link starts -> watchdog check every ``--interval-minutes``
                -> so the owner can stop it with a single repo variable.

Each check runs :mod:`blockville_watchdog`, which dispatches a stream's own
workflow only when that stream is past its 5 h ceiling; the stream re-applies the
randomized 4 h–5 h planner, so nothing can publish faster than the floor.

Safety rails
------------
* kill switch: repository variable ``BLOCKVILLE_HEARTBEAT=off`` (or the env of
  the same name) stops the current link from handing over;
* the link only hands over **before** the runner's 6 h limit;
* ``--no-handoff`` for a bounded manual test;
* ledger data is re-fetched from ``origin/main`` before every check, so the
  5 h decision is never based on a stale checkout.

Usage::

    python3 blockville_heartbeat.py --hours 5 --interval-minutes 15
    python3 blockville_heartbeat.py --hours 0.03 --interval-minutes 1 --no-handoff
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import random
import subprocess
import sys
import time

UTC = dt.timezone.utc
WORKFLOW = "blockville_heartbeat.yml"
KILL_SWITCH = "BLOCKVILLE_HEARTBEAT"
HANDOFF_MARGIN_MINUTES = 20.0


def _say(message: str) -> None:
    stamp = dt.datetime.now(UTC).strftime("%H:%M:%S")
    print(f"[HEARTBEAT {stamp}] {message}", flush=True)


def kill_switch_engaged() -> bool:
    value = os.environ.get(KILL_SWITCH, "").strip().lower()
    return value in {"off", "0", "false", "no", "stop", "disabled"}


def refresh_ledgers() -> None:
    """Make sure the 5h decision uses the newest committed ledgers."""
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


def hand_over(hours: float, interval_minutes: float) -> None:
    _say(f"handing the chain over to a fresh link (hours={hours}, interval={interval_minutes}m)")
    subprocess.run(
        [
            "gh", "workflow", "run", WORKFLOW, "--ref", "main",
            "-f", f"hours={hours}",
            "-f", f"interval_minutes={interval_minutes}",
        ],
        check=True,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hours", type=float, default=5.0,
                        help="how long this link stays alive before handing over")
    parser.add_argument("--interval-minutes", type=float, default=15.0,
                        help="gap between watchdog checks")
    parser.add_argument("--no-handoff", action="store_true",
                        help="stop when the time budget is used up (manual tests)")
    parser.add_argument("--checks", type=int, default=0,
                        help="stop after N checks (0 = until the budget ends)")
    args = parser.parse_args(argv)

    interval = max(0.2, float(args.interval_minutes)) * 60.0
    budget_end = dt.datetime.now(UTC) + dt.timedelta(hours=float(args.hours))

    if kill_switch_engaged():
        _say(f"kill switch {KILL_SWITCH}={os.environ.get(KILL_SWITCH)!r}; not chaining.")
        return 0

    _say(f"link up: {args.hours}h budget, a check every {interval/60:.1f} min, "
         f"handoff={'no' if args.no_handoff else 'yes'}")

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

        # Slight jitter keeps the chain from locking to the same second forever.
        sleep_for = interval * random.uniform(0.96, 1.04)
        if dt.datetime.now(UTC) + dt.timedelta(seconds=sleep_for, minutes=HANDOFF_MARGIN_MINUTES) > budget_end:
            remaining = (budget_end - dt.datetime.now(UTC)).total_seconds()
            if remaining > 60:
                _say(f"final sleep {min(sleep_for, remaining)/60:.1f} min before handoff")
                time.sleep(min(sleep_for, remaining))
            break
        _say(f"check #{checks} done; sleeping {sleep_for/60:.1f} min")
        time.sleep(sleep_for)

    if args.no_handoff:
        _say("budget used up; --no-handoff so the chain stops here.")
        return 0
    hand_over(args.hours, args.interval_minutes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
