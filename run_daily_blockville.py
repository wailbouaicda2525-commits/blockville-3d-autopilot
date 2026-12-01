#!/usr/bin/env python3
"""
BLOCKVILLE 3D ANTHOLOGY AUTOPILOT — run_daily_blockville.py
100% Autonomous Multi-Season Direct YouTube Data API v3 Factory for `Watch block ville`:
  - Every Season = 28 Paired Shorts (65-85s summary) + 28 Paired Full Movies (12-15m, 1/day!)
  - Auto-creates & populates Official Season Playlists on YouTube!
  - At EP 28 FINALE -> AUTOMATICALLY evolves to Season N+1 with brand-new story universe,
    brand-new 8 characters, brand-new 3D outfit colors, new sky/world theme & new Playlists!
"""
import argparse
import datetime as dt
import json
import os
import urllib.request
from pathlib import Path

from story_director_v1 import generate_season_short, _load_history
from longform_director_v1 import generate_season_movie
from seasons_engine_v1 import get_next_season_episode, advance_season_progress, get_season_spec
import copy, re as _re


def _build_next_episode_teaser(hist: dict, mode: str, cur_season_num: int, cur_ep_num: int) -> str:
    """Builds a spoiler-free 1-line cliffhanger teaser for the VERY NEXT upcoming episode (YouTube + FB sync!)."""
    try:
        nxt_s = cur_season_num + 1 if cur_ep_num >= 28 else cur_season_num
        nxt_e = 1 if cur_ep_num >= 28 else (cur_ep_num + 1)
        spec = get_season_spec(nxt_s, copy.deepcopy(hist))
        row = spec["episodes"][min(len(spec["episodes"]) - 1, nxt_e - 1)]
        setup = _re.split(r"\s+[—\-]\s+|\s+until\s+", row[1], maxsplit=1, flags=_re.I)[0].strip().rstrip(".")
        kind = "Full 12-15m Movie" if mode == "longform" else "Episode"
        if nxt_e == 1 and nxt_s > cur_season_num:
            return f"BRAND-NEW SEASON {nxt_s} PREMIERE ({spec['title']} — {kind} #01): {setup}... What happens next?!"
        if nxt_e == 28:
            return f"GRAND SEASON {nxt_s} FINALE ({kind} #28): {setup}... Everything is on the line!"
        return f"Season {nxt_s} {kind} #{nxt_e:02d}: {setup}... Wait until you see the twist!"
    except Exception:
        return ""
from audio_engine_v1 import build_episode_audio
from renderer_v1 import render_episode
from blockville_miniature_uniqueness import build_visual_fingerprint, sha256_file
from blockville_social_policy import assert_unique_miniature
from thumbnail_engine_v1 import (
    generate_blockville_miniature,
    extract_vertical_reel_cover_9x16,
    miniature_art_direction,
)
from publisher_youtube_v1 import (
    generate_us_peak_publish_slots,
    set_youtube_video_thumbnail,
    upload_video_to_youtube,
)
from publisher_facebook_v1 import upload_fb_reel

BASE_DIR = Path(__file__).resolve().parent


def _save_history(path: str, hist: dict) -> None:
    Path(path).write_text(json.dumps(hist, indent=2), encoding="utf-8")


def _assert_unique_episode_miniature(
    hist: dict,
    episode_id: str,
    digest: str,
    fingerprint: dict,
    art_direction: dict,
) -> dict:
    """Apply the same visual gate used by the unified three-platform stream."""
    guard_history = {
        "episodes": [
            row for row in (hist.get("episodes") or [])
            if not row.get("youtube_deleted")
        ],
        "pre_unified_miniatures": [],
    }
    social_path = BASE_DIR / "state" / "blockville_social_history.json"
    if social_path.exists():
        try:
            social = json.loads(social_path.read_text(encoding="utf-8"))
            guard_history["episodes"].extend(social.get("episodes") or [])
            guard_history["pre_unified_miniatures"].extend(
                social.get("pre_unified_miniatures") or []
            )
        except Exception as exc:
            raise RuntimeError(f"Cannot read unified miniature visual ledger: {exc}") from exc
    return assert_unique_miniature(
        guard_history, episode_id, digest, fingerprint, art_direction
    )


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




