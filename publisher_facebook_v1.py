#!/usr/bin/env python3
"""
BLOCKVILLE 3D ANTHOLOGY AUTOPILOT — publisher_facebook_v1.py
Direct Meta Graph API v24.0 publisher for Watch Block Ville.
Owner policy: unified cross-platform Shorts/Reels, three per day for campaign days
1–10 and four per day afterward. Long-form videos, photos, carousels, and text
posts remain hard-blocked.
"""
import json
import os
import time
from pathlib import Path
from typing import List, Optional

import requests

GRAPH_VER = "v24.0"
GRAPH_URL = f"https://graph.facebook.com/{GRAPH_VER}"
GRAPH_VIDEO_URL = f"https://graph-video.facebook.com/{GRAPH_VER}"
FB_REELS_UNLOCK_TOKEN = "OWNER-APPROVED-BLOCKVILLE-UNIFIED-SOCIAL-3-THEN-4-2026-12-02"


def _assert_facebook_reels_policy(*, reel: bool, surface: str) -> None:
    """Fail closed: only the owner-approved unified social workflow may publish."""
    flag = os.environ.get("FACEBOOK_REELS_PUBLISH_ENABLED", "0").strip().lower()
    token = os.environ.get("FACEBOOK_REELS_APPROVAL_TOKEN", "").strip()
    if not reel:
        raise RuntimeError(f"[FACEBOOK REELS-ONLY POLICY] {surface} is disabled; only Reels may publish")
    if flag not in {"1", "true", "yes", "on"} or token != FB_REELS_UNLOCK_TOKEN:
        raise RuntimeError(f"[FACEBOOK REELS LOCK] {surface} is blocked outside the owner-approved unified workflow")


def _fb_creds() -> tuple[str, str]:
    pid = os.environ.get("FB_PAGE_ID", "").strip()
    tok = os.environ.get("FB_PAGE_ACCESS_TOKEN", "").strip()
    return pid, tok


def fb_is_configured() -> bool:
    pid, tok = _fb_creds()
    return bool(pid and tok)


def _check_resp(resp: requests.Response, label: str) -> dict:
    try:
        data = resp.json()
    except Exception:
        data = {"raw": resp.text[:400]}
    if resp.status_code >= 400 or "error" in data:
        raise RuntimeError(f"[FB {label} ERROR {resp.status_code}] {data}")
    return data


def _build_fb_caption(episode: dict, is_reel: bool = True) -> str:
    s_num = episode.get("season_num", 1)
    ep_num = episode.get("ep_num", 1)
    s_title = str(episode.get("season_title") or "Blockville: Crazy Laws").strip()
    hook = str(episode.get("hook") or episode.get("title") or "").strip()
    debate = str(episode.get("debate_question") or "Would YOU survive this crazy rule? Comment below! 👇").strip()
    kind = "3D Reel" if is_reel else "Full 12–15 Min 3D Movie"
    tags = f"#WatchBlockVille #Season{s_num} #3DAnimation #AnimatedStory #Comedy #Cartoon"
    if is_reel:
        tags += " #Reels #FBReels"
    return (
        f"🎬 S{s_num} EP{ep_num:02d} ({s_title}) — {kind}\n\n"
        f"{hook}\n\n"
        f"👇 {debate}\n"
        f"🔔 Follow Watch Block Ville for new original 3D Shorts every day!\n\n"
        f"{tags}"
    )[:2050]


def set_fb_reel_cover(video_id: str, thumb_path: str | Path) -> None:
    """Attach the exact per-episode miniature to an existing Facebook Reel."""
    _, tok = _fb_creds()
    if not tok:
        raise RuntimeError("FB_PAGE_ACCESS_TOKEN is missing")
    thumb_path = Path(thumb_path)
    if not thumb_path.exists():
        raise RuntimeError(f"Facebook Reel cover is missing: {thumb_path}")
    last_error = "unknown response"
    for attempt in range(3):
        try:
            time.sleep(2.5 if attempt == 0 else 4.0)
            with thumb_path.open("rb") as tfh:
                rt = requests.post(
                    f"{GRAPH_URL}/{video_id}/thumbnails",
                    data={"is_preferred": "true", "access_token": tok},
                    files={"source": (thumb_path.name, tfh, "image/jpeg")},
                    timeout=90,
                )
            payload = rt.json() if rt.content else {}
            if rt.status_code < 400 and "error" not in payload and payload.get("success", True):
                print(f"[FB REEL COVER OK!] video_id={video_id}", flush=True)
                return
            last_error = f"HTTP {rt.status_code}: {payload}"
        except Exception as exc:
            last_error = str(exc)
            print(f"[FB REEL COVER WARN attempt {attempt+1}]: {exc}", flush=True)
    raise RuntimeError(f"Facebook Reel {video_id} exact cover was not attached: {last_error}")


