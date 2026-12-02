#!/usr/bin/env python3
"""
BLOCKVILLE 3D AUTOPILOT — blockville_dedup_youtube.py

Finds and removes **duplicate uploads** of the same episode on the YouTube
channel (`Watch block ville`).

Why this exists: on 2026-12-02 two runs of `blockville_youtube_4h.yml` were alive
at the same time. One published EP11 and recorded it; the other published the
same episode number with a different title and then failed while persisting its
ledger, so the channel ended up with two "S1 EP11" Shorts.

The workflow-side fix (`Re-sync the ledger before deciding`) stops new
duplicates. This tool cleans up any that already exist:

    python3 blockville_dedup_youtube.py              # dry-run, prints the plan
    python3 blockville_dedup_youtube.py --apply      # delete the duplicates

Only videos on this channel are touched, only when two or more uploads share the
same `S1 EP<NN>` prefix, and exactly one per episode is kept — the one whose
title matches the ledger, otherwise the earliest upload.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

LEDGER = Path("state/blockville_social_history.json")
EP_RE = re.compile(r"\bS(\d+)\s*EP\s*0*(\d{1,3})\b", re.IGNORECASE)
SHORT_RE = re.compile(r"\b(shorts?|#shorts)\b", re.IGNORECASE)


def normalise_title(text: str) -> str:
    s = (text or "").lower()
    s = SHORT_RE.sub(" ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def episode_key(title: str) -> str | None:
    """``"S1 EP11 …"`` -> ``"S1EP11"``; anything else -> ``None``."""
    match = EP_RE.search(title or "")
    if not match:
        return None
    return f"S{match.group(1)}EP{int(match.group(2))}"


def ledger_titles(ledger: dict) -> dict[str, str]:
    """episode key -> the title the repository recorded as published."""
    out: dict[str, str] = {}
    for entry in ledger.get("episodes", []) or []:
        key = episode_key(entry.get("title", ""))
        if not key:
            num = entry.get("ep_num")
            season = entry.get("season_num", 1)
            if isinstance(num, int):
                key = f"S{season}EP{num}"
        if key and entry.get("title"):
            out[key] = entry["title"]
    return out


def plan_duplicates(videos: list[dict], titles: dict[str, str]) -> tuple[list[dict], list[dict]]:
    """Split uploads into (keep, delete).

    ``videos`` items: ``{"video_id", "title", "published_at"}``.
    One upload per episode key is kept; every other upload of the same key is
    returned for deletion.
    """
    groups: dict[str, list[dict]] = {}
    for video in videos:
        key = episode_key(video.get("title", ""))
        if key:
            groups.setdefault(key, []).append(video)

    keep: list[dict] = []
    delete: list[dict] = []
    for key, items in groups.items():
        items = sorted(items, key=lambda v: v.get("published_at", ""))
        wanted = normalise_title(titles.get(key, ""))
        chosen = None
        if wanted:
            for item in items:
                if normalise_title(item.get("title", "")) == wanted:
                    chosen = item
                    break
        if chosen is None:
            chosen = items[0]
        keep.append(dict(chosen, episode=key))
        for item in items:
            if item["video_id"] != chosen["video_id"]:
                delete.append(dict(item, episode=key, kept=chosen["video_id"]))
    return keep, delete


def build_service():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials(
        None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=["https://www.googleapis.com/auth/youtube"],
    )
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def uploads_playlist_id(service) -> str:
    response = service.channels().list(part="contentDetails", mine=True).execute()
    items = response.get("items") or []
    if not items:
        raise RuntimeError("the authorised channel returned no contentDetails")
    return items[0]["contentDetails"]["relatedPlaylists"]["uploads"]


def recent_uploads(service, playlist_id: str, limit: int = 40) -> list[dict]:
    videos: list[dict] = []
    page_token = None
    while len(videos) < limit:
        response = (
            service.playlistItems()
            .list(
                part="snippet,contentDetails",
                playlistId=playlist_id,
                maxResults=min(50, limit - len(videos)),
                pageToken=page_token,
            )
            .execute()
        )
        for item in response.get("items", []):
            snippet = item.get("snippet", {})
            videos.append(
                {
                    "video_id": item["contentDetails"]["videoId"],
                    "title": snippet.get("title", ""),
                    "published_at": item["contentDetails"].get("videoPublishedAt")
                    or snippet.get("publishedAt", ""),
                }
            )
        page_token = response.get("nextPageToken")
        if not page_token:
            break
    return videos


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Delete duplicate episode uploads on YouTube.")
    parser.add_argument("--apply", action="store_true", help="actually delete (default: dry-run)")
    parser.add_argument("--limit", type=int, default=40, help="how many recent uploads to inspect")
    parser.add_argument("--ledger", type=Path, default=LEDGER)
    parser.add_argument(
        "--only",
        action="append",
        default=[],
        metavar="S1EP11",
        help="limit the cleanup to these episode keys (repeatable)",
    )
    args = parser.parse_args(argv)

    ledger = json.loads(args.ledger.read_text(encoding="utf-8"))
    titles = ledger_titles(ledger)
    service = build_service()
    videos = recent_uploads(service, uploads_playlist_id(service), args.limit)
    keep, delete = plan_duplicates(videos, titles)
    if args.only:
        wanted = {key.upper() for key in args.only}
        delete = [item for item in delete if item["episode"].upper() in wanted]
        keep = [item for item in keep if item["episode"].upper() in wanted]

    print(f"[DEDUP] inspected {len(videos)} uploads · {len(keep)} episodes · {len(delete)} duplicate(s)")
    for item in delete:
        action_word = "DELETE" if args.apply else "would delete"
        print(
            f"[DEDUP] {action_word} "
            f"{item['video_id']} · {item['title']} · published {item['published_at']} "
            f"(keeping {item['kept']})"
        )
        # A notice is visible in the Actions UI *and* readable through the API,
        # which is how the owner checks the result without opening the log.
        print(
            f"::notice title=DEDUP {action_word}::"
            f"{item['video_id']} · {item['title']} · keeping {item['kept']}"
        )
    print(f"::notice title=DEDUP summary::{len(delete)} duplicate(s) of {len(keep)} episodes"
          f" · {'applied' if args.apply else 'dry-run'}")
    if not delete:
        print("[DEDUP] channel is clean")
        return 0

    failures = 0
    for item in delete:
        if not args.apply:
            continue
        try:
            service.videos().delete(id=item["video_id"]).execute()
            print(f"[DEDUP] deleted {item['video_id']}")
        except Exception as exc:  # keep going: report every failure instead of hiding it
            failures += 1
            print(f"[DEDUP] FAILED to delete {item['video_id']}: {exc}")
            if os.environ.get("GITHUB_STEP_SUMMARY"):
                with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
                    summary.write(f"- ❌ could not delete `{item['title']}` ({item['video_id']}): {exc}\n")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
