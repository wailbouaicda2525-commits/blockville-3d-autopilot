"""The re-seed backstop must only ever fire when the chain is completely gone."""

from __future__ import annotations

import blockville_ensure_chain as ec


def test_reseed_only_when_nothing_is_alive():
    assert ec.needs_reseed([], []) is True
    assert ec.needs_reseed([46850435131], []) is False
    assert ec.needs_reseed([], [46850000000]) is False
    assert ec.needs_reseed([1], [2]) is False


def test_kill_switch_blocks_the_reseed(monkeypatch):
    dispatched = []
    monkeypatch.setattr(ec, "_run_ids", lambda status: [])
    monkeypatch.setattr(ec.subprocess, "run", lambda *a, **k: dispatched.append(a))
    monkeypatch.setenv(ec.KILL_SWITCH, "off")
    assert ec.main(["--hours", "5"]) == 0
    assert dispatched == []


def test_live_chain_is_left_alone(monkeypatch):
    dispatched = []
    monkeypatch.delenv(ec.KILL_SWITCH, raising=False)
    monkeypatch.setattr(ec, "_run_ids", lambda status: [46850435131] if status == "in_progress" else [])
    monkeypatch.setattr(ec.subprocess, "run", lambda *a, **k: dispatched.append(a))
    assert ec.main([]) == 0
    assert dispatched == []


def test_dead_chain_is_reseeded(monkeypatch):
    dispatched = []
    monkeypatch.delenv(ec.KILL_SWITCH, raising=False)
    monkeypatch.setattr(ec, "_run_ids", lambda status: [])
    monkeypatch.setattr(ec.subprocess, "run", lambda *a, **k: dispatched.append(a))
    assert ec.main(["--hours", "5", "--interval-minutes", "15"]) == 0
    assert len(dispatched) == 1
    assert "blockville_heartbeat.yml" in dispatched[0][0]


def test_run_ids_filters_status_locally(monkeypatch):
    """gh 2.23 has no --status flag, so the JSON must be filtered in Python."""
    payload = ('[{"databaseId": 1, "status": "completed"}, '
               '{"databaseId": 2, "status": "in_progress"}, '
               '{"databaseId": 3, "status": "queued"}]')
    monkeypatch.setattr(
        ec.subprocess, "run",
        lambda *a, **k: type("R", (), {"returncode": 0, "stdout": payload, "stderr": ""})(),
    )
    assert ec._run_ids("in_progress") == [2]
    assert ec._run_ids("queued") == [3]
    assert ec._run_ids("completed") == [1]


def test_unlistable_runs_are_reported_as_empty(monkeypatch):
    monkeypatch.setattr(
        ec.subprocess, "run",
        lambda *a, **k: type("R", (), {"returncode": 1, "stdout": "", "stderr": "unknown flag: --status"})(),
    )
    assert ec._run_ids("queued") == []


def test_dry_run_never_dispatches(monkeypatch):
    dispatched = []
    monkeypatch.delenv(ec.KILL_SWITCH, raising=False)
    monkeypatch.setattr(ec, "_run_ids", lambda status: [])
    monkeypatch.setattr(ec.subprocess, "run", lambda *a, **k: dispatched.append(a))
    assert ec.main(["--dry-run"]) == 0
    assert dispatched == []
