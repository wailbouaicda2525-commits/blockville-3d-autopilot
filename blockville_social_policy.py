#!/usr/bin/env python3
"""Pure policy helpers for the unified Watch Block Ville social stream."""
from __future__ import annotations

import datetime as dt

APPROVAL = "OWNER-APPROVED-BLOCKVILLE-UNIFIED-SOCIAL-3-THEN-4-2026-12-02"
START_DATE = dt.date(2026, 12, 2)


def expected_cap(day: dt.date) -> int:
    """Return 0 pre-launch, 3 on campaign days 1–10, then 4 indefinitely."""
    campaign_day = (day - START_DATE).days + 1
    if campaign_day < 1:
        return 0
    return 3 if campaign_day <= 10 else 4


def initial_history() -> dict:
    """Start the unified stream at S01 EP07 without replaying EP01–EP06."""
    return {
        "policy": {
            "brand": "Watch Block Ville",
            "platforms": ["youtube_shorts", "facebook_reels", "tiktok"],
            "unified_start": "next unpublished after Dec 1 YouTube bridge; never before S01 EP07",
            "start_date_utc": START_DATE.isoformat(),
            "days_1_to_10": 3,
            "day_11_onward": 4,
            "random_us_eu_peak_windows": True,
            "same_episode_crossposted": True,
            "unique_miniature_per_episode": True,
        },
        "season_progress": {
            "short_season": 1,
            "short_ep_index": 7,
            "movie_season": 1,
            "movie_ep_index": 1,
        },
        "used_ids": [
            "ep01_credit_score", "ep02_gravity_tax", "ep03_mandatory_tip",
            "ep04_sleep_tax", "ep05_wifi_currency", "ep06_rent_auction",
        ],
        "episodes": [],
        "custom_seasons": {},
        "season_playlists": {},
    }


def assert_unique_miniature(history: dict, episode_id: str, digest: str) -> None:
    """Fail if a prior, different episode already owns this exact cover digest."""
    rows = list(history.get("episodes") or []) + list(history.get("pre_unified_miniatures") or [])
    for row in rows:
        if str(row.get("miniature_sha256") or "") == digest and str(row.get("episode_id") or "") != episode_id:
            raise RuntimeError(
                f"[MINIATURE UNIQUENESS] Cover for {episode_id} was already used by {row.get('episode_id')}"
            )
