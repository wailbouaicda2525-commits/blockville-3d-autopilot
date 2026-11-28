#!/usr/bin/env python3
"""
BLOCKVILLE 3D AUTOPILOT — run_daily_blockville.py
Master end-to-end YouTube Shorts daily orchestrator via Buffer Free (Zero Google OAuth!):
  1) Picks/generates N brand-new original 62–72s BLOCKVILLE 3D episodes (zero repeats via published_history.json)
  2) Synthesizes 8-character neural voice acting + procedural SFX + BGM + lip-sync envelope
  3) Renders 1080x1920 3D animated MP4 + 9:16 cover JPG via headless Chromium Three.js
  4) Uploads MP4 to GitHub Releases CDN & publishes PUBLIC YouTube Short to Watch block ville via Buffer Free
  5) Sends Telegram status report
"""
import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

from audio_engine_v1 import build_episode_audio
from publisher_buffer_v1 import (
    DEFAULT_BLOCKVILLE_YT_CHANNEL_ID,
    generate_human_random_us_slots,
    schedule_youtube_short_via_buffer,
    send_telegram_report,
    upload_to_github_release_cdn,
)
from renderer_v1 import render_episode
from story_director_v1 import build_tiktok_caption, generate_next_episode

BASE_DIR = Path(__file__).resolve().parent
HISTORY_PATH = BASE_DIR / "published_history.json"
BUILD_DIR = BASE_DIR / "build"


def load_history() -> dict:
    if HISTORY_PATH.exists():
        try:
            data = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("used_ids", [])
                data.setdefault("used_premises", [])
                data.setdefault("episodes", [])
                return data
        except Exception:
            pass
    return {"used_ids": [], "used_premises": [], "episodes": []}


def save_history(hist: dict) -> None:
    HISTORY_PATH.write_text(json.dumps(hist, indent=2, ensure_ascii=False), encoding="utf-8")


def build_youtube_short_description(ep: dict) -> str:
    hook = str(ep.get("hook") or ep.get("title") or "").strip()
    q = str(ep.get("debate_question") or "What would YOU do in Blockville? Comment below!").strip()
    raw_tags = ep.get("hashtags") or ["#blockville", "#3danimation", "#shorts", "#storytime"]
    tags = []
    for t in ["#Shorts", "#Blockville", "#3DAnimation", "#MoneyRules", "#AnimatedStory"] + list(raw_tags):
        if t.lower() not in {x.lower() for x in tags}:
            tags.append(t)
    return (
        f"{hook}\n\n"
        f"{q}\n\n"
        f"Subscribe to BLOCKVILLE for daily 3D animated stories about money, society, and weird rules!\n\n"
        f"{' '.join(tags[:8])}"
    )


def main():
    ap = argparse.ArgumentParser(description="BLOCKVILLE 3D YouTube Shorts Autopilot (via Buffer Free)")
    ap.add_argument("--count", type=int, default=1, help="Episodes to produce & publish (default: 1)")
    ap.add_argument("--dry-run", action="store_true", help="Render locally without posting to Buffer")
    ap.add_argument("--share-now", action="store_true", help="Publish Episode #1 LIVE immediately on YouTube")
    ap.add_argument("--workers", type=int, default=2, help="Parallel headless Chromium workers")
    ap.add_argument("--fps", type=int, default=24, help="Target FPS (24 = crisp cartoon + 25%% faster)")
    ap.add_argument("--episode-id", type=str, default="", help="Override specific vault episode ID")
    ap.add_argument("--force-vault", action="store_true", help="Force selection from handcrafted master vault")
    args = ap.parse_args()

    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    history = load_history()
    if not HISTORY_PATH.exists():
        save_history(history)

    buffer_key = os.environ.get("BUFFER_API_KEY", "").strip()
    channel_id = (
        os.environ.get("BUFFER_BLOCKVILLE_YT_CHANNEL_ID", "").strip()
        or os.environ.get("BUFFER_BLOCKVILLE_CHANNEL_ID", "").strip()
        or DEFAULT_BLOCKVILLE_YT_CHANNEL_ID
    )

    if not args.dry_run and not buffer_key:
        print("[ERROR] Missing BUFFER_API_KEY (use --dry-run to test locally)")
        sys.exit(1)

    slots = generate_human_random_us_slots(args.count)
    summary_lines = [f"<b>🎬 BLOCKVILLE 3D YOUTUBE SHORTS — {args.count} Episode(s)</b>"]

    for i in range(args.count):
        print(f"\n{'='*64}\n[RUN] EPISODE {i+1}/{args.count}\n{'='*64}", flush=True)
        ep = generate_next_episode(
            str(HISTORY_PATH),
            episode_id_override=args.episode_id if i == 0 else "",
            force_vault=args.force_vault,
        )
        ep_id = ep["episode_id"]
        ep_dir = BUILD_DIR / ep_id
        ep_dir.mkdir(parents=True, exist_ok=True)
        (ep_dir / "episode.json").write_text(json.dumps(ep, indent=2, ensure_ascii=False), encoding="utf-8")

        tl_path, m4a_path, _tl = build_episode_audio(ep, str(ep_dir), fps=args.fps)

        mp4_path = ep_dir / f"{ep_id}.mp4"
        cover_path = ep_dir / f"{ep_id}_cover.jpg"
        info = render_episode(Path(tl_path), Path(m4a_path), mp4_path, cover_path, workers=args.workers)

        yt_title = str(ep.get("title") or "BLOCKVILLE 3D Story").strip()
        yt_desc = build_youtube_short_description(ep)
        due_at = slots[i]
        is_now = bool(args.share_now and i == 0)

        post_id = "DRY_RUN"
        if not args.dry_run:
            video_url, _cover_url = upload_to_github_release_cdn(mp4_path, cover_path, ep_id)
            res = schedule_youtube_short_via_buffer(
                video_url=video_url,
                title=yt_title,
                description=yt_desc,
                due_at=due_at,
                channel_id=channel_id,
                api_key=buffer_key,
                share_now=is_now,
                thumbnail_offset_ms=1800,
            )
            post_id = res.get("id", "scheduled")
            when_lbl = "LIVE NOW!" if is_now else f"dueAt={due_at.strftime('%Y-%m-%d %H:%M UTC')}"
            print(f"[BUFFER YT] Published/Scheduled YouTube Short -> id={post_id} | {when_lbl}", flush=True)
        else:
            print(f"[DRY-RUN] Skipping Buffer upload. Local MP4 ready: {mp4_path}", flush=True)

        rec = {
            "episode_id": ep_id,
            "title": yt_title,
            "premise_key": ep.get("premise_key", ep_id),
            "duration": info["duration"],
            "size_mb": info["size_mb"],
            "platform": "youtube_shorts_buffer",
            "scheduled_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if is_now else due_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "buffer_post_id": post_id,
            "created_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        if not args.dry_run:
            if ep_id not in history["used_ids"]:
                history["used_ids"].append(ep_id)
            pk = rec["premise_key"]
            if pk and pk not in history["used_premises"]:
                history["used_premises"].append(pk)
            history["episodes"].append(rec)
            save_history(history)

        summary_lines.append(
            f"✅ <b>{yt_title}</b> ({info['duration']:.1f}s)\n"
            f"   📺 Watch block ville | 🆔 <code>{post_id}</code>"
        )

    report = "\n".join(summary_lines)
    print("\n" + report, flush=True)
    if not args.dry_run:
        send_telegram_report(report)


if __name__ == "__main__":
    main()