def _prepend_frame0_miniature(mp4_path: Path, cover_9x16_jpg: Path, fps: int = 24, hold_sec: float = 0.35) -> Path:
    """
    Prepends a crisp 0.35s 1080x1920 Frame-0 Miniature Poster onto the Short MP4 so
    YouTube /shorts tab (which ignores thumbnails.set and grabs Frame 0!) AND Facebook
    Reels BOTH automatically show the visually unique V3 miniature.
    """
    import subprocess
    tmp_intro = mp4_path.with_name(mp4_path.stem + "_f0_intro.mp4")
    tmp_out = mp4_path.with_name(mp4_path.stem + "_f0_merged.mp4")
    try:
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error",
            "-loop", "1", "-t", str(hold_sec), "-i", str(cover_9x16_jpg),
            "-f", "lavfi", "-t", str(hold_sec), "-i", "anullsrc=r=44100:cl=stereo",
            "-vf", f"scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,fps={fps},format=yuv420p,setsar=1",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "128k",
            "-shortest", str(tmp_intro),
        ], check=True)
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(tmp_intro), "-i", str(mp4_path),
            "-filter_complex",
            "[0:v]setsar=1[v0];[1:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1[v1];"
            "[0:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[a0];"
            "[1:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[a1];"
            "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]",
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "160k",
            "-movflags", "+faststart", str(tmp_out),
        ], check=True)
        tmp_out.replace(mp4_path)
        print(f"[FRAME-0 BAKED OK] {mp4_path.name} (+{hold_sec}s V3 1080x1920 Miniature Poster)", flush=True)
    except Exception as exc:
        print(f"[FRAME-0] Non-fatal warning (keeping original MP4): {exc}", flush=True)
    finally:
        for t in (tmp_intro, tmp_out):
            if t.exists():
                t.unlink(missing_ok=True)
    return mp4_path


