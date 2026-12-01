#!/usr/bin/env python3
"""Official publishing specs per platform — Shorts, Reels and TikTok only.

@owner policy (2026-12-01): one vertical master is rendered once and published to
YouTube Shorts, Facebook Reels and TikTok, but **each platform is validated
against its own official measurements** before any upload.  Long-form is
disabled (see :mod:`blockville_shorts_only`).

Reference specs (checked 2026-12-01):

* **TikTok** — 9:16, recommended 1080x1920 (min 540x960), 3 s – 10 min,
  MP4/MOV H.264 + AAC, upload ≤ 4 GB, caption ≤ 2200 chars, cover 1080x1920.
* **YouTube Shorts** — 9:16 vertical, ≤ 3 min (Shorts eligibility), 1080x1920
  recommended, custom thumbnail 1280x720 (16:9) ≤ 2 MB JPG/PNG,
  title ≤ 100 chars, description ≤ 5000 chars.
* **Facebook Reels** — 9:16, 1080x1920 recommended (min 540x960), 3 – 90 s,
  MP4 H.264 + AAC, ≤ 4 GB, cover 1080x1920.

The shared master therefore targets :data:`SHARED_MIN_SECONDS` –
:data:`SHARED_MAX_SECONDS` seconds at 1080x1920, which is legal everywhere.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image

from blockville_frame_zero import probe_video

PLATFORMS = ("youtube_shorts", "facebook_reels", "tiktok")

# One render satisfies every platform: YouTube needs ≥ 60 s for Creator Rewards,
# Facebook Reels stops at 90 s and TikTok is happy in between.
SHARED_MIN_SECONDS = 62.5
SHARED_MAX_SECONDS = 88.0
SHARED_FPS = 30
SHARED_WIDTH = 1080
SHARED_HEIGHT = 1920

SPECS: dict[str, dict] = {
    "tiktok": {
        "label": "TikTok",
        "video": {
            "width": 1080, "height": 1920, "aspect": "9:16",
            "min_width": 540, "min_height": 960,
            "min_duration": 3.0, "max_duration": 600.0,
            "max_bytes": 4 * 1024 ** 3,
        },
        "cover": {"width": 1080, "height": 1920},
        "text": {"caption_max": 2200},
        "source": "TikTok upload specs: 9:16 1080x1920, 3s-10min, ≤4GB, caption ≤2200",
    },
    "youtube_shorts": {
        "label": "YouTube Shorts",
        "video": {
            "width": 1080, "height": 1920, "aspect": "9:16",
            "min_width": 1080, "min_height": 1920,
            "min_duration": 60.0, "max_duration": 180.0,
            "max_bytes": 256 * 1024 ** 3,
        },
        "cover": {"width": 1280, "height": 720, "max_bytes": 2 * 1024 * 1024},
        "text": {"title_max": 100, "description_max": 5000},
        "source": "YouTube Shorts: vertical ≤3min; custom thumbnail 1280x720 ≤2MB",
    },
    "facebook_reels": {
        "label": "Facebook Reels",
        "video": {
            "width": 1080, "height": 1920, "aspect": "9:16",
            "min_width": 540, "min_height": 960,
            "min_duration": 3.0, "max_duration": 90.0,
            "max_bytes": 4 * 1024 ** 3,
        },
        "cover": {"width": 1080, "height": 1920},
        "text": {"caption_max": 2200},
        "source": "Facebook Reels: 9:16 1080x1920, 3-90s, ≤4GB",
    },
}


def platform_spec(platform: str) -> dict:
    key = str(platform or "").strip().lower()
    if key not in SPECS:
        raise RuntimeError(f"Unknown platform spec: {platform!r} (expected one of {PLATFORMS})")
    return SPECS[key]


def _aspect_ok(width: int, height: int, expected: str) -> bool:
    want_w, want_h = (int(part) for part in expected.split(":"))
    return abs((width / float(max(1, height))) - (want_w / float(want_h))) < 0.01


def video_report(platform: str, video_path: str | Path) -> dict:
    spec = platform_spec(platform)["video"]
    path = Path(video_path)
    if not path.exists():
        raise RuntimeError(f"[SPEC {platform}] missing video {path}")
    info = probe_video(path)
    size = path.stat().st_size
    checks = {
        "width": (info["width"], spec["width"]),
        "height": (info["height"], spec["height"]),
        "min_width": (info["width"], spec["min_width"]),
        "min_height": (info["height"], spec["min_height"]),
        "min_duration": (round(info["duration"], 3), spec["min_duration"]),
    }
    problems: list[str] = []
    if info["width"] < spec["min_width"] or info["height"] < spec["min_height"]:
        problems.append(
            f"resolution {info['width']}x{info['height']} below minimum "
            f"{spec['min_width']}x{spec['min_height']}"
        )
    if not _aspect_ok(info["width"], info["height"], spec["aspect"]):
        problems.append(f"aspect {info['width']}x{info['height']} is not {spec['aspect']}")
    if info["duration"] < spec["min_duration"]:
        problems.append(f"duration {info['duration']:.2f}s below {spec['min_duration']}s")
    if info["duration"] > spec["max_duration"]:
        problems.append(f"duration {info['duration']:.2f}s above {spec['max_duration']}s")
    if size > spec["max_bytes"]:
        problems.append(f"file size {size / 1024 ** 3:.2f}GB above {spec['max_bytes'] / 1024 ** 3:.0f}GB")
    return {
        "platform": platform,
        "label": platform_spec(platform)["label"],
        "video": str(path),
        "width": info["width"],
        "height": info["height"],
        "fps": round(float(info["fps"]), 3),
        "duration_seconds": round(info["duration"], 3),
        "size_bytes": size,
        "checks": {name: {"value": value, "expected": expected} for name, (value, expected) in checks.items()},
        "problems": problems,
        "ok": not problems,
    }


def cover_report(
    platform: str, cover_path: str | Path, *, kind: str = "cover", extra_report: dict | None = None
) -> dict:
    spec = platform_spec(platform)
    spec_cover = spec.get(kind) or spec.get("cover") or {}
    path = Path(cover_path)
    if not path.exists():
        raise RuntimeError(f"[SPEC {platform}] missing cover {path}")
    with Image.open(path) as image:
        width, height = image.size
    size = path.stat().st_size
    problems: list[str] = []
    if spec_cover.get("width") and (width, height) != (spec_cover["width"], spec_cover["height"]):
        problems.append(
            f"{kind} {width}x{height} must be {spec_cover['width']}x{spec_cover['height']}"
        )
    if spec_cover.get("max_bytes") and size > spec_cover["max_bytes"]:
        problems.append(f"{kind} {size / 1024 ** 2:.2f}MB above {spec_cover['max_bytes'] / 1024 ** 2:.0f}MB")
    report = {
        "platform": platform,
        kind: str(path),
        f"{kind}_width": width,
        f"{kind}_height": height,
        f"{kind}_size_bytes": size,
        "problems": problems,
        "ok": not problems,
    }
    if extra_report:
        report["problems"] = problems + list(extra_report.get("problems") or [])
        report["ok"] = not report["problems"]
    return report


def assert_caption(platform: str, caption: str | None) -> dict:
    spec = platform_spec(platform).get("text") or {}
    problems = []
    limit = spec.get("caption_max")
    if caption and limit and len(caption) > limit:
        problems.append(f"caption {len(caption)} chars above {limit}")
    return {"platform": platform, "caption_chars": len(caption or ""), "problems": problems, "ok": not problems}


def assert_platform_media(
    platform: str,
    video_path: str | Path,
    cover_path: str | Path | None = None,
    *,
    cover_kind: str = "cover",
    caption: str | None = None,
) -> dict:
    """Fail closed when a file does not match the platform's official spec."""
    report = {"platform": platform}
    video = video_report(platform, video_path)
    report["video"] = video
    problems = list(video["problems"])
    if cover_path is not None:
        cover = cover_report(platform, cover_path, kind=cover_kind)
        report[cover_kind] = cover
        problems += cover["problems"]
    if caption is not None:
        text = assert_caption(platform, caption)
        report["caption"] = text
        problems += text["problems"]
    report["problems"] = problems
    report["ok"] = not problems
    if problems:
        raise RuntimeError(
            f"[SPEC {platform}] media rejected — " + "; ".join(problems)
        )
    spec = platform_spec(platform)
    print(
        f"[SPEC {platform} OK] {video['width']}x{video['height']} · "
        f"{video['duration_seconds']}s · {video['fps']}fps · "
        f"limits {spec['video']['min_duration']}-{spec['video']['max_duration']}s",
        flush=True,
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate media against each platform's official spec")
    parser.add_argument("--platform", default="tiktok", choices=list(PLATFORMS))
    parser.add_argument("--video", required=True)
    parser.add_argument("--cover", default="")
    parser.add_argument("--cover-kind", default="cover")
    parser.add_argument("--caption", default=None)
    args = parser.parse_args()
    report = assert_platform_media(
        args.platform,
        args.video,
        args.cover or None,
        cover_kind=args.cover_kind,
        caption=args.caption,
    )
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
