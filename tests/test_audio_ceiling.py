"""The 88s platform ceiling must never crash the audio mix.

Regression for GitHub Actions run 46682573737, which died inside
``build_episode_audio`` with::

    ValueError: operands could not be broadcast together with shapes (0,) (37248,)

The hard clamp shortened ``total_dur`` while the voice chunks still started
past the new end, so the '' slice of the bus was empty. The tail is now trimmed
coherently (beats / words / SFX that no longer fit are dropped) and the mix
guards every voice chunk start.
"""

from __future__ import annotations

import wave

import numpy as np
import pytest

import audio_engine_v1 as ae

SR = ae.SR


def _beat(idx: int) -> dict:
    return {
        "id": f"b{idx:02d}",
        "location": "street",
        "camera": "medium",
        "speaker": "milo",
        "chars": ["milo"],
        "vfx": "none",
        "badge": None,
        "sfx": [],
        "gap_after": 0.13,
    }


def _fake_synthesizer(seconds: float):
    """Stand-in for the hub TTS call: every beat is ``seconds`` long."""

    async def _synth(episode, out_dir, rate_override=None, concurrency=6, voice_map=None):  # noqa: ARG001
        import os

        os.makedirs(out_dir, exist_ok=True)
        frames = np.zeros(int(seconds * SR), dtype=np.float32) + 0.05
        payload = (frames * 32767).astype("<i2").tobytes()
        results = []
        for idx, _beat in enumerate(episode["beats"]):
            path = os.path.join(out_dir, f"fake_{idx}.wav")
            with wave.open(path, "wb") as handle:
                handle.setnchannels(1)
                handle.setsampwidth(2)
                handle.setframerate(SR)
                handle.writeframes(payload)
            words = [
                {"word": f"w{i}", "start": 0.2 * i, "end": 0.2 * i + 0.15}
                for i in range(4)
            ]
            results.append((idx, path, words))
        return results

    return _synth


def _build(tmp_path, monkeypatch, count: int, seconds: float):
    monkeypatch.setattr(ae, "_synthesize_all", _fake_synthesizer(seconds))
    episode = {
        "episode_id": "ceiling_test",
        "title": "TEST",
        "bgm_style": "pizzicato",
        "beats": [_beat(i) for i in range(count)],
    }
    return ae.build_episode_audio(
        episode,
        str(tmp_path),
        fps=30,
        aspect="9:16",
        min_dur=62.5,
        max_dur=88.0,
    )


def test_over_ceiling_episode_is_trimmed_not_crashed(tmp_path, monkeypatch):
    # 12 beats x 9s = 108s of speech: impossible to squeeze into 88s.
    _timeline_path, _m4a, timeline = _build(tmp_path, monkeypatch, count=12, seconds=9.0)

    assert timeline["total_dur"] <= 88.0 + 1e-6
    assert timeline["total_dur"] >= 62.5
    assert timeline["beats"], "tail trim must keep the beats that still fit"
    for beat in timeline["beats"]:
        assert beat["end"] <= timeline["total_dur"] + 1e-6
        assert beat["voice_end"] <= beat["end"] + 1e-6
    # Words belonging to dropped beats must not survive in the timeline.
    kept_end = max(beat["end"] for beat in timeline["beats"])
    for word in timeline["words"]:
        assert word["start"] < kept_end + 1e-6


def test_episode_inside_ceiling_keeps_every_beat(tmp_path, monkeypatch):
    _timeline_path, _m4a, timeline = _build(tmp_path, monkeypatch, count=8, seconds=9.0)

    assert timeline["total_dur"] <= 88.0 + 1e-6
    assert len(timeline["beats"]) == 8
    assert len(timeline["words"]) == 32