def upload_fb_reel(mp4_path: str | Path, episode: dict, thumb_path: Optional[str | Path] = None) -> Optional[str]:
    """Upload one 9:16 Reel only from the owner-approved unified workflow."""
    from blockville_shorts_only import assert_facebook_enabled

    # Owner policy (2026-12-01): Facebook publishing is switched off for good.
    assert_facebook_enabled("publisher_facebook_v1.upload_fb_reel")
    _assert_facebook_reels_policy(reel=True, surface="Facebook Reel upload")
    pid, tok = _fb_creds()
    if not (pid and tok):
        print("[FB REEL] Skipped (FB_PAGE_ID / FB_PAGE_ACCESS_TOKEN secrets not set yet)", flush=True)
        return None

    mp4_path = Path(mp4_path)
    desc = _build_fb_caption(episode, is_reel=True)

    # Phase 1: Start session
    r1 = requests.post(
        f"{GRAPH_URL}/{pid}/video_reels",
        data={"upload_phase": "start", "access_token": tok},
        timeout=60,
    )
    d1 = _check_resp(r1, "REEL_START")
    video_id = d1["video_id"]
    upload_url = d1.get("upload_url") or f"https://rupload.facebook.com/video-upload/{GRAPH_VER}/{video_id}"

    # Phase 2: Binary upload
    fsize = mp4_path.stat().st_size
    with open(mp4_path, "rb") as fh:
        r2 = requests.post(
            upload_url,
            headers={
                "Authorization": f"OAuth {tok}",
                "offset": "0",
                "file_size": str(fsize),
            },
            data=fh,
            timeout=300,
        )
    _check_resp(r2, "REEL_UPLOAD")

    # Phase 3: Publish Reel
    r3 = requests.post(
        f"{GRAPH_URL}/{pid}/video_reels",
        data={
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": desc,
            "access_token": tok,
        },
        timeout=120,
    )
    _check_resp(r3, "REEL_FINISH")
    print(f"[FB REEL LIVE!] video_id={video_id} | page={pid}", flush=True)

    if thumb_path:
        set_fb_reel_cover(str(video_id), thumb_path)
    return video_id


def upload_fb_long_video(
    mp4_path: str | Path,
    episode: dict,
    thumb_path: Optional[str | Path] = None,
) -> Optional[str]:
    """Facebook long-form is intentionally blocked by the Reels-only policy."""
    _assert_facebook_reels_policy(reel=False, surface="Facebook long-form video upload")
    pid, tok = _fb_creds()
    if not (pid and tok):
        print("[FB LONG VIDEO] Skipped (FB_PAGE_ID / FB_PAGE_ACCESS_TOKEN secrets not set yet)", flush=True)
        return None

    mp4_path = Path(mp4_path)
    fsize = mp4_path.stat().st_size
    endpoint = f"{GRAPH_VIDEO_URL}/{pid}/videos"
    title = str(episode.get("title") or "Watch Block Ville — Full 3D Movie")[:100]
    desc = _build_fb_caption(episode, is_reel=False)

    # Phase 1: Start chunked session
    r1 = requests.post(
        endpoint,
        data={"upload_phase": "start", "file_size": str(fsize), "access_token": tok},
        timeout=60,
    )
    d1 = _check_resp(r1, "VIDEO_START")
    session_id = d1["upload_session_id"]
    video_id = d1["video_id"]
    start_off = int(d1.get("start_offset", 0))
    end_off = int(d1.get("end_offset", fsize))

    # Phase 2: Stream chunks cleanly
    with open(mp4_path, "rb") as fh:
        while start_off < fsize:
            chunk_len = max(1, end_off - start_off)
            fh.seek(start_off)
            chunk = fh.read(chunk_len)
            r2 = requests.post(
                endpoint,
                data={
                    "upload_phase": "transfer",
                    "upload_session_id": session_id,
                    "start_offset": str(start_off),
                    "access_token": tok,
                },
                files={"video_file_chunk": ("chunk.mp4", chunk, "application/octet-stream")},
                timeout=300,
            )
            d2 = _check_resp(r2, "VIDEO_TRANSFER")
            start_off = int(d2.get("start_offset", fsize))
            end_off = int(d2.get("end_offset", fsize))
            print(f"  [FB VIDEO UPLOAD] {min(100, int(start_off * 100 / max(1, fsize)))}%", flush=True)

    # Phase 3: Finish & Publish
    finish_data = {
        "upload_phase": "finish",
        "upload_session_id": session_id,
        "title": title,
        "description": desc,
        "published": "true",
        "access_token": tok,
    }
    r3 = requests.post(endpoint, data=finish_data, timeout=120)
    _check_resp(r3, "VIDEO_FINISH")
    print(f"[FB LONG MOVIE LIVE!] video_id={video_id} | '{title}'", flush=True)

    # Attach custom 16:9 Season Miniature thumbnail
    if thumb_path and Path(thumb_path).exists():
        for attempt in range(2):
            try:
                time.sleep(3.5 if attempt == 0 else 5.0)
                with open(thumb_path, "rb") as tfh:
                    rt = requests.post(
                        f"{GRAPH_URL}/{video_id}/thumbnails",
                        data={"is_preferred": "true", "access_token": tok},
                        files={"source": (Path(thumb_path).name, tfh, "image/jpeg")},
                        timeout=90,
                    )
                if rt.status_code < 400 and "error" not in rt.text:
                    print(f"[FB MOVIE THUMB OK!] video_id={video_id}", flush=True)
                    break
            except Exception as e:
                print(f"[FB MOVIE THUMB WARN attempt {attempt+1}]: {e}", flush=True)

    return video_id


