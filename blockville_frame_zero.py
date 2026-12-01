#!/usr/bin/env python3
"""True single-frame ("1 frame") cover baking for Watch Block Ville videos.

The owner-approved trick
------------------------
The miniature is baked as **exactly one frame at t = 0.000 s** (1/fps of the
clip — 0.0333 s on a 30 fps render) and the platform thumbnail offset is pinned
to ``0`` ms.  The platform therefore reads the poster as the video cover, while
the viewer never sees a static miniature: the live 3D scene and its audio start
on the very next frame.

Everything here fails closed.  :func:`bake_single_frame_cover` re-encodes the
clip with one poster frame in front of it, and
:func:`verify_single_frame_cover` decodes the result again and proves that

* frame 0 really is the supplied cover,
* exactly **one** leading frame matches the cover (never 2+ like the old
  0.35 s / 0.8 s poster holds), and
* frame 1 already carries the live scene, so nothing is perceived.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

# House defaults: TikTok/Reels renders run at 30 fps, i.e. 1 frame = 1/30 s.
SINGLE_FRAME_FPS = 30
THUMBNAIL_OFFSET_MS = 0
# Mean absolute difference (0..1 on a 64x64 grey plate) under which two frames
# are considered the same frame.  yuv420p + scaling noise stays far below it.
MATCH_TOLERANCE = 0.045
# A live frame must differ from the poster at least this much.
LIVE_MIN_DELTA = 0.010
COMPARE_SIZE = (64, 64)

_DURATION_RE = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
_FPS_RE = re.compile(r"(\d+(?:\.\d+)?)\s*fps")
_SIZE_RE = re.compile(r"Video:.*?(\d{2,5})x(\d{2,5})", re.S)


def ffmpeg_binary() -> str:
    """Resolve a usable ffmpeg binary (system, env override, or imageio-ffmpeg)."""
    override = os.environ.get("BLOCKVILLE_FFMPEG", "").strip()
    if override:
        return override
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:  # bundled static build used by the renderer requirements
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:  # pragma: no cover - environment dependent
        raise RuntimeError("ffmpeg is required for single-frame cover baking") from exc


def _run(argv: list[str]) -> None:
    proc = subprocess.run(argv, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            "ffmpeg failed: " + " ".join(argv[:6]) + f"...\n{proc.stderr[-1200:]}"
        )


def probe_video(path: str | Path) -> dict:
    """Probe width/height/fps/duration with ffmpeg alone (no ffprobe needed)."""
    argv = [ffmpeg_binary(), "-hide_banner", "-i", str(path)]
    proc = subprocess.run(argv, capture_output=True, text=True)
    text = (proc.stderr or "") + (proc.stdout or "")
    duration_match = _DURATION_RE.search(text)
    fps_match = _FPS_RE.search(text)
    size_match = _SIZE_RE.search(text)
    if not duration_match or not fps_match or not size_match:
        raise RuntimeError(f"Could not probe video {path}: {text[-400:]}")
    hours, minutes, seconds = duration_match.groups()
    return {
        "width": int(size_match.group(1)),
        "height": int(size_match.group(2)),
        "fps": float(fps_match.group(1)),
        "duration": int(hours) * 3600 + int(minutes) * 60 + float(seconds),
    }


def _grey(path: str | Path) -> np.ndarray:
    with Image.open(path) as opened:
        grey = opened.convert("L").resize(COMPARE_SIZE, Image.Resampling.LANCZOS)
        return np.asarray(grey, dtype=np.float32) / 255.0


def _extract_first_frames(video_path: Path, count: int, out_dir: Path, mode_flag: str) -> None:
    argv = [
        ffmpeg_binary(), "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video_path),
        "-vf", f"select='lt(n\\,{count})',scale={COMPARE_SIZE[0]}:{COMPARE_SIZE[1]},format=gray",
        mode_flag, "passthrough" if mode_flag == "-fps_mode" else "0",
        "-frames:v", str(count),
        str(out_dir / "frame_%02d.png"),
    ]
    _run(argv)


def _leading_frames(video_path: str | Path, count: int) -> list[np.ndarray]:
    """Decode the first ``count`` frames exactly as stored (no frame duplication)."""
    video_path = Path(video_path)
    with tempfile.TemporaryDirectory(prefix="blockville_f0_") as tmp:
        out_dir = Path(tmp)
        last_error: Exception | None = None
        # ffmpeg >= 5.1 replaced -vsync with -fps_mode; older builds need -vsync.
        for mode_flag in ("-fps_mode", "-vsync"):
            try:
                _extract_first_frames(video_path, count, out_dir, mode_flag)
                last_error = None
                break
            except RuntimeError as exc:
                last_error = exc
        if last_error is not None:
            raise last_error
        files = sorted(out_dir.glob("frame_*.png"))
        if not files:
            raise RuntimeError(f"Could not decode frames from {video_path}")
        return [_grey(path) for path in files]


def bake_single_frame_cover(
    video_path: str | Path,
    cover_jpg: str | Path,
    fps: float | None = None,
    crf: int = 18,
) -> dict:
    """Prepend exactly one cover frame at 0.000 s and shift audio by that frame.

    The original audio is not replaced: it is delayed by exactly one frame so
    the live soundtrack stays frame-accurately in sync with the live picture.
    """
    video_path = Path(video_path)
    cover_jpg = Path(cover_jpg)
    if not video_path.exists():
        raise RuntimeError(f"Single-frame cover: missing video {video_path}")
    if not cover_jpg.exists():
        raise RuntimeError(f"Single-frame cover: missing cover {cover_jpg}")

    info = probe_video(video_path)
    width, height = info["width"], info["height"]
    if width != 1080 or height != 1920:
        raise RuntimeError(
            f"Single-frame cover requires a native 1080x1920 clip, found {width}x{height}"
        )
    frame_fps = float(fps or info["fps"] or SINGLE_FRAME_FPS)
    if frame_fps <= 0:
        raise RuntimeError("Single-frame cover requires a positive fps")
    if abs(frame_fps - info["fps"]) > 0.51:
        raise RuntimeError(
            f"Single-frame cover fps mismatch: clip={info['fps']} requested={frame_fps}"
        )
    hold = 1.0 / frame_fps
    delay_ms = int(round(hold * 1000.0))

    with Image.open(cover_jpg) as opened:
        if opened.size != (1080, 1920):
            raise RuntimeError(
                f"Single-frame cover must be 1080x1920, found {opened.size}"
            )

    merged = video_path.with_name(video_path.stem + "_singleframe.mp4")
    argv = [
        ffmpeg_binary(), "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-framerate", f"{frame_fps:.6f}", "-t", f"{hold * 3:.6f}",
        "-i", str(cover_jpg),
        "-i", str(video_path),
        "-filter_complex",
        (
            "[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,"
            "pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,"
            f"trim=end_frame=1,setpts=PTS-STARTPTS[v0];"
            "[1:v]scale=1080:1920:force_original_aspect_ratio=decrease,"
            "pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,"
            "setpts=PTS-STARTPTS[v1];"
            "[v0][v1]concat=n=2:v=1:a=0[v];"
            "[1:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"adelay={delay_ms}:all=1,apad[a]"
        ),
        "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-r", f"{frame_fps:.6f}",
        "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "160k",
        "-movflags", "+faststart", "-shortest", str(merged),
    ]
    _run(argv)
    merged.replace(video_path)

    after = probe_video(video_path)
    return {
        "single_frame_cover": True,
        "cover_frames": 1,
        "cover_frame_seconds": round(hold, 6),
        "cover_fps": round(frame_fps, 3),
        "thumbnail_offset_ms": THUMBNAIL_OFFSET_MS,
        "audio_delay_ms": delay_ms,
        "duration_before_seconds": round(info["duration"], 3),
        "duration_after_seconds": round(after["duration"], 3),
    }


def verify_single_frame_cover(
    video_path: str | Path,
    cover_jpg: str | Path,
    max_cover_frames: int = 1,
) -> dict:
    """Decode the finished clip and prove the poster lasts exactly one frame."""
    frames = _leading_frames(video_path, 4)
    if len(frames) < 2:
        raise RuntimeError("Single-frame cover verification needs at least 2 frames")
    with Image.open(cover_jpg) as opened:
        cover = np.asarray(
            opened.convert("L").resize(COMPARE_SIZE, Image.Resampling.LANCZOS),
            dtype=np.float32,
        ) / 255.0

    first_delta = float(np.abs(frames[0] - cover).mean())
    live_delta = float(np.abs(frames[1] - frames[0]).mean())

    cover_frames = 0
    for frame in frames:
        if float(np.abs(frame - cover).mean()) <= MATCH_TOLERANCE:
            cover_frames += 1
        else:
            break

    info = probe_video(video_path)
    result = {
        "single_frame_cover": True,
        "cover_frames": cover_frames,
        "cover_frame_seconds": round(1.0 / float(info["fps"] or SINGLE_FRAME_FPS), 6),
        "first_frame_matches_cover": first_delta <= MATCH_TOLERANCE,
        "first_frame_delta": round(first_delta, 5),
        "live_frame_delta": round(live_delta, 5),
        "thumbnail_offset_ms": THUMBNAIL_OFFSET_MS,
        "fps": round(float(info["fps"]), 3),
        "duration_seconds": round(info["duration"], 3),
    }

    if not result["first_frame_matches_cover"]:
        raise RuntimeError(
            f"[FRAME-ZERO] Frame 0 is not the supplied cover (delta={first_delta:.4f})"
        )
    if cover_frames > max_cover_frames:
        raise RuntimeError(
            f"[FRAME-ZERO] Cover holds {cover_frames} frames; the single-frame trick "
            f"requires exactly {max_cover_frames} (1/{info['fps']:.0f}s)"
        )
    if cover_frames < 1:
        raise RuntimeError("[FRAME-ZERO] Cover frame is missing from the encoded clip")
    if live_delta < LIVE_MIN_DELTA:
        raise RuntimeError(
            f"[FRAME-ZERO] Frame 1 is not live picture (delta={live_delta:.4f})"
        )
    return result
