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
        assert body["inputs"].get("mode", "live") == "live"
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


def test_failure_writes_a_redacted_error_receipt(monkeypatch, tmp_path):
    receipt_path = tmp_path / "receipt.json"
    monkeypatch.setattr(cs, "RECEIPT", receipt_path)
    monkeypatch.delenv("CRONJOB_API_KEY", raising=False)
    monkeypatch.delenv("GH_MONITOR_PAT", raising=False)
    with pytest.raises(RuntimeError):
        cs.main([])
    payload = json.loads(receipt_path.read_text())
    assert payload["status"] == "error"
    assert "CRONJOB_API_KEY is not configured" in payload["error"]


def test_sanitize_error_redacts_the_secret_value(monkeypatch):
    monkeypatch.setenv("CRONJOB_API_KEY", "s3cr3t-value")
    assert "s3cr3t-value" not in cs.sanitize_error("boom s3cr3t-value boom")
