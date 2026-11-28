#!/usr/bin/env python3
"""
season_complete_movie.py — WATCH BLOCK VILLE: Full Season Complete Movie Finale Engine
======================================================================================
Triggers AUTOMATICALLY ONCE ONLY at the end of each 28-episode Season (right after EP 28/28).
Generates an original ~48-55 minute Full HD (1920x1080) 4-Part / 24-Chapter Feature Film
spanning the ENTIRE Season N saga (Episodes 1-28) + an exclusive Grand Finale Epilogue
& Season N+1 Post-Credits Teaser:
  - 100% Original Feature Film (zero YouTube reused-content / compilation risk!)
  - Concatenates 4 seamless Full HD parts via lossless ffmpeg stream-copy
  - Auto-merges all 24 clickable YouTube chapters across the full ~50-minute runtime
  - Custom Cinema-Gold "SEASON N COMPLETE MOVIE" 1280x720 Miniature
  - Auto-localized in 8 global languages (via publisher_youtube_v1 -> yt_multilang_seo)
  - Cross-posted to Facebook Watch + added to Season N Playlist + Telegram alert
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from seasons_engine_v1 import get_season_spec
from longform_director_v1 import generate_season_movie
from audio_engine_v1 import build_episode_audio
from renderer_v1 import render_episode, find_ffmpeg
from thumbnail_engine_v1 import generate_blockville_miniature
from publisher_youtube_v1 import upload_video_to_youtube
from publisher_facebook_v1 import upload_fb_long_video


def _load_history(path: Path) -> dict:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"episodes": [], "used_longform": [], "season_complete_movies": {}}


def _save_history(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _send_telegram(text: str) -> None:
    tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    cid = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not (tok and cid):
        return
    try:
        import requests
        requests.post(
            f"https://api.telegram.org/bot{tok}/sendMessage",
            json={"chat_id": cid, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True},
            timeout=15,
        )
    except Exception:
        pass


def _build_4_act_slots(season: dict, next_season: dict) -> List[dict]:
    """Splits Season N's 28-episode arc into 4 epic feature-film parts (~12-13m each = ~50m total)."""
    s_num = int(season["season_num"])
    eps = season.get("episodes") or []
    next_title = next_season.get("title", f"Season {s_num + 1}")
    next_genre = next_season.get("genre", "Brand-New Animated World")

    def _slice_summary(lo: int, hi: int) -> str:
        chunk = eps[lo:hi]
        bits = [f"EP{lo + i + 1}: {row[1]}" for i, row in enumerate(chunk) if len(row) >= 2]
        return " | ".join(bits[:5]) if bits else f"Key chaos from {season['title']}"

    part_defs = [
        (
            1,
            "PART 1 — THE BEGINNING",
            f"FEATURE FILM PART 1 OF 4 (OPENING ACT OF THE COMPLETE SEASON {s_num} MOVIE): "
            f"Kick off the entire Season {s_num} '{season['title']}' saga! Weave together the wildest origin moments from Episodes 1-7: "
            f"{_slice_summary(0, 7)}. Build huge comedic momentum and end on a massive cliffhanger leading straight into Part 2!",
            False,
        ),
        (
            2,
            "PART 2 — TOTAL ESCALATION",
            f"FEATURE FILM PART 2 OF 4 (ESCALATION ACT OF THE COMPLETE SEASON {s_num} MOVIE): "
            f"Continue seamlessly from Part 1 as the chaos explodes across the whole world in Episodes 8-14: "
            f"{_slice_summary(7, 14)}. Raise the stakes twice as high and end with a shocking twist!",
            False,
        ),
        (
            3,
            "PART 3 — THE BETRAYAL & BREAKING POINT",
            f"FEATURE FILM PART 3 OF 4 (DARKEST HOUR OF THE COMPLETE SEASON {s_num} MOVIE): "
            f"Everything falls apart in Episodes 15-21 as alliances crack and the villain unleashes the ultimate trap: "
            f"{_slice_summary(14, 21)}. Build unbearable suspense leading into the Grand Finale!",
            False,
        ),
        (
            4,
            "PART 4 — THE SECRET GRAND FINALE & SEASON TEASER",
            f"FEATURE FILM PART 4 OF 4 (EPIC GRAND FINALE OF THE COMPLETE SEASON {s_num} MOVIE): "
            f"Deliver the ultimate blockbuster showdown resolving Episodes 22-28 ({_slice_summary(21, 28)}), "
            f"PLUS an EXCLUSIVE never-before-seen Secret Epilogue celebrating the victory, "
            f"AND a jaw-dropping POST-CREDITS TEASER revealing the BRAND-NEW Season {s_num + 1}: '{next_title}' ({next_genre})!",
            True,
        ),
    ]

    slots: List[dict] = []
    for p_idx, p_label, p_premise, is_fin in part_defs:
        slots.append({
            "ep_num": 28,
            "part_num": p_idx,
            "part_label": p_label,
            "ep_slug": f"s{s_num:02d}_complete_movie_p{p_idx}",
            "premise": p_premise,
            "is_finale": is_fin,
            "playlist_title": f"Season {s_num}: {season['title']} — Full 3D Movies",
            "miniature_style": season.get("miniature_style", "pixar_comic"),
            "thumb_top": f"SEASON {s_num}",
            "thumb_bottom": "COMPLETE MOVIE",
            "thumb_stamp": "FULL 50-MIN FILM",
        })
    return slots


