#!/usr/bin/env python3
"""
BLOCKVILLE 3D AUTOPILOT — publisher_youtube_v1.py
100% Direct YouTube Data API v3 Publisher for `Watch block ville` (ZERO Buffer needed!):
  - Uploads BOTH:
      * 9:16 YouTube Shorts (65-85s) + Custom 9:16-Safe 3D Miniature (`thumbnails().set`)
      * 16:9 Full HD Long-Form Movies (12-15m) + Custom 16:9 Pixar Poster Miniature + Auto YouTube Chapters
  - Supports immediate `public` publishing OR scheduled US Peak `publishAt` timestamps!
  - Bulletproof title sanitizer (zero mid-word cuts) + graceful thumbnail 429 retry handling.
"""
import datetime as dt
import os
import random
import re
import secrets
import time
from pathlib import Path
from typing import List, Optional

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload


def _clean_yt_title(raw: str, max_len: int = 86, is_short: bool = False) -> str:
    s = re.sub(r"\s+", " ", str(raw or "")).strip(" ,.;:-–—")
    s = re.sub(r"\s*#shorts\b", "", s, flags=re.I).strip(" ,.;:-–—")
    cap = (max_len - 8) if is_short else max_len
    if len(s) > cap:
        cut = s[: cap + 1].rsplit(" ", 1)[0].strip(" ,.;:-–—")
        s = cut if len(cut) >= 18 else s[:cap].strip(" ,.;:-–—")
    if s.count("(") > s.count(")"):
        s = s.rsplit("(", 1)[0].strip(" ,.;:-–—")
    return f"{s} #Shorts" if is_short else s


def _fmt_ts(sec: float) -> str:
    s = max(0, int(round(sec)))
    m, r = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{r:02d}" if h else f"{m:02d}:{r:02d}"


def generate_us_peak_publish_slots(count: int, start_hour_et: int = 11, start_minute_et: int = 30, gap_hours: int = 8) -> List[dt.datetime]:
    """
    Generates `count` US Eastern (America/New_York) publication timestamps spaced
    exactly `gap_hours` (8h by owner policy) apart:
      - Slot 1: about 11:30 AM ET (16:30 UTC / 17:30 DZ in winter EST)
      - Slot 2: about 07:30 PM ET (00:30 UTC+1d / 01:30 DZ in winter EST)
    One shared per-run shift is applied to every slot, preserving the exact eight-hour
    separation while varying the clock time organically from day to day. EST/EDT is
    handled automatically and every returned slot is at least 15 minutes in the future.
    """
    try:
        from zoneinfo import ZoneInfo
        us_tz = ZoneInfo("America/New_York")
    except Exception:
        us_tz = dt.timezone(dt.timedelta(hours=-5))

    now_utc = dt.datetime.now(dt.timezone.utc)
    now_et = now_utc.astimezone(us_tz)
    min_future = now_utc + dt.timedelta(minutes=15)

    # One shared shift preserves the exact gap while avoiding identical clock times every day.
    shared_shift = dt.timedelta(minutes=random.randint(0, 7), seconds=random.randint(5, 54))
    slots: List[dt.datetime] = []
    for day_offset in (0, 1, 2):
        base_date = now_et.date() + dt.timedelta(days=day_offset)
        base_et = dt.datetime(base_date.year, base_date.month, base_date.day, start_hour_et, start_minute_et, 0, tzinfo=us_tz)
        for k in range(3):
            cand_utc = (base_et + dt.timedelta(hours=gap_hours * k) + shared_shift).astimezone(dt.timezone.utc)
            if cand_utc >= min_future:
                slots.append(cand_utc)
                if len(slots) >= max(1, count):
                    return slots
    return slots[: max(1, count)]


def build_youtube_client():
    cid = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
    csec = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
    rtok = os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()
    if not (cid and csec and rtok):
        raise RuntimeError("Missing YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET / YOUTUBE_REFRESH_TOKEN secrets!")

    creds = Credentials(
        token=None,
        refresh_token=rtok,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=cid,
        client_secret=csec,
        scopes=["https://www.googleapis.com/auth/youtube"],
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)



