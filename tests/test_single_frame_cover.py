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


def test_cover_is_generated_not_rotated_and_never_resembles_a_sibling() -> None:
    from blockville_tiktok_stream import audit_history, render_unique_cover

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        # Worst case for uniqueness: every episode shares the exact same scene.
        shot = _scene_shot(tmp_path / "shared_scene.jpg", (20, 40, 90))
        history: dict = {"episodes": []}
        accepted = []
        titles = [
            ("CREDIT SCORE", "OVER HEAD?!"), ("GRAVITY TAX", "$299/MO?!"),
            ("500% TIP LAW", "MANDATORY?!"), ("RENT AUCTION", "BID WARS?!"),
            ("NOISE LAW", "WHISPER?!"),
        ]
        for index, (top, bottom) in enumerate(titles, start=1):
            episode = dict(season_num=1, ep_num=index, episode_id=f"ep{index:02d}_test",
                           thumb_top=top, thumb_bottom=bottom)
            out = tmp_path / f"{episode['episode_id']}_cover.jpg"
            cover = render_unique_cover(shot, episode, out, history, episode["episode_id"])
            with Image.open(out) as image:
                assert image.size == (1080, 1920)
            assert cover["closest_prior_score"] < 0.88, cover
            assert cover["direction"]["label"] == f"S1 · EP {index:02d}"
            history["episodes"].append({
                "episode_id": episode["episode_id"],
                "status": "sent",
                "miniature_sha256": cover["digest"],
                "miniature_fingerprint": cover["fingerprint"],
                "cover_recipe": cover["direction"]["recipe"],
            })
            accepted.append((cover["fingerprint"], cover["direction"]["recipe"]))

        for i in range(len(accepted)):
            for j in range(i + 1, len(accepted)):
                assert visual_similarity(accepted[i][0], accepted[j][0])["near_duplicate"] is False
                assert accepted[i][1] != accepted[j][1]
        assert audit_history(history)["duplicates"] == []


def test_platform_specs_fail_closed() -> None:
    from blockville_platform_specs import (
        SHARED_MAX_SECONDS, assert_caption, assert_platform_media, platform_spec,
    )

    assert 60.0 <= SHARED_MAX_SECONDS <= 90.0  # one master must fit YouTube + Reels
    assert platform_spec("tiktok")["video"]["max_duration"] == 600.0

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        clip = _synthetic_clip(tmp_path / "short2s.mp4", seconds=2)
        cover = tmp_path / "cover.jpg"
        Image.new("RGB", (1080, 1920), (20, 10, 40)).save(cover)
        for platform in ("tiktok", "facebook_reels", "youtube_shorts"):
            try:
                assert_platform_media(platform, clip, cover, cover_kind="cover")
            except RuntimeError as exc:
                assert "duration" in str(exc), exc
            else:  # pragma: no cover - a 2 s clip must never pass
                raise AssertionError(f"{platform} accepted a 2 s clip")

    assert assert_caption("tiktok", "x" * 300)["ok"] is True
    assert assert_caption("tiktok", "x" * 2300)["ok"] is False


def _main() -> int:
    test_single_frame_cover_is_exactly_one_frame()
    print("[TEST] single-frame cover: exactly 1 frame @ 0.000s — OK")
    test_cover_is_generated_not_rotated_and_never_resembles_a_sibling()
    print("[TEST] covers are generated (no rotation) and never resemble a sibling — OK")
    test_platform_specs_fail_closed()
    print("[TEST] per-platform specs fail closed (duration / cover / caption) — OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