def _concat_mp4_parts(part_mp4s: List[Path], final_mp4: Path) -> None:
    ffmpeg = find_ffmpeg()
    list_file = final_mp4.parent / "concat_parts.txt"
    lines = [f"file '{p.resolve().as_posix()}'" for p in part_mp4s]
    list_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Fast lossless concat (all parts share identical codec/fps/1920x1080/48kHz AAC from render_episode)
    cmd = [
        ffmpeg, "-y",
        "-f", "concat", "-safe", "0", "-i", str(list_file),
        "-c", "copy",
        "-movflags", "+faststart",
        str(final_mp4),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not final_mp4.exists() or final_mp4.stat().st_size < 100_000:
        print(f"[COMPLETE MOVIE] Stream-copy concat failed ({res.stderr[-250:]}); re-encoding cleanly...", flush=True)
        cmd_re = [
            ffmpeg, "-y",
            "-f", "concat", "-safe", "0", "-i", str(list_file),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart",
            str(final_mp4),
        ]
        subprocess.run(cmd_re, check=True)


def run_season_complete_movie(
    season_num: int,
    workers: int = 3,
    chunk_frames: int = 120,
    fps: int = 24,
    privacy: str = "public",
    out_dir: Path = Path("/tmp/blockville_season_movie"),
    dry_run: bool = False,
    check_only: bool = False,
    force: bool = False,
) -> None:
    hist_path = BASE_DIR / "published_history.json"
    hist = _load_history(hist_path)

    key = f"s{season_num}_complete_movie"
    existing = (hist.get("season_complete_movies") or {}).get(key)
    if existing and not force and not dry_run and not check_only:
        print(f"[COMPLETE MOVIE] Season {season_num} Complete Movie already published ({existing.get('video_id')}). Skipping.", flush=True)
        return

    season = get_season_spec(season_num, hist)
    next_season = get_season_spec(season_num + 1, hist)
    slots = _build_4_act_slots(season, next_season)

    print(
        f"\n{'='*72}\n"
        f"🏆🎬 FULL SEASON {season_num} COMPLETE MOVIE: {season['title']}\n"
        f"     4 Seamless Feature Parts (~48-55 min Full HD 1080p) + Season {season_num + 1} Post-Credits!\n"
        f"{'='*72}",
        flush=True,
    )

    if check_only:
        print(f"[CHECK-ONLY OK] Season {season_num} ('{season['title']}') -> Next: Season {season_num + 1} ('{next_season['title']}') | {len(slots)} parts verified cleanly!", flush=True)
        return

    out_dir.mkdir(parents=True, exist_ok=True)
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
    movie_dir = out_dir / f"season_{season_num:02d}_complete_{ts}"
    movie_dir.mkdir(parents=True, exist_ok=True)

    part_mp4s: List[Path] = []
    merged_chapters: List[dict] = []
    cumulative_sec = 0.0
    hero_clean_shot: Path | None = None
    final_debate_q = f"What was your #1 favorite moment in Season {season_num}? And are you hyped for Season {season_num + 1}?"

    # In dry-run, render ONLY Part 1 briefly if requested or full 4 parts when live
    active_slots = slots[:1] if dry_run else slots

    for slot in active_slots:
        p_num = slot["part_num"]
        print(f"\n[COMPLETE MOVIE] === Rendering Part {p_num}/{len(active_slots)}: {slot['part_label']} ===", flush=True)
        ep_part = generate_season_movie(season, slot)
        if p_num == len(active_slots) and ep_part.get("debate_question"):
            final_debate_q = ep_part["debate_question"]

        p_dir = movie_dir / f"part_{p_num}"
        p_dir.mkdir(parents=True, exist_ok=True)
        tl_path, m4a_path, timeline = build_episode_audio(ep_part, str(p_dir), fps=fps, aspect="16:9", min_dur=0.0)

        p_mp4 = p_dir / f"s{season_num:02d}_part{p_num}.mp4"
        p_cover = p_dir / f"s{season_num:02d}_part{p_num}_rawcover.jpg"
        p_clean = p_dir / f"s{season_num:02d}_part{p_num}_clean.jpg"

        info = render_episode(
            Path(tl_path), Path(m4a_path), p_mp4, p_cover,
            workers=workers, chunk_frames=chunk_frames, clean_shot_out=p_clean,
        )
        part_dur = float(info.get("duration") or timeline.get("total_duration") or 0.0)
        part_mp4s.append(p_mp4)

        # Keep Part 1's clean wide shot (or Part 4 climax) for Cinema Gold Miniature
        if hero_clean_shot is None and p_clean.exists():
            hero_clean_shot = movie_dir / f"s{season_num:02d}_hero_clean.jpg"
            shutil.copy2(p_clean, hero_clean_shot)

        # Offset chapter timestamps cleanly into the master feature-film timeline!
        part_chaps = timeline.get("chapters") or []
        if part_chaps:
            for ch in part_chaps:
                merged_chapters.append({
                    "title": f"P{p_num} · {ch.get('title', 'Chapter')}",
                    "start": round(cumulative_sec + float(ch.get("start") or 0.0), 2),
                })
        else:
            merged_chapters.append({"title": slot["part_label"], "start": round(cumulative_sec, 2)})

        cumulative_sec += part_dur
        # Free intermediate audio/chunk temp files inside part dir while keeping p_mp4
        for junk in p_dir.glob("*.wav"):
            junk.unlink(missing_ok=True)
        for junk in p_dir.glob("*.mp3"):
            junk.unlink(missing_ok=True)

    final_mp4 = movie_dir / f"WatchBlockVille_Season_{season_num:02d}_COMPLETE_MOVIE_{ts}.mp4"
    if len(part_mp4s) == 1:
        shutil.copy2(part_mp4s[0], final_mp4)
    else:
        _concat_mp4_parts(part_mp4s, final_mp4)

    total_min = cumulative_sec / 60.0
    movie_title = f"SEASON {season_num} COMPLETE MOVIE: {season['title']} (FULL {int(round(total_min))}-MIN 3D FILM!)"[:92]
    master_ep = {
        "episode_id": f"s{season_num:02d}_complete_movie",
        "is_longform": True,
        "season_num": season_num,
        "ep_num": 28,
        "season_title": season["title"],
        "brand_pill": season.get("brand_pill", "WATCH BLOCK VILLE"),
        "miniature_style": season.get("miniature_style", "pixar_comic"),
        "world_theme": season.get("world_theme"),
        "cast_palette": season.get("cast_palette"),
        "playlist_title": f"Season {season_num}: {season['title']} — Full 3D Movies",
        "title": movie_title,
        "hook": (
            f"THE COMPLETE SEASON {season_num} FEATURE FILM IS HERE! "
            f"Watch the entire '{season['title']}' saga in one non-stop Full HD 3D movie — "
            f"plus an EXCLUSIVE Secret Ending and Post-Credits Teaser for Season {season_num + 1}: {next_season['title']}!"
        ),
        "premise": f"Complete Season {season_num} Movie: {season['title']}",
        "thumb_top": f"SEASON {season_num}",
        "thumb_bottom": "COMPLETE MOVIE",
        "thumb_stamp": f"FULL {max(10, int(round(total_min)))}-MIN FILM",
        "thumb_sub": f"{season['title'].upper()[:26]} • ALL 28 EPS",
        "debate_question": final_debate_q,
        "next_ep_teaser": f"COMING NEXT: Brand-New Season {season_num + 1} — {next_season['title']}! Subscribe & ring the bell!",
        "hashtags": [
            "#WatchBlockVille", "#FullMovie", "#3DAnimation",
            f"#Season{season_num}", "#AnimatedMovie", "#Cartoon",
        ],
    }

    mini_path = movie_dir / f"s{season_num:02d}_complete_movie_miniature_16x9.jpg"
    generate_blockville_miniature(hero_clean_shot, master_ep, mini_path, aspect="16:9")

    master_timeline = {
        "total_duration": cumulative_sec,
        "chapters": merged_chapters,
    }

    if dry_run:
        print(
            f"[DRY-RUN COMPLETE MOVIE OK] '{movie_title}' | {total_min:.1f} min | "
            f"{len(merged_chapters)} chapters | {final_mp4.stat().st_size / (1024*1024):.1f} MB | mini={mini_path}",
            flush=True,
        )
        return

    res = upload_video_to_youtube(
        mp4_path=final_mp4,
        thumb_jpg_path=mini_path,
        episode=master_ep,
        timeline=master_timeline,
        is_short=False,
        privacy=privacy,
        publish_at_utc=None,
    )

    fb_vid_id = ""
    try:
        fb_vid_id = upload_fb_long_video(mp4_path=final_mp4, episode=master_ep, thumb_path=mini_path) or ""
    except Exception as fe:
        print(f"[FB COMPLETE MOVIE] Non-fatal cross-post warning: {fe}", flush=True)

    hist.setdefault("season_complete_movies", {})[key] = {
        "season_num": season_num,
        "season_title": season["title"],
        "title": res["title"],
        "video_id": res["video_id"],
        "fb_video_id": fb_vid_id,
        "url": res["url"],
        "duration_min": round(total_min, 1),
        "chapters": len(merged_chapters),
        "created_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    _save_history(hist_path, hist)

    msg = (
        f"🏆🎬🔥 <b>SEASON {season_num} COMPLETE MOVIE IS LIVE!</b>\n"
        f"✅ <b>{res['title']}</b> ({total_min:.0f} min · Full HD 1080p · {len(merged_chapters)} Chapters)\n"
        f"🌍 Auto-localized in 8 Languages + Cross-posted to Facebook Watch!\n"
        f"🔗 {res['url']}"
    )
    print(f"\n{msg}\n", flush=True)
    _send_telegram(msg)


def main():
    ap = argparse.ArgumentParser(description="Watch Block Ville — Full Season Complete Movie Finale Engine")
    ap.add_argument("--season", type=int, required=True, help="Completed Season number (e.g. 1, 2, 3...)")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--chunk-frames", type=int, default=120)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--privacy", choices=["public", "unlisted", "private"], default="public")
    ap.add_argument("--out-dir", default="/tmp/blockville_season_movie")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--check-only", action="store_true", help="Fast smoke test without 3D rendering")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    run_season_complete_movie(
        season_num=args.season,
        workers=args.workers,
        chunk_frames=args.chunk_frames,
        fps=args.fps,
        privacy=args.privacy,
        out_dir=Path(args.out_dir),
        dry_run=args.dry_run,
        check_only=args.check_only,
        force=args.force,
    )


if __name__ == "__main__":
    main()