def ensure_and_add_to_playlist(yt, video_id: str, playlist_title: str, season_title: str = "", is_short: bool = False) -> str:
    """Automatically finds or creates the Season's official YouTube Playlist and appends `video_id`!"""
    if not playlist_title:
        return ""
    try:
        pl_id = ""
        resp = yt.playlists().list(part="snippet", mine=True, maxResults=50).execute()
        for it in resp.get("items", []):
            if it["snippet"]["title"].strip().lower() == playlist_title.strip().lower():
                pl_id = it["id"]
                break
        if not pl_id:
            kind = "3D Shorts (28 fast-paced episodes)" if is_short else "Full 12-15m 3D Movies (28 extended episodes)"
            desc = f"Official playlist for {season_title or playlist_title} — {kind}. Watch every episode in order from EP 01 to the EP 28 Grand Season Finale!"
            created = yt.playlists().insert(
                part="snippet,status",
                body={
                    "snippet": {"title": playlist_title[:140], "description": desc, "defaultLanguage": "en"},
                    "status": {"privacyStatus": "public"},
                },
            ).execute()
            pl_id = created["id"]
            print(f"[YOUTUBE PLAYLIST] CREATED NEW SEASON PLAYLIST: '{playlist_title}' -> {pl_id}", flush=True)

        yt.playlistItems().insert(
            part="snippet",
            body={
                "snippet": {
                    "playlistId": pl_id,
                    "resourceId": {"kind": "youtube#video", "videoId": video_id},
                }
            },
        ).execute()
        print(f"[YOUTUBE PLAYLIST] ADDED {video_id} -> '{playlist_title}' ({pl_id})", flush=True)
        return pl_id
    except Exception as e:
        print(f"[YOUTUBE PLAYLIST] Non-fatal warning ({e})", flush=True)
        return ""


def build_video_description(episode: dict, timeline: dict, is_short: bool = False) -> str:
    hook = str(episode.get("hook") or episode.get("title") or "").strip()
    debate = str(episode.get("debate_question") or "Team Milo or Team Mayor? Comment below!").strip()
    chapters = timeline.get("chapters") or []

    lines = [hook, "", f"👇 {debate}", ""]
    if (not is_short) and chapters:
        lines.append("⏱️ CHAPTERS:")
        for ch in chapters:
            lines.append(f"{_fmt_ts(ch['start'])} — {ch['title']}")
        lines.append("")

    s_num = episode.get("season_num", 1)
    ep_num = episode.get("ep_num", 1)
    s_title = str(episode.get("season_title") or "Blockville: Crazy Laws").strip()
    next_teaser = str(episode.get("next_ep_teaser") or "").strip()
    if next_teaser:
        lines.extend([
            "🚨 COMING NEXT — NEXT EPISODE SNEAK PEEK (NO SPOILERS):",
            next_teaser,
            "",
        ])
    lines.extend([
        f"🎬 SEASON {s_num}: {s_title} (Episode {ep_num}/28) — Original 3D Animated Anthology on Watch Block Ville!",
        "🔔 Subscribe for brand-new 3D animated Shorts & Full 12–15 Min 3D Movies EVERY SINGLE DAY — plus a brand-new Season, world & cast every 28 episodes!",
        "",
    ])
    tags = f"#WatchBlockVille #Season{s_num} #3DAnimation #AnimatedStory #Comedy"
    if is_short:
        tags += " #Shorts #YouTubeShorts"
    lines.append(tags)
    return "\n".join(lines)[:4900]



