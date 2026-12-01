"""Owner platform policy (2026-12-01) must fail closed.

* YouTube Shorts runs independently on a random 4–5 h cadence.
* TikTok keeps its own independent 4–5 h stream.
* Facebook is disabled for good.
"""

from __future__ import annotations

import datetime as dt

import pytest

import blockville_social_episode as social
from blockville_shorts_only import (
    FACEBOOK_FLAG,
    assert_facebook_enabled,
    facebook_enabled,
)

DAY = dt.date(2026, 12, 2)


def test_facebook_is_off_by_default(monkeypatch):
    monkeypatch.delenv(FACEBOOK_FLAG, raising=False)
    assert facebook_enabled() is False
    with pytest.raises(RuntimeError) as excinfo:
        assert_facebook_enabled("unit-test")
    assert "FACEBOOK OFF" in str(excinfo.value)


def test_facebook_only_returns_when_the_owner_re_enables_it(monkeypatch):
    monkeypatch.setenv(FACEBOOK_FLAG, "1")
    assert facebook_enabled() is True
    assert_facebook_enabled("unit-test")  # must not raise


def test_facebook_cannot_be_requested_as_a_target(monkeypatch):
    monkeypatch.delenv(FACEBOOK_FLAG, raising=False)
    monkeypatch.setenv("BLOCKVILLE_SOCIAL_PLATFORMS", "youtube,facebook")
    with pytest.raises(RuntimeError):
        social.target_platforms()


def test_youtube_stream_is_youtube_only_and_uncapped(monkeypatch):
    monkeypatch.delenv(FACEBOOK_FLAG, raising=False)
    cap = social.resolve_platform_cap(
        ("youtube",),
        date_key="2026-12-02",
        day=DAY,
        expected=3,
        env_cap=3,
        bridge=False,
        tiktok_handoff=False,
        youtube_stream=True,
    )
    # The 4–5 h cadence, not a daily ramp, decides how often YouTube publishes.
    assert cap == social.YOUTUBE_STREAM_CAP > 4


def test_youtube_stream_refuses_a_cross_post(monkeypatch):
    monkeypatch.setenv(FACEBOOK_FLAG, "1")  # even a re-enabled Facebook is refused
    with pytest.raises(RuntimeError):
        social.resolve_platform_cap(
            ("youtube", "facebook"),
            date_key="2026-12-02",
            day=DAY,
            expected=3,
            env_cap=3,
            bridge=False,
            tiktok_handoff=False,
            youtube_stream=True,
        )
    with pytest.raises(RuntimeError):
        social.resolve_platform_cap(
            ("youtube", "tiktok"),
            date_key="2026-12-02",
            day=DAY,
            expected=3,
            env_cap=3,
            bridge=False,
            tiktok_handoff=False,
            youtube_stream=True,
        )
