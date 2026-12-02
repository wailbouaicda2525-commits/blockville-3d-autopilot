#!/usr/bin/env python3
"""Publish watchdog — the safety net for GitHub's unreliable scheduler.

GitHub's ``schedule:`` trigger is best-effort: on 2026-12-01 both streams had
**zero** scheduled runs and on 2026-12-02 the TikTok stream stalled for 11.7
hours until a human dispatched it.

This module is dumb on purpose: it reads the two ledgers, and for any stream
whose last *published* episode is older than the 5 h ceiling it dispatches that
stream's own workflow with ``mode=live``.  The workflow itself still applies the
randomized 4 h–5 h planner, so the watchdog can never publish faster than the
floor — it can only unstick a stream that was starved.

Usage::

    python3 blockville_watchdog.py            # report + dispatch overdue streams
    python3 blockville_watchdog.py --dry-run  # report only
    python3 blockville_watchdog.py --now 2026-12-02T09:00:00+00:00
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

UTC = dt.timezone.utc
CEILING_HOURS = 5.0

# name, ledger, workflow that owns that ledger
STREAMS: tuple[tuple[str, str, str], ...] = (
    ("TikTok", "state/blockville_tiktok_4h_history.json", "blockville_tiktok_4h.yml"),
    ("YouTube", "state/blockville_social_history.json", "blockville_youtube_4h.yml"),
)

_SENT_KEYS = ("completed_at_utc", "published_at_utc", "created_at_utc", "created_utc")


def last_publish(history: dict) -> dt.datetime | None:
    """Newest confirmed publication in a ledger, tolerating older row shapes."""
    stamps: list[str] = []
    for row in history.get("episodes") or history.get("posts") or []:
        if str(row.get("status") or "sent").lower() != "sent":
            continue
        for key in _SENT_KEYS:
            stamp = str(row.get(key) or "")
            if stamp:
                stamps.append(stamp)
                break
    if not stamps:
        return None
    return max(dt.datetime.fromisoformat(s.replace("Z", "+00:00")) for s in stamps)


def overdue_streams(
    now: dt.datetime,
    ledgers: dict[str, dict],
    ceiling_hours: float = CEILING_HOURS,
) -> list[dict]:
    """Return one row per stream whose ceiling has passed since its last publish."""
    report: list[dict] = []
    for name, ledger_path, workflow in STREAMS:
        history = ledgers.get(ledger_path)
        if history is None:
            continue
        last = last_publish(history)
        if last is None:
            # A stream that never published is not "starved"; it is simply new.
            report.append(
                {"name": name, "workflow": workflow, "last_publish_utc": None,
                 "gap_hours": None, "overdue": False}
            )
            continue
        gap = (now - last).total_seconds() / 3600.0
        report.append(
            {
                "name": name,
                "workflow": workflow,
                "last_publish_utc": last.isoformat(),
                "gap_hours": round(gap, 3),
                "overdue": gap >= float(ceiling_hours),
            }
        )
    return report


def load_ledgers(paths: tuple[tuple[str, str, str], ...] = STREAMS) -> dict[str, dict]:
    ledgers: dict[str, dict] = {}
    for _name, ledger_path, _workflow in paths:
        path = Path(ledger_path)
        if not path.exists():
            continue
        try:
            ledgers[ledger_path] = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:  # pragma: no cover - corrupt ledger
            print(f"[WATCHDOG] ignoring unreadable ledger {ledger_path}: {exc}", flush=True)
    return ledgers


def dispatch(workflow: str, ref: str = "main") -> None:
    print(f"[WATCHDOG] dispatching {workflow} (mode=live) on {ref}", flush=True)
    subprocess.run(
        ["gh", "workflow", "run", workflow, "--ref", ref, "-f", "mode=live"],
        check=True,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--now", default="", help="ISO timestamp override (tests/manual runs)")
    parser.add_argument("--ceiling-hours", type=float, default=CEILING_HOURS)
    parser.add_argument("--ref", default="main")
    parser.add_argument("--dry-run", action="store_true", help="report only, never dispatch")
    args = parser.parse_args(argv)

    now = (
        dt.datetime.fromisoformat(args.now.replace("Z", "+00:00"))
        if args.now
        else dt.datetime.now(UTC)
    )
    report = overdue_streams(now, load_ledgers(), ceiling_hours=args.ceiling_hours)

    print(f"[WATCHDOG] now={now.isoformat()} ceiling={args.ceiling_hours}h", flush=True)
    for row in report:
        gap = "never" if row["gap_hours"] is None else f"{row['gap_hours']:.2f}h"
        print(f"[WATCHDOG] {row['name']}: last={row['last_publish_utc']} gap={gap} "
              f"overdue={row['overdue']}", flush=True)
        if row["overdue"]:
            print(f"::warning::{row['name']} stream is {row['gap_hours']:.1f}h stale "
                  f"(5h ceiling) — dispatching {row['workflow']}", flush=True)

    stale = [row for row in report if row["overdue"]]
    if not stale:
        print("[WATCHDOG] both streams are inside their windows; nothing to do.", flush=True)
        return 0
    if args.dry_run:
        print("[WATCHDOG] dry run: no dispatch.", flush=True)
        return 0
    for row in stale:
        dispatch(row["workflow"], ref=args.ref)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
