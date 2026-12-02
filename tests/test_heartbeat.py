"""The self-chaining heartbeat must be controllable and never hand over by accident."""

from __future__ import annotations

import datetime as dt

import blockville_heartbeat as hb

import pytest


class FakeClock:
    """Advance virtual time whenever the heartbeat sleeps."""

    def __init__(self, start: dt.datetime):
        self.current = start

    def now(self) -> dt.datetime:
        return self.current

    def sleep(self, seconds: float) -> None:
        self.current += dt.timedelta(seconds=seconds)


@pytest.fixture(autouse=True)
def virtual_time(monkeypatch):
    clock = FakeClock(dt.datetime(2026, 12, 2, 9, 0, tzinfo=dt.timezone.utc))
    monkeypatch.setattr(hb, "_now", clock.now)
    monkeypatch.setattr(hb, "_sleep", clock.sleep)
    return clock


def _noop_side_effects(monkeypatch):
    calls = {"watchdog": 0, "handoff": 0}
    monkeypatch.setattr(hb, "refresh_ledgers", lambda: None)
    monkeypatch.setattr(hb, "run_watchdog", lambda dry_run=False: calls.__setitem__("watchdog", calls["watchdog"] + 1) or 0)
    monkeypatch.setattr(
        hb, "hand_over",
        lambda hours, interval, current_run_id="": calls.__setitem__("handoff", calls["handoff"] + 1) or True,
    )
    monkeypatch.delenv(hb.KILL_SWITCH, raising=False)
    return calls


def test_kill_switch_stops_everything(monkeypatch):
    calls = _noop_side_effects(monkeypatch)
    monkeypatch.setenv(hb.KILL_SWITCH, "off")
    assert hb.main(["--hours", "5", "--interval-minutes", "15"]) == 0
    assert calls == {"watchdog": 0, "handoff": 0}


def test_kill_switch_accepts_the_common_spellings(monkeypatch):
    for value in ("off", "OFF", "0", "false", "stop", "disabled"):
        monkeypatch.setenv(hb.KILL_SWITCH, value)
        assert hb.kill_switch_engaged() is True, value
    for value in ("", "on", "1", "true", "yes"):
        monkeypatch.setenv(hb.KILL_SWITCH, value)
        assert hb.kill_switch_engaged() is False, value


def test_no_handoff_test_mode_never_chains(monkeypatch):
    calls = _noop_side_effects(monkeypatch)
    monkeypatch.delenv(hb.KILL_SWITCH, raising=False)
    assert hb.main(["--hours", "5", "--interval-minutes", "15", "--checks", "1", "--no-handoff"]) == 0
    assert calls == {"watchdog": 1, "handoff": 0}


def test_budget_end_hands_the_chain_over(monkeypatch):
    calls = _noop_side_effects(monkeypatch)
    # A 1h link checks every 15 min for 40 min (margin 20 min), then hands over.
    assert hb.main(["--hours", "1.0", "--interval-minutes", "15"]) == 0
    assert calls["handoff"] == 1
    assert 3 <= calls["watchdog"] <= 5


def test_short_link_refuses_to_chain_by_default(monkeypatch):
    """A 0.2h link must not spawn links every few minutes (runaway-chain guard)."""
    calls = _noop_side_effects(monkeypatch)
    assert hb.main(["--hours", "0.2", "--interval-minutes", "15"]) == 0
    assert calls["handoff"] == 0


def test_short_link_can_chain_when_explicitly_allowed(monkeypatch):
    calls = _noop_side_effects(monkeypatch)
    assert hb.main(["--hours", "0.2", "--interval-minutes", "15", "--allow-short-links"]) == 0
    assert calls["handoff"] == 1


def test_handoff_margin_scales_with_the_budget():
    assert hb.handoff_margin(5.0).total_seconds() == 20 * 60      # capped at 20 min
    assert hb.handoff_margin(1.0).total_seconds() == 10 * 60      # 1h / 6
    assert hb.handoff_margin(0.2).total_seconds() == 2 * 60       # 12 min / 6


def test_hand_over_skips_when_another_link_is_alive(monkeypatch):
    monkeypatch.setattr(hb, "other_links_running", lambda current_run_id="": [999])
    monkeypatch.setattr(hb.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("dispatched")))
    assert hb.hand_over(5.0, 15.0, current_run_id="123") is False


def test_watchdog_failure_does_not_break_the_chain(monkeypatch):
    calls = _noop_side_effects(monkeypatch)
    monkeypatch.setattr(hb, "run_watchdog", lambda dry_run=False: 1)
    assert hb.main(["--hours", "1.0", "--interval-minutes", "15"]) == 0
    assert calls["handoff"] == 1


def test_other_links_running_filters_status(monkeypatch):
    payload = ('[{"databaseId": 5, "status": "in_progress"}, '
               '{"databaseId": 6, "status": "queued"}, '
               '{"databaseId": 7, "status": "completed"}]')
    monkeypatch.setattr(
        hb.subprocess, "run",
        lambda *a, **k: type("R", (), {"returncode": 0, "stdout": payload, "stderr": ""})(),
    )
    assert hb.other_links_running(current_run_id="5") == [6]
    assert hb.other_links_running() == [5, 6]
