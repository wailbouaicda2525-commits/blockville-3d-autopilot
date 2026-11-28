#!/usr/bin/env python3
"""
BLOCKVILLE 3D AUTOPILOT — publisher_buffer_v1.py
- 100% OS-Randomized Human-Like Daily Posting Windows (secrets.randbelow) across US Peak Hours
- Zero OAuth / Zero Google Cloud -> Direct PUBLIC YouTube Shorts Publishing via Buffer Free GraphQL!
- Zero-Cost GitHub Releases Ephemeral CDN (auto-cleans assets >7 days old)
- Telegram Production Summary Notification
"""
import datetime as dt
import json
import os
import secrets
import urllib.error
import urllib.request
from pathlib import Path
from typing import List, Optional, Tuple


BUFFER_GQL_URL = "https://api.buffer.com/graphql"
DEFAULT_BLOCKVILLE_YT_CHANNEL_ID = "6b0a83388541f09ecbcfc97d"  # Watch block ville (YouTube)


def generate_human_random_us_slots(count: int, min_gap_minutes: int = 180) -> List[dt.datetime]:
    """
    Generates `count` unpredictable human-spaced UTC timestamps across US/EU Peak Hours
    (14:00-23:30 UTC = 9:00 AM-6:30 PM EST / 15:00-00:30 Algeria).
    """
    now = dt.datetime.now(dt.timezone.utc)
    earliest = now + dt.timedelta(minutes=25 + secrets.randbelow(45))
    if count <= 1:
        return [earliest]

    bands = [
        (0, 85),
        (240, 390),
        (510, 680),
        (760, 930),
    ]
    slots: List[dt.datetime] = []
    for i in range(count):
        lo, hi = bands[i] if i < len(bands) else (i * 240, i * 240 + 90)
        cand = earliest + dt.timedelta(minutes=lo + secrets.randbelow(max(1, hi - lo)), seconds=secrets.randbelow(55))
        if slots and (cand - slots[-1]).total_seconds() < min_gap_minutes * 60:
            cand = slots[-1] + dt.timedelta(minutes=min_gap_minutes + secrets.randbelow(55))
        slots.append(cand)
    return slots


def _gh_request(method: str, url: str, token: str, data: Optional[bytes] = None,
                content_type: str = "application/json") -> dict:
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "BlockvilleAutopilot/1.1",
    }
    if data is not None:
        headers["Content-Type"] = content_type
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=180) as r:
        body = r.read().decode("utf-8", errors="replace")
        return json.loads(body) if body.strip() else {}


def upload_to_github_release_cdn(mp4_path: Path, cover_path: Path, episode_id: str) -> Tuple[str, str]:
    """
    Uploads MP4 + JPG to a public GitHub Release (`media-cdn`) and returns direct HTTPS URLs.
    Automatically prunes release assets older than 7 days to keep storage clean.
    """
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if not token or not repo:
        raise RuntimeError("Missing GITHUB_TOKEN or GITHUB_REPOSITORY for GitHub Releases CDN")

    tag = "media-cdn"
    try:
        rel = _gh_request("GET", f"https://api.github.com/repos/{repo}/releases/tags/{tag}", token)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            payload = json.dumps({
                "tag_name": tag,
                "name": "Blockville Ephemeral Media CDN",
                "body": "Auto-managed temporary video/cover host for Buffer YouTube Shorts publishing.",
                "draft": False,
                "prerelease": False,
            }).encode()
            rel = _gh_request("POST", f"https://api.github.com/repos/{repo}/releases", token, payload)
        else:
            raise

    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)
    for asset in rel.get("assets", []):
        created = asset.get("created_at", "")
        try:
            cdt = dt.datetime.fromisoformat(created.replace("Z", "+00:00"))
            if cdt < cutoff:
                _gh_request("DELETE", f"https://api.github.com/repos/{repo}/releases/assets/{asset['id']}", token)
        except Exception:
            pass

    upload_base = rel["upload_url"].split("{")[0]
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
    mp4_name = f"{episode_id}_{stamp}.mp4"
    jpg_name = f"{episode_id}_{stamp}_cover.jpg"

    mp4_res = _gh_request(
        "POST", f"{upload_base}?name={mp4_name}", token,
        data=mp4_path.read_bytes(), content_type="video/mp4"
    )
    jpg_res = _gh_request(
        "POST", f"{upload_base}?name={jpg_name}", token,
        data=cover_path.read_bytes(), content_type="image/jpeg"
    )
    return mp4_res["browser_download_url"], jpg_res["browser_download_url"]


def _buffer_gql(query: str, variables: dict, api_key: str) -> dict:
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        BUFFER_GQL_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "BlockvilleAutopilot/1.1",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    if "errors" in res:
        raise RuntimeError(f"Buffer GraphQL errors: {res['errors']}")
    return res.get("data") or {}


def schedule_youtube_short_via_buffer(
    video_url: str,
    title: str,
    description: str,
    due_at: dt.datetime,
    channel_id: str,
    api_key: str,
    share_now: bool = False,
    thumbnail_offset_ms: int = 1800,
) -> dict:
    """
    Publishes or schedules a 100% PUBLIC YouTube Short via Buffer GraphQL API (`createPost`).
    Uses Buffer's exact `YoutubePostMetadataInput` + `AssetInput` list schema — zero Google OAuth needed!
    """
    yt_title = title.strip()
    if "#shorts" not in yt_title.lower():
        if len(yt_title) > 90:
            yt_title = yt_title[:89].rsplit(" ", 1)[0]
        yt_title = f"{yt_title} #Shorts"
    else:
        yt_title = yt_title[:98]

    post_input = {
        "channelId": channel_id,
        "text": description.strip()[:4800],
        "schedulingType": "automatic",
        "mode": "shareNow" if share_now else "customScheduled",
        "metadata": {
            "youtube": {
                "title": yt_title,
                "type": "short",
                "privacy": "public",
                "categoryId": "27",
                "madeForKids": False,
                "notifySubscribers": True,
                "embeddable": True,
                "license": "youtube",
            }
        },
        "assets": [
            {
                "video": {
                    "url": video_url,
                    "metadata": {
                        "title": yt_title,
                        "thumbnailOffset": int(thumbnail_offset_ms),
                    },
                }
            }
        ],
    }
    if not share_now:
        post_input["dueAt"] = due_at.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

    mutation = """
    mutation CreateYouTubeShort($input: CreatePostInput!) {
      createPost(input: $input) {
        ... on PostActionSuccess {
          post {
            id
            status
            dueAt
          }
        }
        ... on MutationError {
          message
        }
      }
    }
    """
    data = _buffer_gql(mutation, {"input": post_input}, api_key)
    cp = data.get("createPost") or {}
    if "message" in cp and "post" not in cp:
        raise RuntimeError(f"Buffer YouTube Short mutation error: {cp['message']}")
    return cp.get("post") or cp


def send_telegram_report(message: str) -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        return
    try:
        payload = json.dumps({
            "chat_id": chat_id,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }).encode("utf-8")
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=20).read()
    except Exception as e:
        print(f"[WARN] Telegram notify failed: {e}")