def run_short_batch(args, hist_path: Path, out_dir: Path) -> None:
    slots = generate_us_peak_publish_slots(args.count)
    summary = [f"<b>🎬 BLOCKVILLE 3D SHORTS (Multi-Season Anthology) — {args.count} Episode(s)</b>"]

    for i in range(args.count):
        hist = _load_history(str(hist_path))
        season, slot = get_next_season_episode(hist, mode="short")
        print(
            f"\n{'='*64}\n[SHORT {i+1}/{args.count}] SEASON {season['season_num']} ({season['title']}) — EP {slot['ep_num']:02d}/28\n{'='*64}",
            flush=True,
        )
        ep = generate_season_short(season, slot)
        ep["next_ep_teaser"] = _build_next_episode_teaser(hist, "short", season["season_num"], slot["ep_num"])
        ep_id = ep["episode_id"]
        ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
        ep_dir = out_dir / f"short_s{season['season_num']}e{slot['ep_num']:02d}_{ts}"
        ep_dir.mkdir(parents=True, exist_ok=True)

        tl_path, m4a_path, timeline = build_episode_audio(
            ep, str(ep_dir), fps=args.fps, aspect="9:16", min_dur=62.5, max_dur=88.0
        )
        mp4_path = ep_dir / f"{ep_id}_short_{ts}.mp4"
        cover_path = ep_dir / f"{ep_id}_rawcover.jpg"
        clean_shot = ep_dir / f"{ep_id}_cleanshot.jpg"
        mini_path = ep_dir / f"{ep_id}_miniature_9x16safe.jpg"

        info = render_episode(
            Path(tl_path), Path(m4a_path), mp4_path, cover_path,
            workers=args.workers, chunk_frames=args.chunk_frames, clean_shot_out=clean_shot,
        )
        generate_blockville_miniature(clean_shot, ep, mini_path, aspect="9:16")
        mini_9x16_path = ep_dir / f"{ep_id}_miniature_1080x1920_reel.jpg"
        extract_vertical_reel_cover_9x16(mini_path, mini_9x16_path)
        youtube_miniature_sha256 = sha256_file(mini_path)
        miniature_sha256 = sha256_file(mini_9x16_path)
        miniature_fingerprint = build_visual_fingerprint(mini_9x16_path)
        miniature_art = miniature_art_direction(ep)
        miniature_visual_check = _assert_unique_episode_miniature(
            hist, ep_id, miniature_sha256, miniature_fingerprint, miniature_art
        )
        _prepend_frame0_miniature(mp4_path, mini_9x16_path, fps=args.fps, hold_sec=0.35)

        pub_at = None if args.share_now else (slots[i] if slots[i] > dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=5) else None)
        if args.dry_run:
            print(f"[DRY-RUN SHORT] S{season['season_num']} EP{slot['ep_num']:02d} | {mp4_path.name} ({info['duration']:.1f}s) | Playlist='{slot['playlist_title']}'", flush=True)
            summary.append(f"• [DRY-RUN] S{season['season_num']} EP{slot['ep_num']:02d}: {ep['title']}")
            continue

        res = upload_video_to_youtube(
            mp4_path=mp4_path, thumb_jpg_path=mini_path, episode=ep, timeline=timeline,
            is_short=True, privacy=args.privacy, publish_at_utc=pub_at,
        )
        if not res.get("thumbnail_set"):
            res["thumbnail_set"] = set_youtube_video_thumbnail(
                res["video_id"], mini_path, is_short=True
            )
        if not res.get("thumbnail_set"):
            raise RuntimeError(f"YouTube miniature was not set for {ep_id} ({res['video_id']})")
        fb_reel_id = ""
        print("[FACEBOOK ISOLATED] YouTube never cross-posts; Facebook Reels use their own warm-up pointer and schedule.", flush=True)
        advance_season_progress(hist, mode="short", season_num=season["season_num"], ep_num=slot["ep_num"])
        if res.get("playlist_id"):
            hist.setdefault("season_playlists", {})[f"s{season['season_num']}_short"] = res["playlist_id"]
        hist.setdefault("used_ids", []).append(ep_id)
        hist.setdefault("episodes", []).append({
            "mode": "short",
            "season_num": season["season_num"],
            "ep_num": slot["ep_num"],
            "episode_id": ep_id,
            "title": res["title"],
            "video_id": res["video_id"],
            "fb_reel_id": fb_reel_id,
            "url": res["url"],
            "playlist_id": res.get("playlist_id", ""),
            "thumbnail_set": res["thumbnail_set"],
            "miniature_sha256": miniature_sha256,
            "youtube_miniature_sha256": youtube_miniature_sha256,
            "miniature_fingerprint": miniature_fingerprint,
            "miniature_art_direction": miniature_art,
            "miniature_visual_check": miniature_visual_check,
            "miniature_unique": True,
            "miniature_visual_unique": True,
            "duration": info["duration"],
            "created_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        })
        _save_history(str(hist_path), hist)
        summary.append(
            f"✅ <b>S{season['season_num']} EP{slot['ep_num']:02d}</b> — {res['title']} ({info['duration']:.0f}s)\n"
            f"   🔗 {res['url']} | 🎨 Mini={res['thumbnail_set']} | 📂 PL={res.get('playlist_id', '')}"
        )

    msg = "\n".join(summary)
    print(f"\n{msg}\n", flush=True)
    send_telegram(msg)


def run_facebook_reel(args, hist_path: Path, out_dir: Path) -> None:
    """Generate exactly one Reel using Facebook's independent season pointer and warm-up ledger."""
    from blockville_shorts_only import assert_facebook_enabled

    # Owner policy (2026-12-01): Facebook Reels are disabled permanently, so the
    # Facebook path stops before it renders a single frame.
    assert_facebook_enabled("run_daily_blockville --mode facebook")
    hist = _load_history(str(hist_path))
    now = dt.datetime.now(dt.timezone.utc)
    first_date = os.environ.get("FACEBOOK_REELS_FIRST_DATE_UTC", "2026-11-30").strip()
    try:
        first_day = dt.date.fromisoformat(first_date)
    except ValueError as exc:
        raise RuntimeError(f"Invalid FACEBOOK_REELS_FIRST_DATE_UTC={first_date!r}") from exc
    if not args.dry_run and now.date() < first_day:
        raise RuntimeError(f"[FB WARM-UP HOLD] First publication date is {first_day}; today is {now.date()}")

    slot_name = os.environ.get("FB_WARMUP_SLOT", "").strip()
    try:
        daily_cap = max(0, int(os.environ.get("FB_WARMUP_DAILY_CAP", "0") or 0))
    except ValueError:
        daily_cap = 0
    today = now.strftime("%Y-%m-%d")
    today_rows = [e for e in hist.get("episodes", []) if e.get("date") == today]
    if not args.dry_run and slot_name and any(e.get("warmup_slot") == slot_name for e in today_rows):
        print(f"[FB WARM-UP GUARD] Slot {slot_name} already published today — clean no-op.", flush=True)
        return
    if not args.dry_run and daily_cap and len(today_rows) >= daily_cap:
        print(f"[FB WARM-UP GUARD] Daily cap {daily_cap} already reached — clean no-op.", flush=True)
        return

    season, slot = get_next_season_episode(hist, mode="short")
    print(
        f"\n{'='*64}\n[FACEBOOK REEL] SEASON {season['season_num']} ({season['title']}) — EP {slot['ep_num']:02d}/28\n{'='*64}",
        flush=True,
    )
    ep = generate_season_short(season, slot)
    ep["next_ep_teaser"] = _build_next_episode_teaser(hist, "short", season["season_num"], slot["ep_num"])
    ep_id = ep["episode_id"]
    ts = now.strftime("%Y%m%d_%H%M%S")
    ep_dir = out_dir / f"facebook_reel_s{season['season_num']}e{slot['ep_num']:02d}_{ts}"
    ep_dir.mkdir(parents=True, exist_ok=True)

    tl_path, m4a_path, timeline = build_episode_audio(
        ep, str(ep_dir), fps=args.fps, aspect="9:16", min_dur=62.5, max_dur=88.0
    )
    mp4_path = ep_dir / f"{ep_id}_facebook_reel_{ts}.mp4"
    cover_path = ep_dir / f"{ep_id}_rawcover.jpg"
    clean_shot = ep_dir / f"{ep_id}_cleanshot.jpg"
    mini_path = ep_dir / f"{ep_id}_miniature_9x16safe.jpg"
    info = render_episode(
        Path(tl_path), Path(m4a_path), mp4_path, cover_path,
        workers=args.workers, chunk_frames=args.chunk_frames, clean_shot_out=clean_shot,
    )
    generate_blockville_miniature(clean_shot, ep, mini_path, aspect="9:16")
    mini_9x16_path = ep_dir / f"{ep_id}_miniature_1080x1920_reel.jpg"
    extract_vertical_reel_cover_9x16(mini_path, mini_9x16_path)
    miniature_sha256 = sha256_file(mini_9x16_path)
    miniature_fingerprint = build_visual_fingerprint(mini_9x16_path)
    miniature_art = miniature_art_direction(ep)
    miniature_visual_check = _assert_unique_episode_miniature(
        hist, ep_id, miniature_sha256, miniature_fingerprint, miniature_art
    )
    _prepend_frame0_miniature(mp4_path, mini_9x16_path, fps=args.fps, hold_sec=0.35)

    if args.dry_run:
        print(f"[DRY-RUN FACEBOOK REEL] S{season['season_num']} EP{slot['ep_num']:02d} | {mp4_path.name} ({info['duration']:.1f}s)", flush=True)
        return

    fb_reel_id = upload_fb_reel(mp4_path=mp4_path, episode=ep, thumb_path=mini_9x16_path)
    if not fb_reel_id:
        raise RuntimeError("Facebook Reel upload returned no video id; Facebook pointer will not advance")

    advance_season_progress(hist, mode="short", season_num=season["season_num"], ep_num=slot["ep_num"])
    hist.setdefault("used_ids", []).append(ep_id)
    hist.setdefault("episodes", []).append({
        "mode": "facebook_reel",
        "date": today,
        "warmup_slot": slot_name,
        "season_num": season["season_num"],
        "ep_num": slot["ep_num"],
        "episode_id": ep_id,
        "title": ep.get("title", ""),
        "fb_reel_id": str(fb_reel_id),
        "miniature_sha256": miniature_sha256,
        "miniature_fingerprint": miniature_fingerprint,
        "miniature_art_direction": miniature_art,
        "miniature_visual_check": miniature_visual_check,
        "miniature_unique": True,
        "miniature_visual_unique": True,
        "duration": info["duration"],
        "created_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    })
    _save_history(str(hist_path), hist)
    send_telegram(
        f"🎬 <b>WATCH BLOCK VILLE — Facebook Reel LIVE!</b>\n"
        f"S{season['season_num']} EP{slot['ep_num']:02d}: {ep.get('title', ep_id)}\n"
        f"FB Reel ID: <code>{fb_reel_id}</code> | slot={slot_name}"
    )


def run_longform_movie(args, hist_path: Path, out_dir: Path) -> None:
    from blockville_shorts_only import assert_shorts_only

    assert_shorts_only("run_daily_blockville --mode longform")
    hist = _load_history(str(hist_path))
    season, slot = get_next_season_episode(hist, mode="longform")
    print(
        f"\n{'='*64}\n[DAILY 12-15m MOVIE] SEASON {season['season_num']} ({season['title']}) — EP {slot['ep_num']:02d}/28\n{'='*64}",
        flush=True,
    )
    ep = generate_season_movie(season, slot)
    ep["next_ep_teaser"] = _build_next_episode_teaser(hist, "longform", season["season_num"], slot["ep_num"])
    ep_id = ep["episode_id"]
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
    ep_dir = out_dir / f"movie_s{season['season_num']}e{slot['ep_num']:02d}_{ts}"
    ep_dir.mkdir(parents=True, exist_ok=True)

    tl_path, m4a_path, timeline = build_episode_audio(
        ep, str(ep_dir), fps=args.fps, aspect="16:9", min_dur=0.0
    )
    mp4_path = ep_dir / f"{ep_id}_16x9_{ts}.mp4"
    cover_path = ep_dir / f"{ep_id}_rawcover.jpg"
    clean_shot = ep_dir / f"{ep_id}_cleanshot_16x9.jpg"
    mini_path = ep_dir / f"{ep_id}_miniature_16x9.jpg"

    info = render_episode(
        Path(tl_path), Path(m4a_path), mp4_path, cover_path,
        workers=args.workers, chunk_frames=args.chunk_frames, clean_shot_out=clean_shot,
    )
    generate_blockville_miniature(clean_shot, ep, mini_path, aspect="16:9")
    try:
        from PIL import Image as _PILImg
        if mini_path.exists():
            _PILImg.open(mini_path).convert("RGB").save(mini_path, "JPEG", quality=93, optimize=True, progressive=True, dpi=(500, 500))
    except Exception:
        pass

    miniature_identity = f"longform:{ep_id}"
    miniature_sha256 = sha256_file(mini_path)
    miniature_fingerprint = build_visual_fingerprint(mini_path, composition="full-16x9")
    miniature_art = miniature_art_direction(ep)
    miniature_visual_check = _assert_unique_episode_miniature(
        hist, miniature_identity, miniature_sha256, miniature_fingerprint, miniature_art
    )

    if args.dry_run:
        print(f"[DRY-RUN MOVIE] S{season['season_num']} EP{slot['ep_num']:02d} | {mp4_path.name} ({info['duration']/60:.2f}m) | Playlist='{slot['playlist_title']}'", flush=True)
        return

    res = upload_video_to_youtube(
        mp4_path=mp4_path, thumb_jpg_path=mini_path, episode=ep, timeline=timeline,
        is_short=False, privacy=args.privacy, publish_at_utc=None,
    )
    fb_vid_id = ""
    print("[FACEBOOK REELS-ONLY] Long-form cross-post is disabled by owner policy.", flush=True)
    advance_season_progress(hist, mode="longform", season_num=season["season_num"], ep_num=slot["ep_num"])
    if res.get("playlist_id"):
        hist.setdefault("season_playlists", {})[f"s{season['season_num']}_longform"] = res["playlist_id"]
    hist.setdefault("used_longform", []).append(ep_id)
    hist.setdefault("episodes", []).append({
        "mode": "longform",
        "season_num": season["season_num"],
        "ep_num": slot["ep_num"],
        "episode_id": ep_id,
        "title": res["title"],
        "video_id": res["video_id"],
        "fb_video_id": fb_vid_id,
        "url": res["url"],
        "playlist_id": res.get("playlist_id", ""),
        "thumbnail_set": res["thumbnail_set"],
        "miniature_identity": miniature_identity,
        "miniature_sha256": miniature_sha256,
        "miniature_fingerprint": miniature_fingerprint,
        "miniature_art_direction": miniature_art,
        "miniature_visual_check": miniature_visual_check,
        "miniature_unique": True,
        "miniature_visual_unique": True,
        "duration": info["duration"],
        "chapters": len(timeline.get("chapters") or []),
        "created_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    })
    _save_history(str(hist_path), hist)
    try:
        from v30_apex_engine import on_longform_published
        _segs = [(float(c.get("start_sec", 0)), float(c.get("end_sec", c.get("start_sec", 0) + 30)), str(c.get("title", ""))) for c in (timeline.get("chapters") or [])]
        on_longform_published(
            brand="watch_block_ville", video_id=res["video_id"], mp4_path=str(mp4_path), thumb_path=str(mini_path),
            title=res["title"], summary=str(ep.get("premise", ep.get("logline", ""))), total_dur_sec=float(info["duration"]),
            timed_segments=_segs, privacy=args.privacy, upload_wave1_teaser=True,
        )
    except Exception as _v30e:
        print(f"[V30 APEX HOOK WARN] {_v30e}", flush=True)

    msg = (
        f"🎬🔥 <b>SEASON {season['season_num']} EP {slot['ep_num']:02d}/28 — FULL 3D MOVIE LIVE!</b>\n"
        f"✅ <b>{res['title']}</b> ({info['duration']/60:.1f} min | 1920x1080 Full HD)\n"
        f"🔗 {res['url']} | 🎨 Mini={res['thumbnail_set']} | 📂 PL={res.get('playlist_id', '')}"
    )
    print(f"\n{msg}\n", flush=True)
    send_telegram(msg)


def main():
    ap = argparse.ArgumentParser(description="BLOCKVILLE 3D Multi-Season YouTube API v3 Autopilot")
    ap.add_argument("--mode", choices=["short", "longform"], default="short")
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--chunk-frames", type=int, default=120)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--privacy", choices=["public", "unlisted", "private"], default="public")
    ap.add_argument("--episode-id", default="")
    ap.add_argument("--force-vault", action="store_true")
    ap.add_argument("--share-now", action="store_true")
    ap.add_argument("--youtube-only", action="store_true", help="Legacy explicit isolation flag; YouTube is always isolated from Facebook")
    ap.add_argument("--facebook-only", action="store_true", help="Publish through the independent Facebook Reels warm-up only")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--out-dir", default="/tmp/blockville_out")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    hist_path = BASE_DIR / "published_history.json"

    if args.facebook_only and args.youtube_only:
        raise SystemExit("Choose only one isolation mode: --facebook-only or --youtube-only")
    if args.facebook_only and args.mode != "short":
        raise SystemExit("--facebook-only supports Reels/short mode only")

    if args.facebook_only:
        run_facebook_reel(args, BASE_DIR / "state" / "facebook_reels_history.json", out_dir)
    elif args.mode == "longform":
        run_longform_movie(args, hist_path, out_dir)
    else:
        run_short_batch(args, hist_path, out_dir)


if __name__ == "__main__":
    main()
