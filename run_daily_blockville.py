#!/usr/bin/env python3
"""
BLOCKVILLE 3D AUTOPILOT — run_daily_blockville.py
100% Autonomous Direct YouTube Data API v3 Factory for `Watch block ville`:
  - `--mode short`    : 9:16 3D Shorts (65-85s) + Custom 9:16-Safe Miniature (`x=464..816`)
  - `--mode longform` : 16:9 1920x1080 Full HD 3D Movies (12-15m, 5 Chapters) + Custom 16:9 Pixar Miniature
ZERO Buffer dependency! Frees Buffer Slot #3 completely!
"""
import argparse
import datetime as dt
import json
import os
import urllib.request
from pathlib import Path

from story_director_v1 import generate_next_episode, _load_history


def _save_history(path: str, hist: dict) -> None:
    Path(path).write_text(json.dumps(hist, indent=2), encoding='utf-8')
from longform_director_v1 import generate_longform_movie
from audio_engine_v1 import build_episode_audio
from renderer_v1 import render_episode
from thumbnail_engine_v1 import generate_blockville_miniature
from publisher_youtube_v1 import (
    generate_us_peak_publish_slots,
    upload_video_to_youtube,
)

BASE_DIR = Path(__file__).resolve().parent


def send_telegram(msg: str) -> None:
    tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    cid = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not (tok and cid):
        return
    try:
        body = json.dumps({"chat_id": cid, "text": msg, "parse_mode": "HTML"}).encode("utf-8")
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{tok}/sendMessage",
            data=body,
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req, timeout=15)
    except Exception as e:
        print(f"[TELEGRAM] Skip: {e}", flush=True)


