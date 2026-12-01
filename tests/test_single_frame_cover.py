#!/usr/bin/env python3
"""Tests for the single-frame cover trick and the clean poster cover.

Runs with pytest or directly: ``python3 tests/test_single_frame_cover.py``.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw  # noqa: E402

from blockville_cover_clean import (  # noqa: E402
    clean_cover_direction,
    render_clean_cover,
)
from blockville_frame_zero import (  # noqa: E402
    bake_single_frame_cover,
    ffmpeg_binary,
    probe_video,
    verify_single_frame_cover,
)
from blockville_miniature_uniqueness import (  # noqa: E402
    build_visual_fingerprint,
    visual_similarity,
)


def _scene_shot(path: Path, palette: tuple[int, int, int]) -> Path:
    image = Image.new("RGB", (1280, 720), palette)
    draw = ImageDraw.Draw(image)
    for x in range(0, 1280, 80):
        draw.rectangle([x, 0, x + 40, 720], fill=tuple(min(255, c + 26) for c in palette))
    return path if image.save(path, quality=95) is None else path


def _synthetic_clip(path: Path, fps: int = 30, seconds: int = 3) -> Path:
    subprocess.run(
        [
            ffmpeg_binary(), "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", f"testsrc2=size=1080x1920:rate={fps}:duration={seconds}",
            "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-shortest", str(path),
        ],
        check=True,
    )
    return path


def test_single_frame_cover_is_exactly_one_frame() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        shot = _scene_shot(tmp_path / "shot.jpg", (24, 14, 56))
        cover = render_clean_cover(
            shot,
            dict(season_num=1, ep_num=1, episode_id="ep01_credit_score",
                 thumb_top="CREDIT SCORE", thumb_bottom="OVER HEAD?!", thumb_stamp="S1 • EP 01"),
            tmp_path / "cover.jpg",
        )
        clip = _synthetic_clip(tmp_path / "clip.mp4")
        before = probe_video(clip)

        bake = bake_single_frame_cover(clip, cover, fps=30)
        after = probe_video(clip)
        verify = verify_single_frame_cover(clip, cover, max_cover_frames=1)

        assert bake["cover_frames"] == 1
        assert verify["cover_frames"] == 1, "the poster must never hold more than one frame"
        assert verify["first_frame_matches_cover"] is True
        assert abs((after["duration"] - before["duration"]) - 1.0 / 30.0) < 0.02
        assert verify["thumbnail_offset_ms"] == 0


def test_clean_cover_is_1080x1920_and_episode_unique() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        episodes = [
            dict(season_num=1, ep_num=1, episode_id="ep01_credit_score",
                 thumb_top="CREDIT SCORE", thumb_bottom="OVER HEAD?!", thumb_stamp="S1 • EP 01"),
            dict(season_num=1, ep_num=2, episode_id="ep02_gravity_tax",
                 thumb_top="GRAVITY TAX", thumb_bottom="$299/MO?!", thumb_stamp="S1 • EP 02"),
        ]
        palettes = [(20, 40, 90), (120, 40, 20)]
        covers = []
        for episode, palette in zip(episodes, palettes):
            shot = _scene_shot(tmp_path / f"{episode['episode_id']}.jpg", palette)
            out = tmp_path / f"{episode['episode_id']}_cover.jpg"
            render_clean_cover(shot, episode, out)
            with Image.open(out) as image:
                assert image.size == (1080, 1920)
            covers.append(out)

        first, second = (build_visual_fingerprint(path) for path in covers)
        metrics = visual_similarity(first, second)
        assert metrics["near_duplicate"] is False, metrics
        assert clean_cover_direction(episodes[0])["recipe"] != clean_cover_direction(episodes[1])["recipe"]


def _main() -> int:
    test_single_frame_cover_is_exactly_one_frame()
    print("[TEST] single-frame cover: exactly 1 frame @ 0.000s — OK")
    test_clean_cover_is_1080x1920_and_episode_unique()
    print("[TEST] clean poster cover: 1080x1920 + episode-unique — OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
