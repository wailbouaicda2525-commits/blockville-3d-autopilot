"""The publish watchdog must unstick starved streams and never fire early."""

from __future__ import annotations

import datetime as dt

import pytest

import blockville_watchdog as wd

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 2, 9, 0, tzinfo=UTC)


def _ledger(*rows: dict) -> dict:
    return {"episodes": list(rows)}


def _sent(hours_ago: float) -> dict:
    stamp = (NOW - dt.timedelta(hours=hours_ago)).isoformat()
    return {"ep_num": 1, "status": "sent", "completed_at_utc": stamp}


def test_starved_stream_is_overdue():
    ledgers = {
        wd.STREAMS[0][1]: _ledger(_sent(11.7)),
        wd.STREAMS[1][1]: _ledger(_sent(2.0)),
    }
    report = {row["name"]: row for row in wd.overdue_streams(NOW, ledgers)}
    assert report["TikTok"]["overdue"] is True
    assert report["TikTok"]["gap_hours"] == pytest.approx(11.7, abs=1e-3)
    assert report["YouTube"]["overdue"] is False


def test_ceiling_boundary_is_five_hours():
    inside = {wd.STREAMS[0][1]: _ledger(_sent(4.99))}
    outside = {wd.STREAMS[0][1]: _ledger(_sent(5.01))}
    assert wd.overdue_streams(NOW, inside)[0]["overdue"] is False
    assert wd.overdue_streams(NOW, outside)[0]["overdue"] is True


def test_partial_rows_never_count_as_published():
    ledger = _ledger(
        _sent(9.0),
        {"ep_num": 2, "status": "partial", "completed_at_utc": (NOW - dt.timedelta(hours=0.1)).isoformat()},
    )
    assert wd.last_publish(ledger) == NOW - dt.timedelta(hours=9.0)


def test_empty_stream_is_not_treated_as_starved():
    report = wd.overdue_streams(NOW, {wd.STREAMS[0][1]: _ledger()})
    assert report[0]["overdue"] is False
    assert report[0]["last_publish_utc"] is None


def test_dry_run_never_dispatches(monkeypatch, tmp_path):
    called = []
    monkeypatch.setattr(wd, "dispatch", lambda workflow, ref="main": called.append(workflow))
    monkeypatch.setattr(wd, "load_ledgers", lambda paths=wd.STREAMS: {
        wd.STREAMS[0][1]: _ledger(_sent(11.7)),
        wd.STREAMS[1][1]: _ledger(_sent(11.6)),
    })
    assert wd.main(["--dry-run", "--now", NOW.isoformat()]) == 0
    assert called == []


def test_overdue_streams_are_dispatched(monkeypatch):
    called = []
    monkeypatch.setattr(wd, "dispatch", lambda workflow, ref="main": called.append(workflow))
    monkeypatch.setattr(wd, "load_ledgers", lambda paths=wd.STREAMS: {
        wd.STREAMS[0][1]: _ledger(_sent(11.7)),
        wd.STREAMS[1][1]: _ledger(_sent(1.0)),
    })
    assert wd.main(["--now", NOW.isoformat()]) == 0
    assert called == ["blockville_tiktok_4h.yml"]
