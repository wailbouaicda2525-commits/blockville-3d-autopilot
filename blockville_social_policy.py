#!/usr/bin/env python3
"""Pure policy helpers for the unified Watch Block Ville social stream."""
from __future__ import annotations

import datetime as dt

from blockville_miniature_uniqueness import (
    FINGERPRINT_VERSION,
    MAX_VISUAL_SCORE,
    visual_similarity,
)

PUBLISHED_STATUSES = {"sent", "published", "complete", "completed", "success", "uploaded"}
APPROVAL = "OWNER-APPROVED-BLOCKVILLE-UNIFIED-SOCIAL-3-THEN-4-2026-12-02"
START_DATE = dt.date(2026, 12, 2)


def expected_cap(day: dt.date) -> int:
    """Return 0 pre-launch, 3 on campaign days 1–10, then 4 indefinitely."""
    campaign_day = (day - START_DATE).days + 1
    if campaign_day < 1:
        return 0
    return 3 if campaign_day <= 10 else 4


def initial_history() -> dict:
    """Start after the four confirmed public Shorts, at S01 EP05."""
    return {
        "policy": {
            "brand": "Watch Block Ville",
            "platforms": ["youtube_shorts"],
            "cadence": "one YouTube Short randomly between 4h and 5h after the previous upload",
            "independence": "YouTube and TikTok each run their own 3x/day US-Eastern stream; the phase difference is irrelevant",
            "facebook": "disabled by owner policy (2026-12-01)",
            "unified_start": "next unpublished public YouTube episode",
            "start_date_utc": START_DATE.isoformat(),
            "random_us_eu_peak_windows": False,
            "same_episode_crossposted": False,
            "unique_miniature_per_episode": True,
            "visual_fingerprint_version": FINGERPRINT_VERSION,
            "perceptual_similarity_fail_closed": True,
            "deterministic_episode_art_direction": True,
        },
        "season_progress": {
            "short_season": 1,
            "short_ep_index": 5,
            "movie_season": 1,
            "movie_ep_index": 1,
        },
        "used_ids": [
            "ep01_credit_score", "ep02_gravity_tax", "ep03_mandatory_tip",
            "ep04_sleep_tax",
        ],
        "episodes": [],
        "pre_unified_miniatures": [],
        "custom_seasons": {},
        "season_playlists": {},
    }


def assert_unique_miniature(
    history: dict,
    episode_id: str,
    digest: str,
    fingerprint: dict,
    art_direction: dict | None = None,
) -> dict:
    """Fail closed when a different episode owns an exact or visual near-copy.

    Retrying/cross-posting one episode is intentionally allowed.  Crossing an
    episode boundary requires a new SHA-256, a supported perceptual fingerprint,
    a distinct art-direction recipe, and a similarity score below the guard.
    """
    if not digest:
        raise RuntimeError("[MINIATURE UNIQUENESS] Candidate SHA-256 is missing")
    if not isinstance(fingerprint, dict) or fingerprint.get("version") != FINGERPRINT_VERSION:
        raise RuntimeError("[MINIATURE UNIQUENESS] Candidate visual fingerprint is missing or unsupported")

    rows = list(history.get("episodes") or []) + list(history.get("pre_unified_miniatures") or [])
    closest: dict | None = None
    candidate_recipe = str((art_direction or {}).get("recipe") or "")
    for row in rows:
        prior_episode = str(row.get("miniature_identity") or row.get("episode_id") or "")
        if not prior_episode or prior_episode == episode_id:
            continue
        if str(row.get("miniature_sha256") or "") == digest:
            raise RuntimeError(
                f"[MINIATURE UNIQUENESS] Cover for {episode_id} was already used by {prior_episode}"
            )

        prior_fingerprint = row.get("miniature_fingerprint")
        # Every cover produced by the corrected publisher must remain auditable.
        # Legacy rows without either a digest or fingerprint are handled by the
        # pre-unified YouTube backfill and are not misrepresented as checked.
        if row.get("miniature_sha256") and not prior_fingerprint:
            raise RuntimeError(
                f"[MINIATURE UNIQUENESS] Prior cover for {prior_episode} has no visual fingerprint"
            )
        if prior_fingerprint:
            # Vertical Shorts and complete 16:9 movie posters are separate visual
            # canvases; enforce uniqueness within each comparable format.
            if prior_fingerprint.get("normalized") != fingerprint.get("normalized"):
                continue
            metrics = visual_similarity(fingerprint, prior_fingerprint)
            if closest is None or float(metrics["score"]) > float(closest["score"]):
                closest = {"episode_id": prior_episode, **metrics}
            if metrics["near_duplicate"]:
                raise RuntimeError(
                    "[MINIATURE VISUAL DUPLICATE] "
                    f"{episode_id} is too similar to {prior_episode}: "
                    f"score={metrics['score']:.3f}, layout={metrics['layout_similarity']:.3f}, "
                    f"colour={metrics['colour_similarity']:.3f}"
                )

        prior_recipe = str((row.get("miniature_art_direction") or {}).get("recipe") or "")
        if candidate_recipe and prior_recipe == candidate_recipe:
            raise RuntimeError(
                f"[MINIATURE ART DIRECTION] {episode_id} reused {prior_episode}'s recipe {candidate_recipe}"
            )

    return {
        "visual_unique": True,
        "fingerprint_version": FINGERPRINT_VERSION,
        "maximum_similarity": MAX_VISUAL_SCORE,
        "closest_prior": closest,
    }


def published_episode(history: dict, season_num: int, ep_num: int) -> dict | None:
    """The ledger row for this exact episode, if the stream already published it.

    The slot guard (`social_slot`) is useless against a repeat: every run invents
    a new slot name, so `stream-20261202T1150` and `stream-20261202T1235` never
    collide even when both upload S1 EP11. Episode identity is the only stable
    key, and on 2026-12-02 its absence put two different "S1 EP11" videos on the
    channel.
    """
    for row in history.get("episodes") or []:
        try:
            row_season = int(row.get("season_num", 1) or 1)
            row_ep = int(row.get("ep_num", 0) or 0)
        except (TypeError, ValueError):
            continue
        if row_season != int(season_num) or row_ep != int(ep_num):
            continue
        # Only a *published* row blocks a retry. A staged/partial row (a render
        # that died before the upload) must stay resumable, otherwise one crashed
        # run would freeze the stream for good.
        if row.get("published_at_utc") or row.get("completed_at_utc"):
            return row
        if str(row.get("status") or "").lower() in PUBLISHED_STATUSES:
            return row
    return None


def assert_episode_not_published(history: dict, season_num: int, ep_num: int) -> None:
    """Fail closed when the episode is already in the ledger."""
    row = published_episode(history, season_num, ep_num)
    if row is None:
        return
    stamp = (
        row.get("published_at_utc")
        or row.get("completed_at_utc")
        or row.get("created_at_utc")
        or "unknown time"
    )
    raise RuntimeError(
        f"S{int(season_num)} EP{int(ep_num):02d} is already published ({stamp}) — "
        "refusing to publish the same episode twice"
    )
