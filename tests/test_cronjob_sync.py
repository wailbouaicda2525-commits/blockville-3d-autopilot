"""The cron-job.org sync must only ever register safe, cadence-gated triggers."""

from __future__ import annotations

import json

import pytest

import sync_cronjob_org as cs

PAT = "ghp_FAKE_TOKEN_FOR_TESTS"


def test_dispatch_urls_point_at_our_workflows():
    for spec in cs.JOB_SPECS:
        url = cs.dispatch_url(spec["workflow"])
        assert url == (
            "https://api.github.com/repos/wailbouaicda2525-commits/"
            f"blockville-3d-autopilot/actions/workflows/{spec['workflow']}/dispatches"
        )


def test_every_job_posts_mode_live_without_forcing():
    for spec in cs.JOB_SPECS:
        body = json.loads(cs.job_body(spec))
        assert body["ref"] == "main"
        allowed = tuple(spec.get("safe_modes") or ("live",))
        assert body["inputs"].get("mode", "live") in (*allowed, "live")
        assert body["inputs"].get("force", "false") == "false"


def test_payload_shape_matches_cronjob_org_api():
    spec = cs.JOB_SPECS[0]
    job = cs.job_payload(spec, PAT)["job"]
    assert job["enabled"] is True
    assert job["requestMethod"] == 1                      # POST
    assert job["requestTimeout"] == 60
    schedule = job["schedule"]
    assert schedule["timezone"] == "UTC"
    assert schedule["hours"] == spec["hours"]
    assert schedule["minutes"] == spec["minutes"]
    assert schedule["mdays"] == schedule["months"] == schedule["wdays"] == [-1]
    headers = job["extendedData"]["headers"]
    assert headers["Authorization"] == f"Bearer {PAT}"
    assert headers["X-GitHub-Api-Version"] == "2022-11-28"
    assert json.loads(job["extendedData"]["body"])["inputs"]["mode"] == "live"
    assert job["notification"]["onFailure"] is True


def test_safe_guard_rejects_a_forcing_job():
    bad = [{"title": "x", "workflow": "blockville_tiktok_4h.yml",
            "hours": [-1], "minutes": [0], "inputs": {"mode": "live", "force": "true"}}]
    with pytest.raises(RuntimeError):
        cs.assert_safe(bad)
    with pytest.raises(RuntimeError):
        cs.assert_safe([{"title": "x", "workflow": "some_other.yml", "hours": [-1], "minutes": [0]}])


def test_the_streams_come_first_and_housekeeping_is_allowed():
    assert [spec["workflow"] for spec in cs.JOB_SPECS[:2]] == [
        "blockville_tiktok_4h.yml",
        "blockville_youtube_4h.yml",
    ]
    assert all(spec["title"].startswith(cs.MANAGED_PREFIX) for spec in cs.JOB_SPECS)
    assert {spec["workflow"] for spec in cs.JOB_SPECS[2:]} == cs.HOUSEKEEPING_WORKFLOWS


def test_housekeeping_jobs_never_force_a_publish():
    for spec in cs.JOB_SPECS[2:]:
        assert (spec.get("inputs") or {}).get("force") in (None, "false")
    cs.assert_safe()  # must not raise for the whole real list


def test_a_housekeeping_job_cannot_smuggle_a_foreign_workflow():
    bad = [{"title": "x", "workflow": "deploy_prod.yml", "hours": [1], "minutes": [1], "inputs": {}}]
    with pytest.raises(RuntimeError):
        cs.assert_safe(bad)


def test_an_unknown_mode_is_refused():
    bad = [{"title": "x", "workflow": "v30_apex_watchdog.yml", "hours": [1], "minutes": [1],
            "inputs": {"mode": "retro_boost"}}]
    with pytest.raises(RuntimeError):
        cs.assert_safe(bad)


