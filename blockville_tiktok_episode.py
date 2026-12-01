#!/usr/bin/env python3
"""Render and publish the independent Watch Block Ville TikTok episode stream.

The TikTok ledger starts at Season 1 Episode 01 regardless of YouTube/Facebook
progress. Every video is 9:16, longer than 60 seconds, and begins with its
professional 1080x1920 miniature baked into frame zero.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

import requests
from PIL import Image

from audio_engine_v1 import build_episode_audio
from blockville_frame_zero import bake_single_frame_cover, verify_single_frame_cover
from blockville_miniature_uniqueness import build_visual_fingerprint, sha256_file
from blockville_social_policy import assert_unique_miniature
from renderer_v1 import render_episode
from run_daily_blockville import _build_next_episode_teaser, _prepend_frame0_miniature
from seasons_engine_v1 import advance_season_progress, get_next_season_episode
from story_director_v1 import generate_season_short
from thumbnail_engine_v1 import (
    extract_vertical_reel_cover_9x16,
    generate_blockville_miniature,
    miniature_art_direction,
)

BUFFER_GRAPHQL_URL = "https://api.buffer.com/graphql"
RELEASE_TAG = "blockville-tiktok-media"
CONFIRM = "PUBLISH_BLOCKVILLE_TIKTOK_S1_EP01_NOW"
APPROVAL = "OWNER-APPROVED-BLOCKVILLE-TIKTOK-S1-EP01-2026-11-30"
UTC = dt.timezone.utc


def load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _buffer_gql(query: str, variables: dict | None = None) -> dict:
    api_key = os.environ.get("BUFFER_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("BUFFER_API_KEY secret is not configured")
    response = requests.post(
        BUFFER_GRAPHQL_URL,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={"query": query, "variables": variables or {}},
        timeout=60,
    )
    body = response.json() if response.content else {}
    if not response.ok or body.get("errors"):
        raise RuntimeError(f"Buffer GraphQL error ({response.status_code}): {body}")
    return body.get("data") or {}


def _normalized(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value or "").lower())


def find_blockville_tiktok_channel() -> tuple[str, str, str]:
    """Strictly select Watch Block Ville TikTok and reject every other connected channel."""
    override = os.environ.get("BUFFER_BLOCKVILLE_TIKTOK_CHANNEL_ID", "").strip()
    org_data = _buffer_gql("query { account { organizations { id name } } }")
    orgs = ((org_data.get("account") or {}).get("organizations")) or []
    if not orgs:
        raise RuntimeError("No Buffer organizations are available")

    candidates: list[tuple[str, dict]] = []
    for org in orgs:
        channels = _buffer_gql(
            """
            query BlockvilleChannels($orgId: OrganizationId!) {
              channels(input: { organizationId: $orgId }) {
                id name displayName service isDisconnected
              }
            }
            """,
            {"orgId": org["id"]},
        ).get("channels") or []
        for channel in channels:
            if str(channel.get("service") or "").lower() != "tiktok" or channel.get("isDisconnected"):
                continue
            candidates.append((str(org["id"]), channel))

    if override:
        matches = [(org_id, ch) for org_id, ch in candidates if str(ch.get("id")) == override]
    else:
        matches = []
        for org_id, channel in candidates:
            label = f"{channel.get('name', '')} {channel.get('displayName', '')}"
            norm = _normalized(label)
            if "blockville" in norm or "watchblockville" in norm:
                matches.append((org_id, channel))

    if len(matches) != 1:
        safe_labels = [
            {"name": str(ch.get("name") or ch.get("displayName") or ""), "service": "tiktok"}
            for _, ch in candidates
        ]
        raise RuntimeError(
            f"Expected exactly one connected Watch Block Ville TikTok channel; found {len(matches)}. "
            f"Connected TikTok labels={safe_labels}"
        )

    org_id, selected = matches[0]
    label = str(selected.get("name") or selected.get("displayName") or "")
    norm = _normalized(label)
    if "blockville" not in norm:
        raise RuntimeError(f"TikTok channel isolation failed: selected label={label!r}")
    if any(token in norm for token in ("lastmapstanding", "behindthecurtain")):
        raise RuntimeError(f"TikTok channel isolation rejected foreign channel: {label!r}")
    print(f"[BUFFER SAFETY] Verified Watch Block Ville TikTok channel: {label} (id={selected['id']})", flush=True)
    return org_id, str(selected["id"]), label


def query_buffer_post(org_id: str, channel_id: str, post_id: str) -> dict | None:
    data = _buffer_gql(
        """
        query BlockvilleTikTokStatus($orgId: OrganizationId!, $channelIds: [ChannelId!]) {
          posts(first: 25, input: {
            organizationId: $orgId,
            filter: { channelIds: $channelIds, status: [scheduled, sending, sent, error] },
            sort: [{ field: createdAt, direction: desc }]
          }) { edges { node { id status dueAt sentAt externalLink } } }
        }
        """,
        {"orgId": org_id, "channelIds": [channel_id]},
    )
    for edge in ((data.get("posts") or {}).get("edges")) or []:
        node = edge.get("node") or {}
        if str(node.get("id")) == str(post_id):
            return node
    return None


def wait_sent(org_id: str, channel_id: str, post_id: str, timeout_seconds: int = 480) -> dict:
    deadline = time.time() + timeout_seconds
    last = None
    while time.time() < deadline:
        last = query_buffer_post(org_id, channel_id, post_id)
        status = str((last or {}).get("status") or "").lower()
        print(f"[BLOCKVILLE TIKTOK VERIFY] status={status or 'not-found'}", flush=True)
        if status == "sent":
            return last or {}
        if status == "error":
            raise RuntimeError(f"Watch Block Ville TikTok post failed: {last}")
        time.sleep(12)
    raise RuntimeError(f"Timed out waiting for TikTok post {post_id}: {last}")


def upload_release_asset(video_path: Path) -> str:
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not repo or not token:
        raise RuntimeError("GITHUB_REPOSITORY/GITHUB_TOKEN are required for TikTok media staging")
    env = dict(os.environ)
    env["GH_TOKEN"] = token
    exists = subprocess.run(
        ["gh", "release", "view", RELEASE_TAG, "--repo", repo],
        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    if exists.returncode != 0:
        subprocess.run(
            [
                "gh", "release", "create", RELEASE_TAG, "--repo", repo,
                "--title", "Watch Block Ville TikTok Media (Auto-Cleaned)",
                "--notes", "Temporary public MP4 staging for Buffer TikTok publication.",
            ],
            env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

    try:
        raw = subprocess.check_output(
            ["gh", "release", "view", RELEASE_TAG, "--repo", repo, "--json", "assets"],
            env=env, text=True,
        )
        cutoff = dt.datetime.now(UTC) - dt.timedelta(hours=48)
        for asset in (json.loads(raw) or {}).get("assets") or []:
            created = str(asset.get("createdAt") or "")
            if created and dt.datetime.fromisoformat(created.replace("Z", "+00:00")) < cutoff:
                subprocess.run(
                    ["gh", "release", "delete-asset", RELEASE_TAG, asset["name"], "--repo", repo, "--yes"],
                    env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
    except Exception as exc:
        print(f"[TIKTOK STAGING CLEANUP] non-fatal: {exc}", flush=True)

    subprocess.run(
        ["gh", "release", "upload", RELEASE_TAG, str(video_path), "--repo", repo, "--clobber"],
        env=env, check=True,
    )
    public_url = f"https://github.com/{repo}/releases/download/{RELEASE_TAG}/{video_path.name}"
    for attempt in range(1, 5):
        try:
            response = requests.head(public_url, allow_redirects=True, timeout=30)
            if response.status_code == 200:
                print(f"[TIKTOK STAGING] Public MP4 verified: {public_url}", flush=True)
                return public_url
        except Exception:
            pass
        time.sleep(2 * attempt)
    raise RuntimeError("TikTok staging MP4 did not become publicly reachable")


def publish_now(channel_id: str, video_path: Path, caption: str) -> dict:
    public_url = upload_release_asset(video_path)
    post_input = {
        "text": caption[:2200],
        "channelId": channel_id,
        "schedulingType": "automatic",
        "mode": "shareNow",
        "assets": [
            {
                "video": {
                    "url": public_url,
                    "metadata": {"thumbnailOffset": 0},
                }
            }
        ],
    }
    mutation = """
    mutation CreateBlockvilleTikTokPost($input: CreatePostInput!) {
      createPost(input: $input) {
        ... on PostActionSuccess { post { id status dueAt sentAt externalLink } }
        ... on MutationError { message }
      }
    }
    """
    result = (_buffer_gql(mutation, {"input": post_input}).get("createPost")) or {}
    if "message" in result and "post" not in result:
        raise RuntimeError(f"Buffer rejected Watch Block Ville TikTok: {result['message']}")
    post = result.get("post") or {}
    if not post.get("id"):
        raise RuntimeError(f"Buffer returned no TikTok post id: {result}")
    return {**post, "public_asset_url": public_url}


def media_qa(video_path: Path, miniature_path: Path) -> dict:
    image = Image.open(miniature_path)
    if image.size != (1080, 1920):
        raise RuntimeError(f"TikTok miniature must be 1080x1920, found {image.size}")
    probe = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height,avg_frame_rate,nb_frames:format=duration",
            "-of", "json", str(video_path),
        ],
        text=True,
    )
    details = json.loads(probe)
    stream = (details.get("streams") or [{}])[0]
    width = int(stream.get("width") or 0)
    height = int(stream.get("height") or 0)
    duration = float((details.get("format") or {}).get("duration") or 0)
    rate = str(stream.get("avg_frame_rate") or "0/1")
    numerator, denominator = (rate.split("/", 1) + ["1"])[:2]
    fps = float(numerator) / max(1.0, float(denominator))
    frames = int(stream.get("nb_frames") or round(duration * fps))
    with tempfile.NamedTemporaryFile(suffix=".jpg") as first_frame:
        subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(video_path), "-frames:v", "1", first_frame.name],
            check=True,
        )
        if Path(first_frame.name).stat().st_size < 1000:
            raise RuntimeError("Could not decode TikTok frame zero")
    if width != 1080 or height != 1920 or duration <= 60.0:
        raise RuntimeError(f"TikTok media QA failed: {width}x{height}, {duration:.3f}s")
    return {
        "width": width,
        "height": height,
        "fps": round(fps, 3),
        "frames": frames,
        "duration_seconds": round(duration, 3),
        "miniature_dimensions": "1080x1920",
        "frame_zero_miniature": True,
        "thumbnail_offset_ms": 0,
    }


def initial_history() -> dict:
    return {
        "policy": {
            "platform": "tiktok",
            "channel": "Watch Block Ville",
            "start": "Season 1 Episode 01",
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
    }


def build_caption(episode: dict) -> str:
    return (
        f"🎬 S{int(episode['season_num'])} EP{int(episode['ep_num']):02d} — {episode.get('title', '')}\n\n"
        f"{episode.get('hook', '')}\n\n"
        f"{episode.get('debate_question', 'What would you do? Comment below!')}\n\n"
        "#WatchBlockVille #Blockville #3DAnimation #TikTokSeries #FYP"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-channel", action="store_true")
    parser.add_argument("--publish-now", action="store_true")
    parser.add_argument("--confirm", default="")
    parser.add_argument("--history", default="state/blockville_tiktok_history.json")
    parser.add_argument("--receipt", default="state/blockville_tiktok_receipt.json")
    parser.add_argument("--out-dir", default="")
    args = parser.parse_args()

    org_id, channel_id, channel_name = find_blockville_tiktok_channel()
    if args.verify_channel:
        print(json.dumps({"verified": True, "channel": channel_name, "service": "tiktok"}, ensure_ascii=False))
        return 0

    if os.environ.get("BLOCKVILLE_TIKTOK_PUBLISH_ENABLED", "") != "1":
        raise RuntimeError("Watch Block Ville TikTok publishing is not enabled")
    if os.environ.get("BLOCKVILLE_TIKTOK_APPROVAL_TOKEN", "") != APPROVAL:
        raise RuntimeError("Watch Block Ville TikTok approval token is invalid")
    if not args.publish_now or args.confirm != CONFIRM:
        raise RuntimeError(f"Immediate TikTok publication requires confirmation {CONFIRM}")

    history_path = Path(args.history)
    history = load_json(history_path, initial_history())
    if history.get("episodes"):
        raise RuntimeError("First-episode workflow is single-use; TikTok history already contains an episode")
    season, slot = get_next_season_episode(history, mode="short")
    if int(season["season_num"]) != 1 or int(slot["ep_num"]) != 1 or slot["ep_slug"] != "ep01_credit_score":
        raise RuntimeError(f"TikTok must begin at S1 EP01, received S{season['season_num']} EP{slot['ep_num']}")

    episode = generate_season_short(season, slot)
    episode["next_ep_teaser"] = _build_next_episode_teaser(history, "short", 1, 1)
    now = dt.datetime.now(UTC)
    out_dir = Path(args.out_dir) if args.out_dir else Path(tempfile.mkdtemp(prefix="blockville_tiktok_"))
    out_dir.mkdir(parents=True, exist_ok=True)
    ep_dir = out_dir / f"tiktok_s1e01_{now:%Y%m%d_%H%M%S}"
    ep_dir.mkdir(parents=True, exist_ok=True)

    timeline_path, audio_path, timeline = build_episode_audio(
        episode, str(ep_dir), fps=24, aspect="9:16",
        min_dur=62.5, max_dur=88.0
    )
    video_path = ep_dir / f"S01E01_{slot['ep_slug']}_tiktok.mp4"
    raw_cover = ep_dir / "raw_cover.jpg"
    clean_shot = ep_dir / "clean_shot.jpg"
    miniature_safe = ep_dir / "S01E01_miniature_9x16safe.jpg"
    render_info = render_episode(
        Path(timeline_path), Path(audio_path), video_path, raw_cover,
        workers=3, chunk_frames=120, clean_shot_out=clean_shot,
    )
    generate_blockville_miniature(clean_shot, episode, miniature_safe, aspect="9:16")
    miniature_1080 = ep_dir / "S01E01_miniature_1080x1920.jpg"
    extract_vertical_reel_cover_9x16(miniature_safe, miniature_1080)
    miniature_sha256 = sha256_file(miniature_1080)
    miniature_fingerprint = build_visual_fingerprint(miniature_1080)
    miniature_art = miniature_art_direction(episode)
    miniature_visual_check = assert_unique_miniature(
        history, slot["ep_slug"], miniature_sha256, miniature_fingerprint, miniature_art
    )
    bake_single_frame_cover(video_path, miniature_1080, fps=24)
    single_frame = verify_single_frame_cover(video_path, miniature_1080)
    qa = media_qa(video_path, miniature_1080)
    qa["cover_frames"] = single_frame["cover_frames"]
    qa["renderer_duration_seconds"] = round(float(render_info["duration"]), 3)

    accepted = publish_now(channel_id, video_path, build_caption(episode))
    verified = wait_sent(org_id, channel_id, str(accepted["id"]))
    if str(verified.get("status") or "").lower() != "sent":
        raise RuntimeError(f"TikTok publication did not reach sent state: {verified}")

    advance_season_progress(history, mode="short", season_num=1, ep_num=1)
    history.setdefault("used_ids", []).append(slot["ep_slug"])
    history.setdefault("episodes", []).append({
        "platform": "tiktok",
        "season_num": 1,
        "ep_num": 1,
        "episode_id": slot["ep_slug"],
        "title": episode.get("title", ""),
        "buffer_post_id": str(accepted["id"]),
        "status": "sent",
        "external_link": verified.get("externalLink"),
        "duration_seconds": qa["duration_seconds"],
        "miniature_sha256": miniature_sha256,
        "miniature_fingerprint": miniature_fingerprint,
        "miniature_art_direction": miniature_art,
        "miniature_visual_check": miniature_visual_check,
        "miniature_visual_unique": True,
        "frame_zero_miniature": True,
        "created_utc": dt.datetime.now(UTC).isoformat(),
    })
    save_json(history_path, history)

    receipt = {
        "platform": "tiktok",
        "channel": channel_name,
        "season": 1,
        "episode": 1,
        "episode_id": slot["ep_slug"],
        "title": episode.get("title", ""),
        "status": "sent",
        "buffer_post_id": str(accepted["id"]),
        "external_link": verified.get("externalLink"),
        "miniature_sha256": miniature_sha256,
        "miniature_fingerprint": miniature_fingerprint,
        "miniature_art_direction": miniature_art,
        "miniature_visual_check": miniature_visual_check,
        "miniature_visual_unique": True,
        "published_at_utc": dt.datetime.now(UTC).isoformat(),
        **qa,
    }
    save_json(Path(args.receipt), receipt)
    print(f"[BLOCKVILLE TIKTOK SENT] {json.dumps(receipt, ensure_ascii=False, sort_keys=True)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