def publish_fb_carousel(image_paths: List[str | Path], caption: str) -> Optional[str]:
    """Disabled: the page is governed by the Facebook Reels-only warm-up."""
    _assert_facebook_reels_policy(reel=False, surface="Facebook carousel post")
    pid, tok = _fb_creds()
    if not (pid and tok):
        print("[FB CAROUSEL] Skipped (FB_PAGE_ID / FB_PAGE_ACCESS_TOKEN secrets not set yet)", flush=True)
        return None

    media_ids = []
    for p in image_paths:
        with open(p, "rb") as fh:
            r = requests.post(
                f"{GRAPH_URL}/{pid}/photos",
                data={"published": "false", "access_token": tok},
                files={"source": (Path(p).name, fh, "image/jpeg")},
                timeout=90,
            )
        d = _check_resp(r, "CAROUSEL_PHOTO")
        media_ids.append(d["id"])

    payload = {"message": caption[:4500], "access_token": tok}
    for i, mid in enumerate(media_ids):
        payload[f"attached_media[{i}]"] = json.dumps({"media_fbid": mid})

    r_feed = requests.post(f"{GRAPH_URL}/{pid}/feed", data=payload, timeout=90)
    d_feed = _check_resp(r_feed, "CAROUSEL_FEED")
    post_id = d_feed.get("id", "")
    print(f"[FB CAROUSEL LIVE!] post_id={post_id} ({len(media_ids)} slides)", flush=True)
    return post_id


def publish_fb_photo_post(image_path: str | Path, caption: str) -> Optional[str]:
    """Disabled: the page is governed by the Facebook Reels-only warm-up."""
    _assert_facebook_reels_policy(reel=False, surface="Facebook photo post")
    pid, tok = _fb_creds()
    if not (pid and tok):
        print("[FB PHOTO] Skipped (FB_PAGE_ID / FB_PAGE_ACCESS_TOKEN secrets not set yet)", flush=True)
        return None

    with open(image_path, "rb") as fh:
        r = requests.post(
            f"{GRAPH_URL}/{pid}/photos",
            data={"caption": caption[:4500], "published": "true", "access_token": tok},
            files={"source": (Path(image_path).name, fh, "image/jpeg")},
            timeout=90,
        )
    d = _check_resp(r, "PHOTO_POST")
    post_id = d.get("post_id") or d.get("id", "")
    print(f"[FB PHOTO POST LIVE!] post_id={post_id}", flush=True)
    return post_id


def publish_fb_text_post(message: str) -> Optional[str]:
    """Disabled: the page is governed by the Facebook Reels-only warm-up."""
    _assert_facebook_reels_policy(reel=False, surface="Facebook text post")
    pid, tok = _fb_creds()
    if not (pid and tok):
        print("[FB TEXT] Skipped (FB_PAGE_ID / FB_PAGE_ACCESS_TOKEN secrets not set yet)", flush=True)
        return None

    r = requests.post(
        f"{GRAPH_URL}/{pid}/feed",
        data={"message": message[:4500], "access_token": tok},
        timeout=60,
    )
    d = _check_resp(r, "TEXT_POST")
    post_id = d.get("id", "")
    print(f"[FB TEXT POST LIVE!] post_id={post_id}", flush=True)
    return post_id