def test_stale_managed_jobs_are_deleted(monkeypatch):
    calls = []

    class Resp:
        status_code = 200
        content = b"{}"
        text = "{}"
        headers = {}

        @staticmethod
        def json():
            return {}

    class FakeRequests:
        @staticmethod
        def request(method, url, headers=None, json=None, timeout=None):
            calls.append((method, url))
            return Resp()

    jobs = [
        {"jobId": 8991682, "title": "Blockville • TikTok 4-5h trigger", "enabled": True},
        {"jobId": 8991683, "title": "Blockville • YouTube Shorts 4-5h trigger", "enabled": True},
        {"jobId": 8991684, "title": "Blockville • SEO localize (daily)", "enabled": True},
        {"jobId": 8991685, "title": "Blockville • Apex watchdog", "enabled": True},
        {"jobId": 8991686, "title": "Blockville • Heartbeat reseed", "enabled": True},
        {"jobId": 77, "title": "Someone else job", "enabled": True},
    ]
    monkeypatch.setattr(cs, "list_jobs", lambda requests_mod, headers: jobs)
    monkeypatch.setattr(cs, "state_entry", lambda *a, **k: {"job_id": a[3]})
    monkeypatch.setattr(cs, "_verify", lambda *a, **k: None)
    monkeypatch.setattr(cs, "write_receipt", lambda receipt: None)
    monkeypatch.setattr(cs.time, "sleep", lambda seconds: None)
    cs.sync(FakeRequests(), "key", "pat", ["CRONJOB_API_KEY", "GH_DISPATCH_PAT"])
    deleted = [url for method, url in calls if method == "DELETE"]
    assert deleted == ["https://api.cron-job.org/jobs/8991686"]


def test_plan_creates_missing_and_updates_existing():
    current = [{"jobId": 11, "title": cs.JOB_SPECS[0]["title"], "enabled": True},
               {"jobId": 12, "title": cs.JOB_SPECS[0]["title"], "enabled": False}]
    plan = {step["title"]: step for step in cs.plan_job_actions(cs.JOB_SPECS[:2], current)}
    tiktok = plan[cs.JOB_SPECS[0]["title"]]
    assert tiktok["action"] == "update"
    assert tiktok["job_id"] == 11
    assert tiktok["duplicates"] == [12]
    youtube = plan[cs.JOB_SPECS[1]["title"]]
    assert youtube == {"action": "create", "title": cs.JOB_SPECS[1]["title"], "job_id": None}


def test_receipt_never_contains_a_secret():
    receipt = cs.sanitized_receipt(
        [{"job_id": 1, "title": "t", "workflow": "w"}], ["CRONJOB_API_KEY", "GH_MONITOR_PAT"]
    )
    dumped = json.dumps(receipt)
    assert "Bearer" not in dumped
    assert "ghp_" not in dumped
    assert receipt["secrets_persisted_in_receipt"] is False


def test_dry_run_does_not_touch_the_network(monkeypatch, capsys):
    monkeypatch.setattr(cs, "CronRequest", object, raising=False)
    assert cs.main(["--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "would upsert" in out
    assert "Bearer" not in out


def test_secret_name_aliases_are_accepted(monkeypatch):
    for name in cs.CRON_KEY_NAMES:
        monkeypatch.setenv(name, "cron-key")
    monkeypatch.setenv("GH_DISPATCH_PAT", "pat")
    name, value = cs.require_any(cs.CRON_KEY_NAMES, "cron key")
    assert name == "CRONJOB_API_KEY" and value == "cron-key"
    name, value = cs.require_any(cs.PAT_NAMES, "pat")
    assert name == "GH_DISPATCH_PAT" and value == "pat"


def test_owner_named_pat_is_used_when_it_is_the_only_one(monkeypatch):
    for name in cs.PAT_NAMES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GH_DISPATCH_PAT", "pat-value")
    name, value = cs.require_any(cs.PAT_NAMES, "pat")
    assert (name, value) == ("GH_DISPATCH_PAT", "pat-value")


def test_failure_writes_a_redacted_error_receipt(monkeypatch, tmp_path):
    receipt_path = tmp_path / "receipt.json"
    monkeypatch.setattr(cs, "RECEIPT", receipt_path)
    for name in cs.CRON_KEY_NAMES + cs.PAT_NAMES:
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(RuntimeError):
        cs.main([])
    payload = json.loads(receipt_path.read_text())
    assert payload["status"] == "error"
    assert "not configured" in payload["error"]


def test_sanitize_error_redacts_the_secret_value(monkeypatch):
    monkeypatch.setenv("CRONJOB_API_KEY", "s3cr3t-value")
    assert "s3cr3t-value" not in cs.sanitize_error("boom s3cr3t-value boom")
