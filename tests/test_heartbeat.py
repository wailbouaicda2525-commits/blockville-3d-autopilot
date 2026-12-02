"""The self-chaining heartbeat must be controllable and never hand over by accident."""

from __future__ import annotations

import blockville_heartbeat as hb


def _noop_side_effects(monkeypatch):
    calls = {"watchdog": 0, "handoff": 0}
    monkeypatch.setattr(hb, "refresh_ledgers", lambda: None)
    monkeypatch.setattr(hb, "run_watchdog", lambda dry_run=False: calls.__setitem__("watchdog", calls["watchdog"] + 1) or 0)
    monkeypatch.setattr(hb, "hand_over", lambda hours, interval: calls.__setitem__("handoff", calls["handoff"] + 1))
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
    monkeypatch.delenv(hb.KILL_SWITCH, raising=False)
    # A budget shorter than the handoff margin: one check, then a handoff.
    assert hb.main(["--hours", "0.001", "--interval-minutes", "15"]) == 0
    assert calls == {"watchdog": 1, "handoff": 1}


def test_watchdog_failure_does_not_break_the_chain(monkeypatch):
    calls = _noop_side_effects(monkeypatch)
    monkeypatch.setattr(hb, "run_watchdog", lambda dry_run=False: 1)
    monkeypatch.delenv(hb.KILL_SWITCH, raising=False)
    assert hb.main(["--hours", "0.001", "--interval-minutes", "15"]) == 0
    assert calls["handoff"] == 1