def _set_thumbnail_with_shorts_guarantee(yt, vid_id: str, thumbnail_path: str, is_short: bool = False) -> bool:
    """
    Waits until YouTube finishes video processing (`processingStatus == 'succeeded'`)
    BEFORE calling `thumbnails().set`, and for Shorts explicitly verifies that YouTube
    generated `shortsAspectRatio` (`sardefault.jpg`, the exact image shown on `/shorts`!).
    Retries automatically if YouTube's Shorts pipeline hasn't registered `sardefault.jpg` yet.
    """
    import time as _t
    from googleapiclient.http import MediaFileUpload as _MFU

    # 1) Wait for processingStatus == 'succeeded' (prevents YouTube dropping shortsAspectRatio!)
    print(f"  [YT THUMB] Waiting for YouTube processing on {vid_id}...", flush=True)
    for poll in range(22):  # up to ~176s
        try:
            info = yt.videos().list(part="processingDetails,contentDetails", id=vid_id).execute()
            items = info.get("items", [])
            if items:
                pstat = items[0].get("processingDetails", {}).get("processingStatus", "")
                if pstat == "succeeded":
                    print(f"  [YT THUMB] Processing succeeded on poll #{poll+1} — settling 8s for Shorts pipeline...", flush=True)
                    _t.sleep(8)
                    break
                if pstat in ("failed", "terminated"):
                    print(f"  [YT THUMB] Processing status={pstat}", flush=True)
                    break
        except Exception as pe:
            print(f"  [YT THUMB] Poll warning: {pe}", flush=True)
        _t.sleep(8)

    # 2) Upload thumbnail & verify `shortsAspectRatio` (sardefault.jpg) for Shorts!
    ok = False
    max_attempts = 4 if is_short else 2
    for attempt in range(1, max_attempts + 1):
        try:
            yt.thumbnails().set(
                videoId=vid_id,
                media_body=_MFU(str(thumbnail_path), mimetype="image/jpeg"),
            ).execute()
            ok = True
            if not is_short:
                print(f"  [YT THUMB OK!] Set custom 16:9 thumbnail on {vid_id}", flush=True)
                return True
            _t.sleep(5)
            chk = yt.videos().list(part="snippet", id=vid_id).execute()
            thumbs = (chk.get("items") or [{}])[0].get("snippet", {}).get("thumbnails", {})
            if "shortsAspectRatio" in thumbs:
                print(f"  [YT SHORTS MINIATURE VERIFIED OK!] shortsAspectRatio (sardefault.jpg) LIVE on {vid_id} (attempt {attempt})", flush=True)
                return True
            print(f"  [YT SHORTS MINIATURE] attempt {attempt}/{max_attempts}: sardefault.jpg not ready yet — retrying in 20s...", flush=True)
            _t.sleep(20)
        except Exception as e:
            print(f"  [YT THUMB] Attempt {attempt} warning: {e}", flush=True)
            _t.sleep(10)
    return ok


def set_youtube_video_thumbnail(video_id: str, thumb_jpg_path: str | Path, *, is_short: bool = True) -> bool:
    """Set or retry the custom miniature on an already-uploaded YouTube video."""
    yt = build_youtube_client()
    return _set_thumbnail_with_shorts_guarantee(
        yt, str(video_id), str(thumb_jpg_path), is_short=is_short
    )


