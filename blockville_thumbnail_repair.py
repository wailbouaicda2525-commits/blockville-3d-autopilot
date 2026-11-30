#!/usr/bin/env python3
"""One-time, owner-approved repair of the four public Watch Block Ville covers."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from blockville_miniature_uniqueness import build_visual_fingerprint, sha256_file
from publisher_youtube_v1 import set_youtube_video_thumbnail

BASE_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = BASE_DIR / "state" / "thumbnail_repair" / "manifest.json"
SOCIAL_HISTORY_PATH = BASE_DIR / "state" / "blockville_social_history.json"
APPROVAL = "OWNER-APPROVED-REPLACE-FOUR-PUBLIC-MINIATURES-2026-11-24"
ALLOWED_VIDEOS = {
    "ep01_credit_score": "JtxFrZSDv3o",
    "ep02_gravity_tax": "_T7aAYaeYSg",
    "ep03_mandatory_tip": "AO9cu6pWQGw",
    "ep04_sleep_tax": "7MeeNP85RoQ",
}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _save(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _validate_row(row: dict) -> Path:
    episode_id = str(row.get("episode_id") or "")
    video_id = str(row.get("video_id") or "")
    if ALLOWED_VIDEOS.get(episode_id) != video_id:
        raise RuntimeError(f"Thumbnail repair target is not owner-approved: {episode_id}/{video_id}")
    thumbnail = (BASE_DIR / str(row.get("thumbnail_path") or "")).resolve()
    repair_dir = (BASE_DIR / "state" / "thumbnail_repair").resolve()
    if repair_dir not in thumbnail.parents or not thumbnail.exists():
        raise RuntimeError(f"Missing or unsafe repair thumbnail: {thumbnail}")
    if sha256_file(thumbnail) != str(row.get("miniature_sha256") or ""):
        raise RuntimeError(f"Repair thumbnail SHA-256 mismatch for {episode_id}")
    if build_visual_fingerprint(thumbnail) != row.get("miniature_fingerprint"):
        raise RuntimeError(f"Repair visual fingerprint mismatch for {episode_id}")
    return thumbnail


def _persist_new_baselines(manifest: dict) -> None:
    history = _load(SOCIAL_HISTORY_PATH)
    baselines = history.setdefault("pre_unified_miniatures", [])
    by_episode = {str(row.get("episode_id") or ""): row for row in baselines}
    for repaired in manifest["videos"]:
        if repaired.get("status") != "sent":
            raise RuntimeError(f"Cannot persist incomplete repair: {repaired.get('episode_id')}")
        episode_id = str(repaired["episode_id"])
        row = by_episode.get(episode_id) or {"episode_id": episode_id}
        row.update({
            "miniature_sha256": repaired["miniature_sha256"],
            "miniature_fingerprint": repaired["miniature_fingerprint"],
            "miniature_art_direction": repaired["miniature_art_direction"],
            "fingerprint_status": "captured",
            "fingerprint_source": f"owner-repair:{repaired['thumbnail_path']}",
            "youtube_video_id": repaired["video_id"],
            "repaired_at_utc": repaired["completed_at_utc"],
        })
        if episode_id not in by_episode:
            baselines.append(row)
            by_episode[episode_id] = row
    history.setdefault("season_progress", {})["short_season"] = 1
    history["season_progress"]["short_ep_index"] = 5
    history["used_ids"] = list(ALLOWED_VIDEOS)
    _save(SOCIAL_HISTORY_PATH, history)


def run_pending_thumbnail_repair() -> bool:
    """Execute the pending repair and return True only when this run handled it."""
    if not MANIFEST_PATH.exists():
        return False
    manifest = _load(MANIFEST_PATH)
    if manifest.get("status") == "sent":
        return False
    if manifest.get("approval") != APPROVAL:
        raise RuntimeError("Invalid owner approval for Watch Block Ville thumbnail repair")
    rows = manifest.get("videos") or []
    if len(rows) != 4 or {str(row.get("episode_id")) for row in rows} != set(ALLOWED_VIDEOS):
        raise RuntimeError("Thumbnail repair must target exactly the four confirmed public Shorts")

    manifest["status"] = "running"
    manifest["started_at_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
    _save(MANIFEST_PATH, manifest)
    for row in rows:
        thumbnail = _validate_row(row)
        if row.get("status") == "sent":
            continue
        print(
            f"[BLOCKVILLE THUMBNAIL REPAIR] Setting {row['episode_id']} / {row['video_id']} "
            f"from {thumbnail.name}",
            flush=True,
        )
        if not set_youtube_video_thumbnail(row["video_id"], thumbnail, is_short=True):
            raise RuntimeError(f"YouTube rejected repaired miniature for {row['episode_id']}")
        row["status"] = "sent"
        row["completed_at_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
        _save(MANIFEST_PATH, manifest)

    _persist_new_baselines(manifest)
    manifest["status"] = "sent"
    manifest["completed_at_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
    manifest["next_publication"] = "S01 EP05 with its own visually unique miniature"
    _save(MANIFEST_PATH, manifest)
    print("[BLOCKVILLE THUMBNAIL REPAIR SENT] Four public covers replaced; next episode is EP05.", flush=True)
    return True


if __name__ == "__main__":
    raise SystemExit(0 if run_pending_thumbnail_repair() else 2)
