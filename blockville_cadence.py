#!/usr/bin/env python3
"""Fixed daily publication slots for the Watch Block Ville streams.

Owner policy (2026-12-03, replaces the randomized 4 h–5 h window):

    three videos a day, every day — **morning, lunch, dinner, on US time**
    08:00 · 12:30 · 19:00 America/New_York (EST/EDT handled automatically)

The external clock (cron-job.org) pings every 15 minutes. A ping only publishes
when a slot has just passed and nothing has been published since it, so:

* the video lands a few minutes after its slot, never before it;
* a missed slot is caught up once (never three at once) — the minimum gap between
  two publications is enforced here;
* a ping that arrives between slots exits in ~10 seconds and uploads nothing.

This module stays **stdlib only** so the workflow can plan in a few seconds,
before any renderer dependency is installed::

    python3 blockville_cadence.py --history state/blockville_tiktok_4h_history.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

UTC = dt.timezone.utc

# 08:00 · 12:30 · 19:00 on US Eastern time (DST-aware).
DEFAULT_SLOTS_ET: tuple[tuple[int, int], ...] = ((8, 0), (12, 30), (19, 0))
TZ_NAME = "America/New_York"

# Never two publications closer than this, even when a slot was missed.
DEFAULT_MIN_HOURS = 3.0
DEFAULT_MAX_HOURS = 26.0  # kept for CLI compatibility; slots replace the ceiling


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


def eastern_tz(tz_name: str = TZ_NAME) -> dt.tzinfo:
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(tz_name)
    except Exception:  # pragma: no cover - only on a Python without tzdata
        return dt.timezone(dt.timedelta(hours=-5), "EST")


def slot_datetimes(day_et: dt.date, slots, tz: dt.tzinfo) -> list[dt.datetime]:
    """Every slot of one ET day, converted to UTC."""
    out = []
    for hour, minute in slots:
        local = dt.datetime(day_et.year, day_et.month, day_et.day, hour, minute, tzinfo=tz)
        out.append(local.astimezone(UTC))
    return out


def plan_slot_run(
    history: dict,
    now: dt.datetime | None = None,
    slots=DEFAULT_SLOTS_ET,
    tz_name: str = TZ_NAME,
    min_gap_hours: float = DEFAULT_MIN_HOURS,
) -> dict:
    """Decide whether this ping should publish, and why."""
    now = now or dt.datetime.now(UTC)
    if now.tzinfo is None:
        now = now.replace(tzinfo=UTC)
    tz = eastern_tz(tz_name)
    today_et = now.astimezone(tz).date()
    yesterday_et = today_et - dt.timedelta(days=1)

    slots_utc = sorted(
        slot_datetimes(yesterday_et, slots, tz) + slot_datetimes(today_et, slots, tz)
    )
    passed = [s for s in slots_utc if s <= now]
    upcoming = [s for s in slots_utc if s > now]
    last = last_publish_time(history)
    gap_hours = round((now - last).total_seconds() / 3600.0, 3) if last else None

    base = {
        "now_utc": now.isoformat(),
        "last_publish_utc": last.isoformat() if last else None,
        "planned_gap_hours": gap_hours,
        "timezone": tz_name,
        "slots_et": [f"{h:02d}:{m:02d}" for h, m in slots],
        "next_slot_utc": upcoming[0].isoformat() if upcoming else None,
        "sleep_seconds": 0.0,
        "window_hours": [min_gap_hours, None],
    }

    def _et(moment: dt.datetime) -> str:
        return moment.astimezone(tz).strftime("%H:%M ET")

    if last is None:
        return {
            **base,
            "due": True,
            "reason": "أول حلقة في المسار — كننشر دابا",
            "target_utc": now.isoformat(),
            "slot_utc": None,
        }

    unserved = [s for s in passed if s > last]
    if not unserved:
        nxt = upcoming[0] if upcoming else None
        return {
            **base,
            "due": False,
            "reason": (
                f"كل الأوقات ديال اليوم تخدمت — الموعد الجاي {_et(nxt)}" if nxt
                else "كل الأوقات تخدمت"
            ),
            "target_utc": (nxt or now).isoformat(),
            "slot_utc": None,
        }

    slot = unserved[0]
    if gap_hours is not None and gap_hours < min_gap_hours:
        return {
            **base,
            "due": False,
            "reason": (
                f"وقت {_et(slot)} فات ولكن آخر فيديو كان من {gap_hours:.1f}h "
                f"(الحد الأدنى {min_gap_hours:.0f}h)"
            ),
            "target_utc": slot.isoformat(),
            "slot_utc": slot.isoformat(),
        }

    late_minutes = (now - slot).total_seconds() / 60.0
    return {
        **base,
        "due": True,
        "reason": (
            f"وقت {_et(slot)} وصل — كننشر دابا"
            if late_minutes <= 45
            else f"وقت {_et(slot)} فات بـ{late_minutes/60:.1f}h — تدار التلافي (catch-up)"
        ),
        "target_utc": now.isoformat(),
        "slot_utc": slot.isoformat(),
    }


def plan_next_run(history: dict, min_hours: float = DEFAULT_MIN_HOURS,
                  max_hours: float = DEFAULT_MAX_HOURS, **_ignored) -> dict:
    """Backwards-compatible name: the daily slots decide, `min_hours` is the floor."""
    return plan_slot_run(history, min_gap_hours=min_hours)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", default="state/blockville_tiktok_4h_history.json")
    parser.add_argument("--min-hours", type=float, default=DEFAULT_MIN_HOURS)
    parser.add_argument("--max-hours", type=float, default=DEFAULT_MAX_HOURS)
    parser.add_argument("--output", default="")
    args = parser.parse_args()

    plan = plan_slot_run(load_history(args.history), min_gap_hours=args.min_hours)
    payload = json.dumps(plan, ensure_ascii=False, sort_keys=True)
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(payload + "\n", encoding="utf-8")
    print(payload, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