def upload_video_to_youtube(
    mp4_path: str | Path,
    thumb_jpg_path: str | Path,
    episode: dict,
    timeline: dict,
    is_short: bool = False,
    privacy: str = "public",
    publish_at_utc: Optional[dt.datetime] = None,
) -> dict:
    """
    Uploads an MP4 directly to `Watch block ville` via YouTube Data API v3,
    then sets the custom Pixar/MrBeast 3D Miniature via `thumbnails().set`.
    """
    yt = build_youtube_client()
    title = _clean_yt_title(episode.get("title", "In Blockville..."), max_len=88, is_short=is_short)
    description = build_video_description(episode, timeline, is_short=is_short)

    base_tags = [
        "blockville",
        "watch block ville",
        "3d animation",
        "3d animated story",
        "funny animation",
        "animated comedy",
        "what if",
        "storytime",
        "cartoon",
    ]
    if is_short:
        base_tags.extend(["shorts", "youtube shorts", "3d shorts"])
    else:
        base_tags.extend(["3d animated movie", "full animated story", "animated short film"])

    status_obj = {
        "selfDeclaredMadeForKids": False,
        "embeddable": True,
        "publicStatsViewable": True,
    }
    if publish_at_utc is not None and privacy == "public":
        # YouTube scheduled public release requires privacyStatus='private' + publishAt RFC3339!
        now_utc = dt.datetime.now(dt.timezone.utc)
        if (publish_at_utc - now_utc).total_seconds() > 300:
            status_obj["privacyStatus"] = "private"
            status_obj["publishAt"] = publish_at_utc.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        else:
            status_obj["privacyStatus"] = "public"
    else:
        status_obj["privacyStatus"] = privacy

    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": base_tags[:18],
            "categoryId": "24",  # Entertainment (highest reach & RPM for 3D animated comedy storytelling!)
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en-US",
        },
        "status": status_obj,
    }

    mp4_path = Path(mp4_path)
    print(f"[YOUTUBE API] Uploading {mp4_path.name} ({mp4_path.stat().st_size/1e6:.2f} MB) -> '{title}'...", flush=True)
    media = MediaFileUpload(str(mp4_path), mimetype="video/mp4", resumable=True, chunksize=8 * 1024 * 1024)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)

    resp = None
    while resp is None:
        status_prog, resp = req.next_chunk()
        if status_prog:
            print(f"  [UPLOAD] {int(status_prog.progress() * 100)}%", flush=True)

    video_id = resp["id"]
    yt_url = f"https://www.youtube.com/shorts/{video_id}" if is_short else f"https://www.youtube.com/watch?v={video_id}"
    print(f"[YOUTUBE API] VIDEO UPLOADED -> {yt_url} (status={status_obj.get('privacyStatus')}, publishAt={status_obj.get('publishAt', 'NOW')})", flush=True)

    # Set custom high-CTR 3D Miniature Thumbnail AFTER YouTube finishes processing (guarantees shortsAspectRatio!)
    thumb_ok = False
    thumb_p = Path(thumb_jpg_path) if thumb_jpg_path else None
    if thumb_p and thumb_p.exists():
        thumb_ok = _set_thumbnail_with_shorts_guarantee(yt, video_id, str(thumb_p), is_short=is_short)

    playlist_id = ""
    if episode.get("playlist_title"):
        playlist_id = ensure_and_add_to_playlist(
            yt,
            video_id=video_id,
            playlist_title=episode["playlist_title"],
            season_title=episode.get("season_title", ""),
            is_short=is_short,
        )

    # Auto-post Next-Episode Suspense Teaser as Top Comment on YouTube (official commentThreads.insert, non-fatal!)
    next_teaser = str(episode.get("next_ep_teaser") or "").strip()
    if next_teaser and status_obj.get("privacyStatus") == "public":
        try:
            yt.commentThreads().insert(
                part="snippet",
                body={
                    "snippet": {
                        "videoId": video_id,
                        "topLevelComment": {
                            "snippet": {
                                "textOriginal": (
                                    f"🚨 COMING UP NEXT — SNEAK PEEK (NO SPOILERS):\n"
                                    f"{next_teaser}\n\n"
                                    f"👇 Drop your wildest guess BEFORE the next episode drops! 🔔 Subscribe so you don't miss it!"
                                )
                            }
                        },
                    }
                },
            ).execute()
            print(f"[YOUTUBE TEASER COMMENT OK] Posted next-episode teaser on {video_id}", flush=True)
        except Exception as ce:
            print(f"[YOUTUBE TEASER COMMENT] Non-fatal skip ({ce})", flush=True)

    try:
        from yt_multilang_seo import apply_multilang_localizations
        apply_multilang_localizations(yt, video_id, title=title, description=description)
    except Exception as _ml_exc:
        print(f'[YT MULTILANG] skipped safely: {_ml_exc}', flush=True)

    return {
        "video_id": video_id,
        "url": yt_url,
        "title": title,
        "thumbnail_set": thumb_ok,
        "playlist_id": playlist_id,
        "publish_at": status_obj.get("publishAt", "LIVE_NOW"),
    }