def run_short_batch(args, hist_path: Path, out_dir: Path) -> None:
    slots = generate_us_peak_publish_slots(args.count)
    summary = [f"<b>🎬 BLOCKVILLE 3D SHORTS (YouTube API v3) — {args.count} Episode(s)</b>"]

    for i in range(args.count):
        print(f"\n{'='*64}\n[SHORT {i+1}/{args.count}] GENERATING...\n{'='*64}", flush=True)
        ep = generate_next_episode(
            str(hist_path),
            episode_id_override=(args.episode_id if i == 0 else ""),
            force_vault=args.force_vault,
        )
        ep_id = ep["episode_id"]
        ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
        ep_dir = out_dir / f"short_{ts}_{ep_id}"
        ep_dir.mkdir(parents=True, exist_ok=True)

        tl_path, m4a_path, timeline = build_episode_audio(
            ep, str(ep_dir), fps=args.fps, aspect="9:16", min_dur=62.5
        )
        mp4_path = ep_dir / f"{ep_id}_short_{ts}.mp4"
        cover_path = ep_dir / f"{ep_id}_rawcover.jpg"
        clean_shot = ep_dir / f"{ep_id}_cleanshot.jpg"
        mini_path = ep_dir / f"{ep_id}_miniature_9x16safe.jpg"

        info = render_episode(
            Path(tl_path),
            Path(m4a_path),
            mp4_path,
            cover_path,
            workers=args.workers,
            chunk_frames=args.chunk_frames,
            clean_shot_out=clean_shot,
        )
        generate_blockville_miniature(clean_shot, ep, mini_path, aspect="9:16")

        pub_at = None if (args.share_now or i == 0) else slots[i]
        if args.dry_run:
            print(f"[DRY-RUN SHORT] {mp4_path.name} ({info['duration']:.1f}s) | Mini: {mini_path.name}", flush=True)
            summary.append(f"• [DRY-RUN] {ep['title']} ({info['duration']:.1f}s)")
            continue

        res = upload_video_to_youtube(
            mp4_path=mp4_path,
            thumb_jpg_path=mini_path,
            episode=ep,
            timeline=timeline,
            is_short=True,
            privacy=args.privacy,
            publish_at_utc=pub_at,
        )

        hist = _load_history(str(hist_path))
        hist.setdefault("used_ids", []).append(ep_id)
        if ep.get("premise_key"):
            hist.setdefault("used_premises", []).append(ep["premise_key"])
        hist.setdefault("episodes", []).append({
            "mode": "short",
            "episode_id": ep_id,
            "title": res["title"],
            "video_id": res["video_id"],
            "url": res["url"],
            "thumbnail_set": res["thumbnail_set"],
            "duration": info["duration"],
            "publish_at": res["publish_at"],
            "created_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        })
        _save_history(str(hist_path), hist)
        summary.append(
            f"✅ <b>{res['title']}</b> ({info['duration']:.0f}s)\n"
            f"   🔗 {res['url']} | 🎨 Mini={res['thumbnail_set']} | 🕒 {res['publish_at']}"
        )

    msg = "\n".join(summary)
    print(f"\n{msg}\n", flush=True)
    send_telegram(msg)


def run_longform_movie(args, hist_path: Path, out_dir: Path) -> None:
    print(f"\n{'='*64}\n[LONG-FORM 12-15m MOVIE] GENERATING...\n{'='*64}", flush=True)
    ep = generate_longform_movie(str(hist_path), saga_id_override=args.episode_id)
    ep_id = ep["episode_id"]
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
    ep_dir = out_dir / f"movie_{ts}_{ep_id}"
    ep_dir.mkdir(parents=True, exist_ok=True)

    tl_path, m4a_path, timeline = build_episode_audio(
        ep, str(ep_dir), fps=args.fps, aspect="16:9", min_dur=0.0
    )
    mp4_path = ep_dir / f"{ep_id}_16x9_{ts}.mp4"
    cover_path = ep_dir / f"{ep_id}_rawcover.jpg"
    clean_shot = ep_dir / f"{ep_id}_cleanshot_16x9.jpg"
    mini_path = ep_dir / f"{ep_id}_miniature_16x9.jpg"

    info = render_episode(
        Path(tl_path),
        Path(m4a_path),
        mp4_path,
        cover_path,
        workers=args.workers,
        chunk_frames=args.chunk_frames,
        clean_shot_out=clean_shot,
    )
    generate_blockville_miniature(clean_shot, ep, mini_path, aspect="16:9")

    if args.dry_run:
        print(f"[DRY-RUN MOVIE] {mp4_path.name} ({info['duration']/60:.2f} min) | Mini: {mini_path.name}", flush=True)
        return

    res = upload_video_to_youtube(
        mp4_path=mp4_path,
        thumb_jpg_path=mini_path,
        episode=ep,
        timeline=timeline,
        is_short=False,
        privacy=args.privacy,
        publish_at_utc=None,
    )

    hist = _load_history(str(hist_path))
    hist.setdefault("used_longform", []).append(ep_id)
    hist.setdefault("episodes", []).append({
        "mode": "longform",
        "episode_id": ep_id,
        "title": res["title"],
        "video_id": res["video_id"],
        "url": res["url"],
        "thumbnail_set": res["thumbnail_set"],
        "duration": info["duration"],
        "chapters": len(timeline.get("chapters") or []),
        "created_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    })
    _save_history(str(hist_path), hist)

    msg = (
        f"🎬🔥 <b>BLOCKVILLE 3D FULL MOVIE LIVE!</b>\n"
        f"✅ <b>{res['title']}</b> ({info['duration']/60:.1f} min | 1920x1080 Full HD)\n"
        f"🔗 {res['url']}\n"
        f"🎨 Custom 16:9 Pixar Miniature: {res['thumbnail_set']}"
    )
    print(f"\n{msg}\n", flush=True)
    send_telegram(msg)


def main():
    ap = argparse.ArgumentParser(description="BLOCKVILLE 3D Direct YouTube API v3 Autopilot")
    ap.add_argument("--mode", choices=["short", "longform"], default="short")
    ap.add_argument("--count", type=int, default=1, help="Short episodes per run (default 1)")
    ap.add_argument("--workers", type=int, default=2, help="Parallel WebGL Chromium render workers")
    ap.add_argument("--chunk-frames", type=int, default=120, help="Frames per Chromium worker batch")
    ap.add_argument("--fps", type=int, default=24, help="Target FPS (24 = Pixar cinema standard)")
    ap.add_argument("--privacy", choices=["public", "unlisted", "private"], default="public")
    ap.add_argument("--episode-id", default="", help="Optional specific episode/saga ID")
    ap.add_argument("--force-vault", action="store_true")
    ap.add_argument("--share-now", action="store_true", help="Publish all episodes immediately")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--out-dir", default="/tmp/blockville_out")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    hist_path = BASE_DIR / "published_history.json"

    if args.mode == "longform":
        run_longform_movie(args, hist_path, out_dir)
    else:
        run_short_batch(args, hist_path, out_dir)


if __name__ == "__main__":
    main()
