"""The sync must survive cron-job.org's free-tier 429 bursts."""
import pytest

import sync_cronjob_org as cs


class _Resp:
    def __init__(self, status, headers=None, payload=None):
        self.status_code = status
        self.headers = headers or {}
        self.content = b"{}"
        self.text = "{}"
        self._payload = payload or {}

    def json(self):
        return self._payload


def test_a_429_storm_is_retried_within_the_budget(monkeypatch):
    calls = {"n": 0}

    def fake_request(method, url, headers=None, json=None, timeout=None):
        calls["n"] += 1
        if calls["n"] < 3:
            return _Resp(429, {"Retry-After": "3"})
        return _Resp(200, payload={"jobs": []})

    class FakeRequests:
        request = staticmethod(fake_request)

    slept = []
    monkeypatch.setattr(cs.time, "sleep", lambda s: slept.append(s))
    out = cs.cron_request(FakeRequests, "GET", "/jobs", {}, "list")
    assert out == {"jobs": []}
    assert calls["n"] == 3
    assert slept and all(s >= 3 for s in slept)


def test_a_permanent_429_fails_with_a_clear_message(monkeypatch):
    class FakeRequests:
        @staticmethod
        def request(method, url, headers=None, json=None, timeout=None):
            return _Resp(429)

    # an exhausted budget must fail loudly, and fast in the test
    monkeypatch.setattr(cs, "RETRY_BUDGET_SECONDS", 0.0)
    with pytest.raises(RuntimeError) as err:
        cs.cron_request(FakeRequests, "GET", "/jobs", {}, "cron-job.org list")
    assert "rate limit" in str(err.value)
