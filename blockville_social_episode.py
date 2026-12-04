#!/usr/bin/env python3
"""Watch Block Ville Shorts publisher (YouTube Shorts, historically + Reels/TikTok).

Policy (owner, 2026-12-01):
  * **YouTube Shorts** runs on its own three-a-day US-Eastern slots
    (``.github/workflows/blockville_youtube_4h.yml``) against its own ledger
    counter, independent of TikTok, which keeps its own 3x/day stream;
  * **Facebook is disabled** — every Facebook entry point fails closed unless
    ``BLOCKVILLE_FACEBOOK_ENABLED=1`` (see :mod:`blockville_shorts_only`);
  * legacy bridge/ramp modes are kept only for the historical 2026-12-01 ledger;
  * the exact same MP4 is cross-posted to every active platform;
  * every episode has a never-reused professional miniature;
  * unified progression starts at the next actually public YouTube episode
    (currently S01 EP05) and never trusts deleted/unavailable ledger rows.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import tempfile
from pathlib import Path

import requests

from audio_engine_v1 import build_episode_audio
from blockville_miniature_uniqueness import build_visual_fingerprint, sha256_file
from blockville_platform_specs import (
    SHARED_MAX_SECONDS, SHARED_MIN_SECONDS, assert_platform_media,
)
from blockville_shorts_only import assert_facebook_enabled
from blockville_variety import assign as assign_variety
from blockville_social_policy import (
    APPROVAL, assert_episode_not_published, assert_unique_miniature, expected_cap,
    initial_history,
)
from blockville_tiktok_episode import (
    build_caption,
    find_blockville_tiktok_channel,
    media_qa,
    publish_now as publish_tiktok_now,
    upload_release_asset,
    wait_sent,
)
from publisher_facebook_v1 import fb_is_configured, set_fb_reel_cover, upload_fb_reel
from publisher_youtube_v1 import set_youtube_video_thumbnail, upload_video_to_youtube
from renderer_v1 import render_episode
from run_daily_blockville import _build_next_episode_teaser, _prepend_frame0_miniature
from seasons_engine_v1 import advance_season_progress, get_next_season_episode, get_season_spec
from story_director_v1 import generate_season_short
from thumbnail_engine_v1 import (
    extract_vertical_reel_cover_9x16,
    generate_blockville_miniature,
    miniature_art_direction,
)

UTC = dt.timezone.utc


def load_json(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def authorize() -> None:
    if os.environ.get("BLOCKVILLE_SOCIAL_PUBLISH_ENABLED", "") != "1":
        raise RuntimeError("Unified Watch Block Ville social publishing is disabled")
    if os.environ.get("BLOCKVILLE_SOCIAL_APPROVAL_TOKEN", "") != APPROVAL:
        raise RuntimeError("Unified Watch Block Ville social approval token is invalid")


def target_platforms() -> tuple[str, ...]:
    raw = os.environ.get("BLOCKVILLE_SOCIAL_PLATFORMS", "youtube,facebook,tiktok")
    requested = tuple(dict.fromkeys(part.strip().lower() for part in raw.split(",") if part.strip()))
    allowed = {"youtube", "facebook", "tiktok"}
    if not requested or any(platform not in allowed for platform in requested):
        raise RuntimeError(f"Invalid Watch Block Ville social platforms: {requested}")
    if "facebook" in requested:
        # Owner policy: Facebook Reels are switched off for good.
        assert_facebook_enabled("blockville_social_episode")
    return requested


def download(url: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=180) as response:
        response.raise_for_status()
        with path.open("wb") as fh:
            for chunk in response.iter_content(1024 * 1024):
                if chunk:
                    fh.write(chunk)


def _youtube_thumbnail_baseline(video_id: str) -> dict | None:
    """Fetch the best obtainable public YouTube cover and fingerprint its 9:16 core."""
    for variant in ("maxresdefault", "sddefault", "hqdefault"):
        url = f"https://i.ytimg.com/vi/{video_id}/{variant}.jpg"
        try:
            response = requests.get(url, timeout=30)
            if response.status_code != 200 or not response.content:
                continue
            with tempfile.NamedTemporaryFile(suffix=".jpg") as handle:
                handle.write(response.content)
                handle.flush()
                fingerprint = build_visual_fingerprint(handle.name)
                digest = sha256_file(handle.name)
            return {
                "miniature_sha256": digest,
                "miniature_fingerprint": fingerprint,
                "fingerprint_status": "captured",
                "fingerprint_source": url,
                "youtube_video_id": video_id,
            }
        except Exception as exc:
            print(f"[MINIATURE BASELINE WARN] {video_id}/{variant}: {exc}", flush=True)
    return None


def reconcile_pre_unified_miniatures(history: dict, ledgers: list[Path]) -> None:
    """Persist perceptual baselines for every obtainable pre-unified Short cover."""
    candidates: dict[str, dict] = {}
    for ledger in ledgers:
        if not ledger.exists():
            continue
        data = load_json(ledger, {})
        for row in data.get("episodes") or data.get("posts") or []:
            if row.get("youtube_deleted"):
                continue
            mode = row.get("mode")
            if mode not in (None, "short", "facebook_reel") and row.get("platform") != "tiktok":
                continue
            episode_id = str(row.get("episode_id") or "")
            if not episode_id:
                continue
            item = candidates.setdefault(episode_id, {"episode_id": episode_id, "video_ids": []})
            video_id = str(row.get("video_id") or "")
            if video_id and video_id not in item["video_ids"]:
                item["video_ids"].append(video_id)
            if row.get("miniature_fingerprint"):
                item["embedded"] = {
                    "miniature_sha256": str(row.get("miniature_sha256") or ""),
                    "miniature_fingerprint": row["miniature_fingerprint"],
                    "miniature_art_direction": row.get("miniature_art_direction"),
                    "fingerprint_status": "captured",
                    "fingerprint_source": str(row.get("fingerprint_source") or ledger),
                }

    baselines = history.setdefault("pre_unified_miniatures", [])
    by_episode = {str(row.get("episode_id") or ""): row for row in baselines}
    for episode_id, item in candidates.items():
        existing = by_episode.get(episode_id)
        if existing and existing.get("miniature_fingerprint"):
            continue
        captured = item.get("embedded")
        if not captured:
            for video_id in item["video_ids"]:
                captured = _youtube_thumbnail_baseline(video_id)
                if captured:
                    break
        if not captured:
            # A deleted/404 YouTube row or a platform-only ledger entry is not a
            # published-cover baseline and must not advance the YouTube sequence.
            if existing is not None and not existing.get("miniature_fingerprint"):
                baselines.remove(existing)
                by_episode.pop(episode_id, None)
            continue
        row = existing or {"episode_id": episode_id}
        row.update(captured)
        print(f"[MINIATURE BASELINE] Captured visual fingerprint for {episode_id}", flush=True)
        if existing is None:
            baselines.append(row)
            by_episode[episode_id] = row


def reconcile_unified_start(history: dict) -> None:
    """Backfill old covers and start after all non-deleted pre-unification episodes."""
    ledgers = [
        Path("published_history.json"),
        Path("state/facebook_reels_history.json"),
        Path("state/blockville_tiktok_history.json"),
    ]
    reconcile_pre_unified_miniatures(history, ledgers)
    if history.get("episodes"):
        return
    max_ep = int((history.get("season_progress") or {}).get("short_ep_index", 5)) - 1
    confirmed_public = {
        str(row.get("episode_id") or "")
        for row in history.get("pre_unified_miniatures") or []
        if row.get("miniature_fingerprint")
    }
    youtube_ledger = Path("published_history.json")
    if youtube_ledger.exists():
        data = load_json(youtube_ledger, {})
        for row in data.get("episodes") or []:
            if row.get("youtube_deleted") or row.get("mode") != "short":
                continue
            if int(row.get("season_num") or 1) != 1:
                continue
            if str(row.get("episode_id") or "") not in confirmed_public:
                continue
            max_ep = max(max_ep, int(row.get("ep_num") or 0))
    next_ep = min(28, max(5, max_ep + 1))
    history.setdefault("season_progress", {})["short_season"] = 1
    history["season_progress"]["short_ep_index"] = next_ep
    spec = get_season_spec(1, history)
    used = history.setdefault("used_ids", [])
    for row in spec["episodes"][: next_ep - 1]:
        if row[0] not in used:
            used.append(row[0])
    print(f"[UNIFIED RECONCILE] Highest pre-unification S01 episode={max_ep}; starting EP{next_ep:02d}", flush=True)


def render_and_stage(history: dict, work: Path, platforms: tuple[str, ...]) -> dict:
    reconcile_unified_start(history)
    season, slot = get_next_season_episode(history, mode="short")
    if not history.get("episodes") and (
        int(season["season_num"]) < 1
        or (int(season["season_num"]) == 1 and int(slot["ep_num"]) < 5)
    ):
        raise RuntimeError(f"Unified Watch Block Ville stream cannot replay before S01 EP05; got S{season['season_num']} EP{slot['ep_num']}")

    episode = generate_season_short(season, slot)
    episode["next_ep_teaser"] = _build_next_episode_teaser(history, "short", season["season_num"], slot["ep_num"])
    episode_id = str(slot["ep_slug"])
    stamp = dt.datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    ep_dir = work / f"S{season['season_num']:02d}E{slot['ep_num']:02d}_{episode_id}_{stamp}"
    ep_dir.mkdir(parents=True, exist_ok=True)

    variety = assign_variety(f"S{season['season_num']}EP{slot['ep_num']:02d}")
    print(f"[VARIETY] {episode_id}: {variety['voice_name']} + {variety['template_name']}", flush=True)
    timeline_path, audio_path, timeline = build_episode_audio(
        episode, str(ep_dir), fps=24, aspect="9:16",
        min_dur=SHARED_MIN_SECONDS, max_dur=SHARED_MAX_SECONDS, variety=variety,
    )
    video = ep_dir / f"S{season['season_num']:02d}E{slot['ep_num']:02d}_{episode_id}_social.mp4"
    raw_cover = ep_dir / "raw_cover.jpg"
    clean_shot = ep_dir / "clean_shot.jpg"
    mini_safe = ep_dir / f"S{season['season_num']:02d}E{slot['ep_num']:02d}_miniature_youtube.jpg"
    render_info = render_episode(
        Path(timeline_path), Path(audio_path), video, raw_cover,
        workers=3, chunk_frames=120, clean_shot_out=clean_shot,
    )
    generate_blockville_miniature(clean_shot, episode, mini_safe, aspect="9:16")
    mini_vertical = ep_dir / f"S{season['season_num']:02d}E{slot['ep_num']:02d}_miniature_vertical.jpg"
    extract_vertical_reel_cover_9x16(mini_safe, mini_vertical)

    # The native 9:16 file is the one and only platform cover: YouTube,
    # Facebook and TikTok's baked first frame all receive this exact file.
    mini_digest = sha256_file(mini_vertical)
    mini_fingerprint = build_visual_fingerprint(mini_vertical)
    art_direction = miniature_art_direction(episode)
    visual_check = assert_unique_miniature(
        history, episode_id, mini_digest, mini_fingerprint, art_direction
    )

    # Bake only after the fail-closed visual gate passes.
    _prepend_frame0_miniature(video, mini_vertical, fps=24, hold_sec=0.8)
    qa = media_qa(video, mini_vertical)
    qa["renderer_duration_seconds"] = round(float(render_info["duration"]), 3)

    # Stage every asset before the first platform write. A partial platform outage
    # can then resume the exact same episode without re-rendering or duplicating it.
    # Per-platform assets: YouTube requires a 1280x720 (16:9) custom thumbnail,
    # Facebook Reels and TikTok want the native 1080x1920 vertical cover.
    youtube_thumb = mini_safe
    video_url = upload_release_asset(video)
    cover_url = upload_release_asset(mini_vertical)
    youtube_thumb_url = upload_release_asset(youtube_thumb)
    platform_reports = {}
    if "youtube" in platforms:
        platform_reports["youtube"] = assert_platform_media(
            "youtube_shorts", video, youtube_thumb, cover_kind="thumbnail"
        )
    if "facebook" in platforms:
        platform_reports["facebook"] = assert_platform_media(
            "facebook_reels", video, mini_vertical
        )
    return {
        "episode": episode,
        "timeline": timeline,
        "season_num": int(season["season_num"]),
        "ep_num": int(slot["ep_num"]),
        "episode_id": episode_id,
        "playlist_title": slot.get("playlist_title", ""),
        "assets": {
            "video_url": video_url,
            "video_name": video.name,
            "cover_url": cover_url,
            "cover_name": mini_vertical.name,
            "youtube_thumb_url": youtube_thumb_url,
            "youtube_thumb_name": youtube_thumb.name,
        },
        "platform_specs": platform_reports,
        "miniature_sha256": mini_digest,
        "miniature_fingerprint": mini_fingerprint,
        "miniature_art_direction": art_direction,
        "miniature_visual_check": visual_check,
        "qa": qa,
        "platforms": {platform: {"status": "pending"} for platform in platforms},
        "created_at_utc": dt.datetime.now(UTC).isoformat(),
    }


def localize_assets(plan: dict, work: Path) -> tuple[Path, Path, Path]:
    assets = plan["assets"]
    video = work / assets["video_name"]
    cover = work / assets["cover_name"]
    # Older pending plans predate the dedicated 1280x720 YouTube thumbnail.
    youtube_thumb = work / (assets.get("youtube_thumb_name") or assets["cover_name"])
    pairs = [(assets["video_url"], video), (assets["cover_url"], cover)]
    if assets.get("youtube_thumb_url"):
        pairs.append((assets["youtube_thumb_url"], youtube_thumb))
    for url, path in pairs:
        if not path.exists():
            download(url, path)
    if sha256_file(cover) != plan["miniature_sha256"]:
        raise RuntimeError("Staged unified miniature digest mismatch")
    if plan.get("miniature_fingerprint"):
        if build_visual_fingerprint(cover) != plan["miniature_fingerprint"]:
            raise RuntimeError("Staged unified miniature visual fingerprint mismatch")
    return video, cover, youtube_thumb


def sync_history_row(history: dict, plan: dict, date_key: str, slot_name: str) -> dict:
    rows = history.setdefault("episodes", [])
    row = next((r for r in rows if r.get("content_key") == plan["content_key"]), None)
    if row is None:
        row = {
            "content_key": plan["content_key"],
            "date": date_key,
            "social_slot": slot_name,
            "season_num": plan["season_num"],
            "ep_num": plan["ep_num"],
            "episode_id": plan["episode_id"],
            "title": plan["episode"].get("title", ""),
            "miniature_sha256": plan["miniature_sha256"],
            "miniature_fingerprint": plan["miniature_fingerprint"],
            "miniature_art_direction": plan["miniature_art_direction"],
            "miniature_visual_check": plan["miniature_visual_check"],
            "miniature_unique": True,
            "miniature_visual_unique": True,
            "same_episode_crossposted": True,
            "status": "partial",
            "platforms": plan["platforms"],
            "created_at_utc": plan["created_at_utc"],
        }
        rows.append(row)
    else:
        row["platforms"] = plan["platforms"]
        for key in (
            "miniature_sha256", "miniature_fingerprint", "miniature_art_direction",
            "miniature_visual_check",
        ):
            row[key] = plan[key]
        row["miniature_unique"] = True
        row["miniature_visual_unique"] = True
    return row


YOUTUBE_STREAM_CAP = 10_000


def resolve_platform_cap(
    targets: tuple[str, ...],
    *,
    date_key: str,
    day: dt.date,
    expected: int,
    env_cap: int,
    bridge: bool,
    tiktok_handoff: bool,
    youtube_stream: bool,
) -> int:
    """Validate the owner platform policy for this run; return the daily cap.

    Fails closed: any combination the owner did not ask for raises instead of
    publishing something slightly different.
    """
    if youtube_stream:
        # Owner policy (2026-12-01): YouTube Shorts runs on its own randomized
        # three-a-day US slots (blockville_youtube_4h.yml), never waits for TikTok,
        # which keeps its own 4-5 h stream. The phase difference is irrelevant.
        if set(targets) != {"youtube"}:
            raise RuntimeError(
                f"YouTube stream publishes YouTube only; got {sorted(targets)}"
            )
        if bridge or tiktok_handoff:
            raise RuntimeError("YouTube stream cannot be combined with bridge/handoff modes")
        print(
            "[YOUTUBE STREAM] independent three-a-day US slots; the daily ramp cap does not apply.",
            flush=True,
        )
        return YOUTUBE_STREAM_CAP
    if bridge:
        if day != dt.date(2026, 12, 1) or set(targets) != {"youtube", "facebook"} or env_cap != 3:
            raise RuntimeError(
                f"Invalid Dec 1 bridge: date={date_key} platforms={targets} cap={env_cap}"
            )
        return 3
    if tiktok_handoff:
        # Historical mode: TikTok is owned by blockville_tiktok_stream.py.
        if expected == 0 or env_cap != expected or set(targets) != {"youtube", "facebook"}:
            raise RuntimeError(
                f"TikTok handoff mismatch: date={date_key} expected_cap={expected} "
                f"env_cap={env_cap} platforms={targets}"
            )
        print(
            "[TIKTOK HANDOFF] TikTok is published by the 4-hourly single-frame stream; "
            "this run publishes YouTube + Facebook only.",
            flush=True,
        )
        return expected
    if expected == 0 or env_cap != expected or set(targets) != {"youtube", "facebook", "tiktok"}:
        raise RuntimeError(
            f"Social ramp mismatch: date={date_key} expected_cap={expected} env_cap={env_cap} platforms={targets}"
        )
    return expected


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", default="state/blockville_social_history.json")
    parser.add_argument("--pending", default="state/blockville_social_pending.json")
    parser.add_argument("--receipt", default="state/blockville_social_receipt.json")
    parser.add_argument("--work-dir", default="")
    args = parser.parse_args()

    authorize()
    targets = target_platforms()
    now = dt.datetime.now(UTC)
    date_key = now.strftime("%Y-%m-%d")
    slot_name = os.environ.get("BLOCKVILLE_SOCIAL_SLOT", "").strip()
    if not slot_name:
        raise RuntimeError("BLOCKVILLE_SOCIAL_SLOT is required")

    history_path = Path(args.history)
    pending_path = Path(args.pending)
    receipt_path = Path(args.receipt)
    history = load_json(history_path, initial_history())
    pending = load_json(pending_path, None)
    reconcile_unified_start(history)
    bridge = os.environ.get("BLOCKVILLE_SOCIAL_BRIDGE_MODE", "0") == "1"
    tiktok_handoff = os.environ.get("BLOCKVILLE_SOCIAL_TIKTOK_HANDOFF", "0") == "1"
    youtube_stream = os.environ.get("BLOCKVILLE_SOCIAL_YOUTUBE_STREAM", "0") == "1"
    stage_only = os.environ.get("BLOCKVILLE_SOCIAL_STAGE_ONLY", "0") == "1"
    expected = expected_cap(now.date())
    raw_cap = os.environ.get("BLOCKVILLE_SOCIAL_DAILY_CAP", "").strip()
    env_cap = int(raw_cap) if raw_cap else expected
    cap = resolve_platform_cap(
        targets,
        date_key=date_key,
        day=now.date(),
        expected=expected,
        env_cap=env_cap,
        bridge=bridge,
        tiktok_handoff=tiktok_handoff,
        youtube_stream=youtube_stream,
    )

    if pending is None:
        # Episode identity is the only durable guard: two runs of the same
        # 4h-5h window both plan S1 EP11 and both upload it, one of them with a
        # freshly LLM-written script. Refuse before rendering anything.
        preview_season, preview_slot = get_next_season_episode(history, mode="short")
        assert_episode_not_published(
            history, preview_season["season_num"], preview_slot["ep_num"]
        )
        today_rows = [r for r in history.get("episodes") or [] if r.get("date") == date_key]
        if any(r.get("social_slot") == slot_name for r in today_rows):
            raise RuntimeError(f"Duplicate Watch Block Ville social slot blocked: {date_key}/{slot_name}")
        if len(today_rows) >= cap:
            raise RuntimeError(f"Watch Block Ville daily social cap reached: {len(today_rows)}/{cap}")

    work = Path(args.work_dir) if args.work_dir else Path(tempfile.mkdtemp(prefix="blockville_social_"))
    work.mkdir(parents=True, exist_ok=True)
    if pending is None:
        pending = render_and_stage(history, work, targets)
        pending["date"] = date_key
        pending["social_slot"] = slot_name
        pending["content_key"] = f"{date_key}:{slot_name}:{pending['episode_id']}"
        save_json(pending_path, pending)
    else:
        print(f"[SOCIAL RESUME] Resuming {pending['content_key']} from staged exact assets", flush=True)
        date_key = str(pending["date"])
        slot_name = str(pending["social_slot"])

    video, cover, youtube_thumb = localize_assets(pending, work)
    # Migrate a never-uploaded pending plan created by an older checkout, but do
    # not allow it to reach any platform without the new perceptual gate.
    if not pending.get("miniature_fingerprint"):
        pending["miniature_fingerprint"] = build_visual_fingerprint(cover)
    if not pending.get("miniature_art_direction"):
        pending["miniature_art_direction"] = miniature_art_direction(pending["episode"])
    pending["miniature_visual_check"] = assert_unique_miniature(
        history,
        pending["episode_id"],
        pending["miniature_sha256"],
        pending["miniature_fingerprint"],
        pending["miniature_art_direction"],
    )
    save_json(pending_path, pending)
    if stage_only:
        # Dry run: everything was rendered, gated and validated against each
        # platform's official spec, but nothing is published and nothing is
        # consumed — the staged pending post is discarded so the episode stays
        # available for the real run.
        report = {
            "mode": "stage_only",
            "episode_id": pending["episode_id"],
            "season": pending["season_num"],
            "episode": pending["ep_num"],
            "platforms": list(pending["platforms"]),
            "platform_specs": pending.get("platform_specs") or {},
            "qa": pending["qa"],
            "miniature_visual_check": pending["miniature_visual_check"],
        }
        pending_path.unlink(missing_ok=True)
        print("[STAGE ONLY] " + json.dumps(report, ensure_ascii=False), flush=True)
        return 0
    row = sync_history_row(history, pending, date_key, slot_name)
    save_json(history_path, history)
    receipt = {
        "brand": "Watch Block Ville",
        "content_key": pending["content_key"],
        "episode_id": pending["episode_id"],
        "season": pending["season_num"],
        "episode": pending["ep_num"],
        "date": date_key,
        "slot": slot_name,
        "status": "partial",
        "platforms": pending["platforms"],
        "miniature_sha256": pending["miniature_sha256"],
        "miniature_fingerprint": pending["miniature_fingerprint"],
        "miniature_art_direction": pending["miniature_art_direction"],
        "miniature_visual_check": pending["miniature_visual_check"],
        "miniature_unique": True,
        "miniature_visual_unique": True,
        "same_episode_crossposted": True,
        "platform_specs": pending.get("platform_specs") or {},
        "tiktok_owner": "blockville_tiktok_stream.py (4h cadence)",
        "facebook_owner": "disabled by owner policy (2026-12-01)",
        **pending["qa"],
    }
    save_json(receipt_path, receipt)

    try:
        if "youtube" in pending["platforms"]:
            yt_state = pending["platforms"]["youtube"]
            if yt_state["status"] == "pending":
                yt = upload_video_to_youtube(
                    mp4_path=video,
                    thumb_jpg_path=youtube_thumb,
                    episode=pending["episode"],
                    timeline=pending["timeline"],
                    is_short=True,
                    privacy="public",
                    publish_at_utc=None,
                )
                thumb_set = bool(yt.get("thumbnail_set"))
                pending["platforms"]["youtube"] = {
                    "status": "sent" if thumb_set else "video_uploaded",
                    "video_id": yt["video_id"], "url": yt["url"],
                    "playlist_id": yt.get("playlist_id", ""), "thumbnail_set": thumb_set,
                }
                save_json(pending_path, pending)
                row["platforms"] = pending["platforms"]
                save_json(history_path, history)
                yt_state = pending["platforms"]["youtube"]
            if yt_state["status"] == "video_uploaded":
                if not set_youtube_video_thumbnail(yt_state["video_id"], youtube_thumb, is_short=True):
                    raise RuntimeError(f"YouTube miniature is not set on {yt_state['video_id']}")
                yt_state["status"] = "sent"
                yt_state["thumbnail_set"] = True
                save_json(pending_path, pending)
                row["platforms"] = pending["platforms"]
                save_json(history_path, history)

        if "facebook" in pending["platforms"]:
            fb_state = pending["platforms"]["facebook"]
            if fb_state["status"] == "pending":
                if not fb_is_configured():
                    raise RuntimeError("Watch Block Ville Facebook credentials are missing")
                fb_id = upload_fb_reel(video, pending["episode"])
                if not fb_id:
                    raise RuntimeError("Facebook Reel returned no video id")
                pending["platforms"]["facebook"] = {
                    "status": "video_uploaded", "reel_id": str(fb_id), "thumbnail_set": False,
                }
                save_json(pending_path, pending)
                row["platforms"] = pending["platforms"]
                save_json(history_path, history)
                fb_state = pending["platforms"]["facebook"]
            if fb_state["status"] == "video_uploaded":
                set_fb_reel_cover(fb_state["reel_id"], cover)
                fb_state["status"] = "sent"
                fb_state["thumbnail_set"] = True
                save_json(pending_path, pending)
                row["platforms"] = pending["platforms"]
                save_json(history_path, history)

        if "tiktok" in pending["platforms"]:
            tt_state = pending["platforms"]["tiktok"]
            if tt_state["status"] == "pending":
                org_id, channel_id, channel_name = find_blockville_tiktok_channel()
                accepted = publish_tiktok_now(channel_id, video, build_caption(pending["episode"]))
                pending["platforms"]["tiktok"] = {
                    "status": "accepted", "post_id": str(accepted["id"]),
                    "org_id": org_id, "channel_id": channel_id, "channel": channel_name,
                }
                save_json(pending_path, pending)
                row["platforms"] = pending["platforms"]
                save_json(history_path, history)
                tt_state = pending["platforms"]["tiktok"]
            if tt_state["status"] == "accepted":
                verified = wait_sent(tt_state["org_id"], tt_state["channel_id"], tt_state["post_id"])
                tt_state["status"] = "sent"
                tt_state["external_link"] = verified.get("externalLink")
                save_json(pending_path, pending)
                row["platforms"] = pending["platforms"]
                save_json(history_path, history)

        if not all(v.get("status") == "sent" for v in pending["platforms"].values()):
            raise RuntimeError(f"Unified social episode is incomplete: {pending['platforms']}")

        advance_season_progress(
            history, mode="short", season_num=pending["season_num"], ep_num=pending["ep_num"]
        )
        if pending["episode_id"] not in history.setdefault("used_ids", []):
            history["used_ids"].append(pending["episode_id"])
        row["platforms"] = pending["platforms"]
        row["status"] = "sent"
        row["completed_at_utc"] = dt.datetime.now(UTC).isoformat()
        yt_playlist = (pending["platforms"].get("youtube") or {}).get("playlist_id")
        if yt_playlist:
            history.setdefault("season_playlists", {})[f"s{pending['season_num']}_short"] = yt_playlist
        save_json(history_path, history)
        receipt["platforms"] = pending["platforms"]
        receipt["status"] = "sent"
        receipt["completed_at_utc"] = row["completed_at_utc"]
        save_json(receipt_path, receipt)
        pending_path.unlink(missing_ok=True)
        print(f"[BLOCKVILLE UNIFIED SOCIAL SENT] {json.dumps(receipt, ensure_ascii=False, sort_keys=True)}", flush=True)
        return 0
    except Exception as exc:
        row["platforms"] = pending["platforms"]
        row["status"] = "partial"
        row["last_error"] = str(exc)[:500]
        row["updated_at_utc"] = dt.datetime.now(UTC).isoformat()
        save_json(history_path, history)
        receipt["platforms"] = pending["platforms"]
        receipt["last_error"] = str(exc)[:500]
        save_json(receipt_path, receipt)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
