#!/usr/bin/env python3
"""Watch Block Ville — TikTok stream, one episode every 4 hours.

Owner policy (2026-12-01):

* the stream restarts at **Season 1 Episode 01** and advances one episode per run;
* **one video every 4 hours** (six per day), forever;
* every video is a native 1080x1920, +60 s episode rendered at 30 fps;
* every video carries the owner's **clean poster cover** — real 3D frame, one
  thin frame, one huge name — baked as **exactly one frame at 0.000 s**
  (1/30 s) with ``thumbnailOffset = 0``, so the poster is the platform cover but
  the live scene and audio start on the very next frame;
* every cover is still fingerprint-unique across every Watch Block Ville ledger.

Run modes
---------
``--dry-run``     render, cover, bake and verify only (no network writes)
``--publish-now`` render and publish immediately through Buffer
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import tempfile
from pathlib import Path

from PIL import Image

from audio_engine_v1 import build_episode_audio
from blockville_cover_clean import clean_cover_direction, render_clean_cover
from blockville_frame_zero import (
    SINGLE_FRAME_FPS,
    THUMBNAIL_OFFSET_MS,
    bake_single_frame_cover,
    verify_single_frame_cover,
)
from blockville_cadence import (
    DEFAULT_MAX_HOURS,
    DEFAULT_MIN_HOURS,
    last_publish_time,
    plan_next_run,
)
from blockville_platform_specs import (
    SHARED_MAX_SECONDS, SHARED_MIN_SECONDS, assert_platform_media,
)
from blockville_miniature_uniqueness import (
    build_visual_fingerprint,
    sha256_file,
    visual_similarity,
)
from blockville_social_policy import assert_unique_miniature
from blockville_tiktok_episode import (
    build_caption,
    find_blockville_tiktok_channel,
    media_qa,
    publish_now,
    wait_sent,
)
from renderer_v1 import capture_clean_vertical_shot, render_episode
from run_daily_blockville import _build_next_episode_teaser, send_telegram
from blockville_social_policy import assert_episode_not_published
from blockville_variety import assign as assign_variety
from seasons_engine_v1 import advance_season_progress, get_next_season_episode
from story_director_v1 import generate_season_short

UTC = dt.timezone.utc
STREAM_APPROVAL = "OWNER-APPROVED-BLOCKVILLE-TIKTOK-4H-STREAM-2026-12-01"
STREAM_CONFIRM = "PUBLISH_BLOCKVILLE_TIKTOK_4H_STREAM"
CADENCE_HOURS = 4
CADENCE_WINDOW = "three daily US-Eastern slots (08:00 · 12:30 · 19:00 ET)"
FPS = 30
import time as _time


def load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def initial_history() -> dict:
    return {
        "policy": {
            "platform": "tiktok",
            "channel": "Watch Block Ville",
            "series": "tiktok_4h_stream",
            "start": "Season 1 Episode 01",
            "cadence": "three videos a day at 08:00, 12:30 and 19:00 US Eastern time",
            "cadence_mode": "us_daily_slots",
            "fps": FPS,
            "cover_style": "clean-poster-v1",
            "frame_zero": "single frame @ 0.000s (1/30s)",
            "thumbnail_offset_ms": THUMBNAIL_OFFSET_MS,
            "independent_from_youtube_and_facebook": True,
        },
        "season_progress": {
            "short_season": 1,
            "short_ep_index": 1,
            "movie_season": 1,
            "movie_ep_index": 1,
        },
        "used_ids": [],
        "episodes": [],
        "custom_seasons": {},
        "lineage": {
            "previous_ledger": "state/blockville_tiktok_history.json",
            "note": (
                "The 2026-11-30 TikTok EP01 post used the old full poster. This stream "
                "restarts from S1 EP01 with the single-frame clean cover and its own ledger."
            ),
        },
    }


def uniqueness_history(own: dict) -> dict:
    """Merge every Watch Block Ville ledger that carries auditable cover fingerprints."""
    rows: list[dict] = []
    for ledger in (
        Path("state/blockville_social_history.json"),
        Path("state/blockville_tiktok_history.json"),
        Path("published_history.json"),
        Path("state/facebook_reels_history.json"),
    ):
        if not ledger.exists():
            continue
        data = load_json(ledger, {})
        for row in data.get("episodes") or data.get("posts") or []:
            if row.get("miniature_fingerprint"):
                rows.append(row)
    for row in own.get("episodes") or []:
        if row.get("miniature_fingerprint"):
            rows.append(row)
    return {"episodes": rows, "pre_unified_miniatures": list(own.get("pre_unified_miniatures") or [])}


# House margin: a new cover must stay below this similarity to EVERY published
# cover, not merely below the platform-abuse threshold.
HOUSE_SIMILARITY_MARGIN = 0.88
MAX_COVER_ATTEMPTS = 16
COVER_PREVIEW_DIR = Path("state/tiktok_covers")
COVER_PREVIEW_KEEP = 40


def save_cover_preview(cover_path: Path, season_num: int, ep_num: int, episode_id: str) -> Path:
    """Publish a small, reviewable copy of the new miniature and prune old ones.

    Every new video keeps its own miniature on disk, so the owner can audit the
    cover gallery in ``state/tiktok_covers`` without shipping full-size assets.
    """
    COVER_PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    out = COVER_PREVIEW_DIR / f"s{season_num:02d}e{ep_num:02d}_{episode_id}.jpg"
    with Image.open(cover_path) as image:
        image.convert("RGB").resize((540, 960), Image.LANCZOS).save(
            out, quality=82, optimize=True
        )
    previews = sorted(COVER_PREVIEW_DIR.glob("*.jpg"), key=lambda path: path.stat().st_mtime)
    for stale in previews[:-COVER_PREVIEW_KEEP]:
        stale.unlink(missing_ok=True)
    print(f"[COVER GALLERY] {out} ({out.stat().st_size / 1024:.0f} KB)", flush=True)
    return out


def audit_history(history: dict) -> dict:
    """Prove that every published video owns a brand-new miniature."""
    rows = [row for row in history.get("episodes") or [] if row.get("status") == "sent"]
    digests: dict[str, str] = {}
    recipes: dict[str, str] = {}
    duplicates: list[dict] = []
    for row in rows:
        episode_id = str(row.get("episode_id") or "")
        digest = str(row.get("miniature_sha256") or "")
        recipe = str(row.get("cover_recipe") or "")
        if not digest or not row.get("miniature_fingerprint"):
            raise RuntimeError(f"[COVER AUDIT] {episode_id} has no auditable cover fingerprint")
        if digest in digests and digests[digest] != episode_id:
            duplicates.append({"cover_sha256": digest, "episodes": [digests[digest], episode_id]})
        if recipe and recipe in recipes and recipes[recipe] != episode_id:
            duplicates.append({"cover_recipe": recipe, "episodes": [recipes[recipe], episode_id]})
        digests[digest] = episode_id
        if recipe:
            recipes[recipe] = episode_id
    if duplicates:
        raise RuntimeError(f"[COVER AUDIT] Reused miniature detected: {duplicates}")
    return {
        "episodes": len(rows),
        "unique_covers": len(digests),
        "unique_recipes": len(recipes),
        "duplicates": duplicates,
        "verdict": "every video has its own miniature",
    }


def render_unique_cover(
    shot_path: Path,
    episode: dict,
    out_path: Path,
    history: dict,
    episode_id: str,
    attempts: int = MAX_COVER_ATTEMPTS,
) -> dict:
    """Generate cover genomes until none of them resembles a published sibling.

    There is no template rotation: each genome comes from a continuous parameter
    space keyed by the episode identity plus a nonce, and a poster is only accepted
    when its perceptual fingerprint is clearly unlike every cover already published
    (all Watch Block Ville ledgers) — so the series can run forever without two
    miniatures ever looking alike.
    """
    prior_rows = [
        row for row in history.get("episodes") or [] if row.get("miniature_fingerprint")
    ]
    rejected: list[dict] = []
    for nonce in range(attempts):
        direction = clean_cover_direction(episode, nonce=nonce)
        render_clean_cover(shot_path, episode, out_path, direction=direction)
        fingerprint = build_visual_fingerprint(out_path)
        digest = sha256_file(out_path)

        closest_score = 0.0
        closest_episode = ""
        for row in prior_rows:
            prior = row.get("miniature_fingerprint")
            if not prior or prior.get("normalized") != fingerprint.get("normalized"):
                continue
            metrics = visual_similarity(fingerprint, prior)
            if float(metrics["score"]) > closest_score:
                closest_score = float(metrics["score"])
                closest_episode = str(row.get("episode_id") or "")
        if closest_score >= HOUSE_SIMILARITY_MARGIN:
            rejected.append(
                {"nonce": nonce, "score": round(closest_score, 3), "closest": closest_episode}
            )
            print(
                f"[COVER RETRY] {episode_id} nonce={nonce} too close to "
                f"{closest_episode or 'a published cover'} ({closest_score:.3f} ≥ "
                f"{HOUSE_SIMILARITY_MARGIN}); regenerating",
                flush=True,
            )
            continue

        visual_check = assert_unique_miniature(
            history, episode_id, digest, fingerprint, direction
        )
        print(
            f"[COVER NEW] {episode_id} | {direction['recipe']} | closest prior "
            f"{closest_episode or 'none'} = {closest_score:.3f}",
            flush=True,
        )
        return {
            "direction": direction,
            "digest": digest,
            "fingerprint": fingerprint,
            "visual_check": visual_check,
            "closest_prior_score": round(closest_score, 3),
            "closest_prior_episode": closest_episode,
            "nonce": nonce,
            "rejected": rejected,
        }
    raise RuntimeError(
        f"[COVER UNIQUENESS] {episode_id} could not produce a miniature unlike its "
        f"siblings in {attempts} attempts: {rejected[-4:]}"
    )


def render_episode_bundle(history: dict, work: Path, fps: int = FPS) -> dict:
    season, slot = get_next_season_episode(history, mode="short")
    # Same guard as the YouTube stream: an episode is published once. A queued
    # run that planned the same episode must stop before rendering it.
    assert_episode_not_published(history, season["season_num"], slot["ep_num"])
    episode = generate_season_short(season, slot)
    episode["next_ep_teaser"] = _build_next_episode_teaser(
        history, "short", season["season_num"], slot["ep_num"]
    )
    episode_id = str(slot["ep_slug"])
    stamp = dt.datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    ep_dir = work / f"S{season['season_num']:02d}E{slot['ep_num']:02d}_{episode_id}_{stamp}"
    ep_dir.mkdir(parents=True, exist_ok=True)

    variety = assign_variety(f"S{season['season_num']}EP{slot['ep_num']:02d}")
    print(f"[VARIETY] {episode_id}: {variety['voice_name']} + {variety['template_name']}", flush=True)
    timeline_path, audio_path, timeline = build_episode_audio(
        episode, str(ep_dir), fps=fps, aspect="9:16",
        min_dur=SHARED_MIN_SECONDS, max_dur=SHARED_MAX_SECONDS, variety=variety,
    )
    video = ep_dir / f"S{season['season_num']:02d}E{slot['ep_num']:02d}_{episode_id}_tiktok.mp4"
    raw_cover = ep_dir / "raw_cover.jpg"
    landscape_shot = ep_dir / "clean_shot_1280x720.jpg"
    vertical_shot = ep_dir / "clean_shot_540x960.jpg"
    cover_path = ep_dir / f"S{season['season_num']:02d}E{slot['ep_num']:02d}_cover_1080x1920.jpg"

    render_info = render_episode(
        Path(timeline_path), Path(audio_path), video, raw_cover,
        workers=3, chunk_frames=120, clean_shot_out=landscape_shot,
    )
    capture_clean_vertical_shot(Path(timeline_path), vertical_shot)

    cover = render_unique_cover(
        vertical_shot, episode, cover_path, uniqueness_history(history), episode_id
    )
    direction = cover["direction"]
    digest = cover["digest"]
    fingerprint = cover["fingerprint"]
    visual_check = cover["visual_check"]

    bake = bake_single_frame_cover(video, cover_path, fps=fps)
    verify = verify_single_frame_cover(video, cover_path, max_cover_frames=1)
    spec_report = assert_platform_media(
        "tiktok", video, cover_path, caption=build_caption(episode)
    )
    qa = media_qa(video, cover_path)
    qa["platform_specs"] = {"tiktok": spec_report}
    qa["renderer_duration_seconds"] = round(float(render_info["duration"]), 3)
    if int(bake["cover_frames"]) != 1 or int(verify["cover_frames"]) != 1:
        raise RuntimeError("Single-frame cover contract violated")

    return {
        "episode": episode,
        "season_num": int(season["season_num"]),
        "ep_num": int(slot["ep_num"]),
        "episode_id": episode_id,
        "timeline": timeline,
        "video_path": video,
        "cover_path": cover_path,
        "cover_direction": direction,
        "cover_sha256": digest,
        "cover_fingerprint": fingerprint,
        "visual_check": visual_check,
        "cover_uniqueness": {
            "nonce": cover["nonce"],
            "closest_prior_score": cover["closest_prior_score"],
            "closest_prior_episode": cover["closest_prior_episode"],
            "house_margin": HOUSE_SIMILARITY_MARGIN,
            "regenerated": cover["rejected"],
        },
        "bake": bake,
        "verify": verify,
        "qa": qa,
        "work_dir": ep_dir,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", default="state/blockville_tiktok_4h_history.json")
    parser.add_argument("--receipt", default="state/blockville_tiktok_stream_receipt.json")
    parser.add_argument("--work-dir", default="")
    parser.add_argument("--fps", type=int, default=FPS)
    parser.add_argument("--publish-now", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--confirm", default="")
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--plan-json", default="")
    parser.add_argument("--no-wait", action="store_true")
    parser.add_argument("--min-hours", type=float, default=DEFAULT_MIN_HOURS)
    parser.add_argument("--max-hours", type=float, default=DEFAULT_MAX_HOURS)
    args = parser.parse_args()

    history_path = Path(args.history)
    history = load_json(history_path, initial_history())
    history.setdefault("policy", initial_history()["policy"])
    history["policy"]["cadence"] = initial_history()["policy"]["cadence"]
    history["policy"]["cadence_mode"] = initial_history()["policy"]["cadence_mode"]
    history.setdefault("season_progress", initial_history()["season_progress"])
    history.setdefault("episodes", [])
    history.setdefault("used_ids", [])

    if args.audit:
        print(json.dumps(audit_history(history), ensure_ascii=False, sort_keys=True), flush=True)
        return 0

    live = args.publish_now and not args.dry_run

    # Three daily US-Eastern slots (08:00 · 12:30 · 19:00 ET). A missed slot is
    # caught up once; the planner enforces the minimum gap between two posts.
    plan = load_json(Path(args.plan_json), None) if args.plan_json else None
    decided_by_caller = plan is not None
    if not plan:
        plan = plan_next_run(
            history, min_hours=args.min_hours, max_hours=args.max_hours
        )
    if not decided_by_caller and not plan.get("due") and not args.force:
        print(f"[TIKTOK 4H] Not due yet — {plan.get('reason')}", flush=True)
        return 0
    if decided_by_caller:
        print(
            f"[TIKTOK 4H] Cadence decided by the workflow "
            f"(target {plan.get('target_utc')}, planned gap {plan.get('planned_gap_hours')}h)",
            flush=True,
        )

    # Hard safety net for real publications, whatever caller triggered the run:
    # never two TikTok posts inside the 4h floor (protects against duplicated
    # schedules, manual retries and resumed runs).
    if live and not args.force:
        last = last_publish_time(history)
        if last is not None:
            gap = (dt.datetime.now(UTC) - last).total_seconds() / 3600.0
            if gap < args.min_hours - 0.02:
                print(
                    f"[TIKTOK 4H] Floor guard: last episode was {gap:.2f}h ago "
                    f"(minimum {args.min_hours}h). Nothing published.",
                    flush=True,
                )
                return 0
    if live and not args.no_wait and not args.force:
        wait = float(plan.get("sleep_seconds") or 0.0)
        if wait > 0:
            print(
                f"[TIKTOK 4H] Randomized slot: sleeping {wait / 60:.1f} min "
                f"→ target {plan.get('target_utc')} "
                f"(planned gap {plan.get('planned_gap_hours')}h)",
                flush=True,
            )
            deadline = _time.time() + wait
            while _time.time() < deadline:
                _time.sleep(min(30.0, max(0.0, deadline - _time.time())))
    print(f"[TIKTOK 4H] Cadence: {plan.get('reason')} | planned gap "
          f"{plan.get('planned_gap_hours')}h | target {plan.get('target_utc')}", flush=True)
    if live:
        if os.environ.get("BLOCKVILLE_TIKTOK_PUBLISH_ENABLED", "") != "1":
            raise RuntimeError("Watch Block Ville TikTok publishing is not enabled")
        if os.environ.get("BLOCKVILLE_TIKTOK_STREAM_APPROVAL_TOKEN", "") != STREAM_APPROVAL:
            raise RuntimeError("Watch Block Ville TikTok 4h stream approval token is invalid")
        if args.confirm != STREAM_CONFIRM:
            raise RuntimeError(f"Live TikTok publication requires confirmation {STREAM_CONFIRM}")
        org_id, channel_id, channel_name = find_blockville_tiktok_channel()
    else:
        org_id = channel_id = ""
        channel_name = os.environ.get("TIKTOK_USERNAME", "watch.block.ville")

    # A dry run must never overwrite the receipt of the last real publication.
    receipt_path = Path(args.receipt)
    if not live:
        receipt_path = receipt_path.with_name(f"{receipt_path.stem}_dryrun{receipt_path.suffix}")

    work = Path(args.work_dir) if args.work_dir else Path(tempfile.mkdtemp(prefix="blockville_tiktok_4h_"))
    work.mkdir(parents=True, exist_ok=True)

    bundle = render_episode_bundle(history, work, fps=args.fps)
    episode = bundle["episode"]
    row = {
        "platform": "tiktok",
        "series": "tiktok_4h_stream",
        "season_num": bundle["season_num"],
        "ep_num": bundle["ep_num"],
        "episode_id": bundle["episode_id"],
        "title": episode.get("title", ""),
        "season_episode_label": bundle["cover_direction"]["label"],
        "fps": args.fps,
        "cover_style": bundle["cover_direction"]["version"],
        "cover_recipe": bundle["cover_direction"]["recipe"],
        "miniature_sha256": bundle["cover_sha256"],
        "miniature_fingerprint": bundle["cover_fingerprint"],
        "miniature_art_direction": bundle["cover_direction"],
        "miniature_visual_check": bundle["visual_check"],
        "cover_uniqueness": bundle["cover_uniqueness"],
        "miniature_visual_unique": True,
        "single_frame_cover": True,
        "cover_frames": int(bundle["verify"]["cover_frames"]),
        "cover_frame_seconds": bundle["verify"]["cover_frame_seconds"],
        "thumbnail_offset_ms": THUMBNAIL_OFFSET_MS,
        "duration_seconds": bundle["qa"]["duration_seconds"],
        "video_path": str(bundle["video_path"]),
        "cover_path": str(bundle["cover_path"]),
    }

    if live:
        preview = save_cover_preview(
            bundle["cover_path"], bundle["season_num"], bundle["ep_num"], bundle["episode_id"]
        )
        row["cover_preview_path"] = str(preview)

    if not live:
        row["status"] = "dry_run"
        receipt = {
            "mode": "dry_run",
            "cadence_plan": plan,
            "channel": channel_name,
            **row,
            "bake": bundle["bake"],
            "verify": bundle["verify"],
            **bundle["qa"],
            "created_at_utc": dt.datetime.now(UTC).isoformat(),
        }
        save_json(receipt_path, receipt)
        print(f"[TIKTOK 4H DRY-RUN] {json.dumps(receipt, ensure_ascii=False, sort_keys=True)}", flush=True)
        return 0

    # Hard contract: a new video always ships a new miniature.
    prior_digests = {
        str(row.get("miniature_sha256"))
        for row in uniqueness_history(history).get("episodes") or []
        if str(row.get("miniature_sha256"))
    }
    if bundle["cover_sha256"] in prior_digests:
        raise RuntimeError(
            f"[TIKTOK 4H] {bundle['episode_id']} would reuse an existing miniature "
            f"({bundle['cover_sha256'][:12]}…); refusing to publish"
        )
    cover_audit = audit_history(history)

    accepted = publish_now(channel_id, bundle["video_path"], build_caption(episode))
    verified = wait_sent(org_id, channel_id, str(accepted["id"]))
    if str(verified.get("status") or "").lower() != "sent":
        raise RuntimeError(f"TikTok publication did not reach sent state: {verified}")

    row.update(
        {
            "status": "sent",
            "buffer_post_id": str(accepted["id"]),
            "external_link": verified.get("externalLink"),
            "published_at_utc": dt.datetime.now(UTC).isoformat(),
            "planned_gap_hours": plan.get("planned_gap_hours"),
        }
    )
    history.setdefault("episodes", []).append(row)
    if bundle["episode_id"] not in history.setdefault("used_ids", []):
        history["used_ids"].append(bundle["episode_id"])
    advance_season_progress(
        history, mode="short", season_num=bundle["season_num"], ep_num=bundle["ep_num"]
    )
    save_json(history_path, history)

    receipt = {
        "mode": "live",
        "cadence_plan": plan,
        "channel": channel_name,
        **row,
        # The public URL is what the owner actually looks for; keep it first-class.
        "video_url": row.get("external_link"),
        "bake": bundle["bake"],
        "verify": bundle["verify"],
        "cover_audit": cover_audit,
        **bundle["qa"],
        "next_episode": (
            f"S{history['season_progress']['short_season']} "
            f"EP{history['season_progress']['short_ep_index']:02d}"
        ),
        "completed_at_utc": dt.datetime.now(UTC).isoformat(),
    }
    save_json(receipt_path, receipt)
    print(f"[BLOCKVILLE TIKTOK 4H SENT] {json.dumps(receipt, ensure_ascii=False, sort_keys=True)}", flush=True)
    send_telegram(
        f"🎬 <b>TikTok 4h stream</b> — S{row['season_num']} EP{row['ep_num']:02d}\n"
        f"{row['title']}\n🔗 {row.get('external_link')}\n"
        f"🖼️ Clean cover • 1 frame @ 0.000s • offset 0 ms"
    )
    return 0


ERROR_RECEIPT = Path("state/blockville_tiktok_stream_error.json")


def _record_failure() -> None:
    """Persist the traceback so a failed CI run is readable from the repository."""
    import traceback

    ERROR_RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    ERROR_RECEIPT.write_text(
        json.dumps(
            {
                "when_utc": dt.datetime.now(UTC).isoformat(),
                "error": traceback.format_exc()[-6000:],
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    try:
        code = main()
    except SystemExit:
        raise
    except BaseException:
        _record_failure()
        raise
    else:
        ERROR_RECEIPT.unlink(missing_ok=True)
    raise SystemExit(code)
