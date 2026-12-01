#!/usr/bin/env python3
"""Randomized 4–5 hour publication cadence for the Watch Block Ville TikTok stream.

Owner policy (2026-12-01): one video **randomly between 4 h and 5 h** after the
previous one — never exactly on the hour, never faster than 4 h, never slower
than the 5 h ceiling unless a run was genuinely missed.

This module is intentionally **stdlib only** so GitHub Actions can plan the slot
in a few seconds, before any heavy renderer dependency is installed::

    python3 blockville_cadence.py --history state/blockville_tiktok_4h_history.json

The planner slices the remaining part of the open window uniformly at random and
subtracts the expected render lead time, so the *published* video lands inside
``[last + 4 h, last + 5 h]``.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import random
from pathlib import Path

UTC = dt.timezone.utc
DEFAULT_MIN_HOURS = 4.0
DEFAULT_MAX_HOURS = 5.0
DEFAULT_LEAD_MINUTES = 8.0


def load_history(path: str | Path) -> dict:
    path = Path(path)
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def last_publish_time(history: dict) -> dt.datetime | None:
    """Newest confirmed publication, tolerating older ledger row shapes."""
    stamps: list[str] = []
    for row in history.get("episodes") or history.get("posts") or []:
        if str(row.get("status") or "sent").lower() != "sent":
            continue
        stamp = str(
            row.get("published_at_utc")
            or row.get("completed_at_utc")
            or row.get("created_at_utc")
            or row.get("created_utc")
            or ""
        )
        if stamp:
            stamps.append(stamp)
    if not stamps:
        return None
    return max(dt.datetime.fromisoformat(stamp.replace("Z", "+00:00")) for stamp in stamps)


def plan_next_run(
    history: dict,
    min_hours: float = DEFAULT_MIN_HOURS,
    max_hours: float = DEFAULT_MAX_HOURS,
    lead_minutes: float = DEFAULT_LEAD_MINUTES,
    now: dt.datetime | None = None,
    rng: random.Random | None = None,
) -> dict:
    """Return when the next episode should actually be published."""
    now = now or dt.datetime.now(UTC)
    rng = rng or random.Random()
    last = last_publish_time(history)

    if last is None:
        return {
            "due": True,
            "reason": "first episode of the stream",
            "now_utc": now.isoformat(),
            "last_publish_utc": None,
            "target_utc": now.isoformat(),
            "sleep_seconds": 0.0,
            "planned_gap_hours": None,
            "window_hours": [min_hours, max_hours],
        }

    earliest = last + dt.timedelta(hours=min_hours)
    latest = last + dt.timedelta(hours=max_hours)
    base = {
        "now_utc": now.isoformat(),
        "last_publish_utc": last.isoformat(),
        "earliest_utc": earliest.isoformat(),
        "latest_utc": latest.isoformat(),
        "window_hours": [min_hours, max_hours],
    }

    if now < earliest:
        return {
            **base,
            "due": False,
            "reason": f"inside the {min_hours:.0f}h floor; nothing to publish yet",
            "target_utc": earliest.isoformat(),
            "sleep_seconds": 0.0,
            "planned_gap_hours": max(0.0, (earliest - now).total_seconds() / 3600.0),
        }

    if now >= latest:
        # A run was missed (runner outage). Publish immediately so the stream
        # never silently stops, and record the honest late gap.
        return {
            **base,
            "due": True,
            "reason": "late recovery — the 5h ceiling already passed",
            "target_utc": now.isoformat(),
            "sleep_seconds": 0.0,
            "planned_gap_hours": round((now - last).total_seconds() / 3600.0, 3),
        }

    remaining = (latest - now).total_seconds()
    offset = rng.uniform(0.0, remaining)
    sleep_seconds = max(0.0, offset - max(0.0, lead_minutes) * 60.0)
    target = now + dt.timedelta(seconds=sleep_seconds + max(0.0, lead_minutes) * 60.0)
    if target > latest:
        target = latest
    return {
        **base,
        "due": True,
        "reason": "randomized slot inside the 4h–5h window",
        "target_utc": target.isoformat(),
        "sleep_seconds": round(sleep_seconds, 3),
        "planned_gap_hours": round((target - last).total_seconds() / 3600.0, 3),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", default="state/blockville_tiktok_4h_history.json")
    parser.add_argument("--min-hours", type=float, default=DEFAULT_MIN_HOURS)
    parser.add_argument("--max-hours", type=float, default=DEFAULT_MAX_HOURS)
    parser.add_argument("--lead-minutes", type=float, default=DEFAULT_LEAD_MINUTES)
    parser.add_argument("--output", default="")
    args = parser.parse_args()

    plan = plan_next_run(
        load_history(args.history),
        min_hours=args.min_hours,
        max_hours=args.max_hours,
        lead_minutes=args.lead_minutes,
    )
    payload = json.dumps(plan, ensure_ascii=False, sort_keys=True)
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(payload + "\n", encoding="utf-8")
    print(payload, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
