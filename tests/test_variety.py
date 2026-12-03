"""20 voice packs + 20 montage templates, dealt so nothing repeats.

Owner ask: "add 20 voices + 20 montage templates so it does not get repetitive".
The deck must actually *not* repeat — so the bag is checked here, not just the
inventory.
"""
import random

import pytest

import blockville_variety as bv


def test_twenty_voices_and_twenty_templates_exist_and_are_unique():
    assert len(bv.VOICE_PACKS) == 20
    assert len(bv.EDIT_TEMPLATES) == 20
    assert len({p["id"] for p in bv.VOICE_PACKS}) == 20
    assert len({t["id"] for t in bv.EDIT_TEMPLATES}) == 20
    assert len({p["name"] for p in bv.VOICE_PACKS}) == 20
    assert len({t["name"] for t in bv.EDIT_TEMPLATES}) == 20


def test_every_voice_pack_covers_the_whole_cast():
    for pack in bv.VOICE_PACKS:
        assert set(pack["cast"]) == set(bv.CAST), pack["id"]
        for voice, rate, pitch in pack["cast"].values():
            assert voice.startswith("en-") and voice.endswith("Neural")
            assert rate.endswith("%") and pitch.endswith("Hz")


def test_every_template_uses_shots_the_renderer_knows():
    allowed = {"medium", "closeup", "two_shot", "wide", "low_hero", "dramatic_zoom"}
    vfx_allowed = {"none", "cash_rain", "gold_rain", "red_alert", "giant_head", "comic_pow", "laser_glow"}
    for tpl in bv.EDIT_TEMPLATES:
        assert set(tpl["cameras"]) <= allowed, tpl["id"]
        assert set(tpl["vfx_accents"]) <= vfx_allowed, tpl["id"]
        assert 0.5 <= float(tpl["gap_scale"]) <= 1.5, tpl["id"]
        assert tpl["badge_style"] in {"shout", "pill"}


def test_the_first_twenty_episodes_get_twenty_different_voices_then_reshuffle(tmp_path, monkeypatch):
    monkeypatch.setenv(bv.STATE_ENV, str(tmp_path / "variety.json"))
    rng = random.Random(7)
    voices = [bv.assign(f"S1EP{i:02d}", rng)["voice"] for i in range(2, 22)]
    assert len(set(voices)) == 20, "all 20 voices must be used once before any repeat"
    templates = [bv.VOICE_BY_ID  # sanity: template bag is separate
                 and bv.load_state()["assignments"][f"S1EP{i:02d}"]["template"] for i in range(2, 22)]
    assert len(set(templates)) == 20, "all 20 templates must be used once before any repeat"
    # 21st episode starts a new deck and must not repeat the 20th assignment
    nxt = bv.assign("S1EP22", rng)
    assert nxt["voice"] != voices[-1]


def test_the_same_episode_keeps_its_voice_and_template(tmp_path, monkeypatch):
    monkeypatch.setenv(bv.STATE_ENV, str(tmp_path / "variety.json"))
    first = bv.assign("S1EP11")
    again = bv.assign("S1EP11")
    assert first == again
    assert first["voice_name"] and first["template_name"]


def test_the_voice_and_the_edit_rotate_independently(tmp_path, monkeypatch):
    monkeypatch.setenv(bv.STATE_ENV, str(tmp_path / "variety.json"))
    assignments = [bv.assign(f"S1EP{i:02d}") for i in range(2, 12)]
    pairs = {(a["voice"], a["template"]) for a in assignments}
    assert len(pairs) == 10, "voice+template pairs must not repeat inside one deck"


def test_apply_template_rewrites_the_shots_without_mutating_the_input():
    beats = [
        {"id": "b01", "camera": "wide", "vfx": "none", "gap_after": 0.2, "badge": {"text": "X", "style": "pill"}},
        {"id": "b02", "camera": "wide", "vfx": "cash_rain", "gap_after": 0.2, "badge": {"text": "Y", "style": "pill"}},
        {"id": "b03", "camera": "wide", "vfx": "none", "gap_after": 0.2},
    ]
    template = bv.TEMPLATE_BY_ID["mt09_rapid"]
    out = bv.apply_template(beats, template)
    assert [b["camera"] for b in out] == ["closeup", "medium", "closeup"]
    assert out[0]["gap_after"] < beats[0]["gap_after"]
    assert out[0]["vfx"] != "none"
    assert out[1]["vfx"] == "cash_rain"
    assert out[1]["vfx"] == "cash_rain", "an explicit story effect must win over the template accent"
    assert out[0]["badge"]["style"] == "shout"
    # the story itself is untouched
    assert [b["camera"] for b in beats] == ["wide", "wide", "wide"]
    assert beats[0]["gap_after"] == 0.2


def test_accents_land_on_every_other_beat_only():
    beats = [{"id": f"b0{i}", "vfx": "none"} for i in range(1, 5)]
    out = bv.apply_template(beats, bv.TEMPLATE_BY_ID["mt05_money"])
    assert out[0]["vfx"] == "cash_rain"
    assert out[1]["vfx"] == "none", "an accent on every beat reads as no editing at all"
    assert out[2]["vfx"] == "cash_rain"
    assert out[3]["vfx"] == "none"


def test_a_missing_state_file_is_not_fatal(tmp_path, monkeypatch):
    monkeypatch.setenv(bv.STATE_ENV, str(tmp_path / "nope" / "variety.json"))
    assignment = bv.assign("S1EP99")
    assert assignment["voice"] in bv.VOICE_BY_ID
    assert (tmp_path / "nope" / "variety.json").exists()


def test_every_pitch_is_accepted_by_edge_tts():
    import re

    pattern = re.compile(r"^[+-]\d+Hz$")
    for pack in bv.VOICE_PACKS:
        for speaker, (_voice, _rate, pitch) in pack["cast"].items():
            assert pattern.match(pitch), f"{pack['id']}/{speaker}: {pitch!r}"


def test_a_bare_zero_pitch_is_repaired_instead_of_killing_the_render():
    assert bv.normalise_pitch("0Hz") == "+0Hz"
    assert bv.normalise_pitch("+0Hz") == "+0Hz"
    assert bv.normalise_pitch("-4Hz") == "-4Hz"
    assert bv.normalise_pitch("") == "+0Hz"


def test_voice_cast_always_returns_valid_pitches(monkeypatch):
    broken = {"id": "vpXX", "name": "Broken", "cast": {c: ("en-US-AvaNeural", "+1%", "0Hz") for c in bv.CAST}}
    monkeypatch.setitem(bv.VOICE_BY_ID, "vpXX", broken)
    cast = bv.voice_cast("vpXX")
    import re

    pattern = re.compile(r"^[+-]\d+Hz$")
    assert all(pattern.match(pitch) for _v, _r, pitch in cast.values())
