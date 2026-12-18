"""The beat sheet: six acts, closed loops, readable shots — or no timeline."""
import json

import pytest

import doc_evidence as evidence
import doc_script as script


def base_dossier():
    return {
        "schema_version": 1,
        "status": "ready",
        "topic": {
            "slug": "hitler-1933",
            "title": "How Hitler Took Power in 11 Months",
            "thesis": "A democratic republic dismantled itself from the inside.",
            "period": "1933-1934",
            "language": "en",
            "format": "longform-16x9",
            "target_minutes": 6,
        },
        "ethics": {
            "reviewed_by": "owner",
            "reviewed_at": "2026-12-04T10:00:00Z",
            "denial_checked": True,
            "glorification_checked": True,
            "violence_warning": True,
            "educational_label": True,
        },
        "claims": [
            {"id": "c01", "text": "Hitler was appointed chancellor on 30 January 1933.",
             "confidence": "high", "sources": ["https://encyclopedia.ushmm.org/content/en/article/x"]},
            {"id": "c02", "text": "The Reichstag Fire Decree suspended civil liberties.",
             "confidence": "high", "sources": ["https://www.ushmm.org/learn/timeline/y"]},
            {"id": "c03", "text": "The Enabling Act passed on 23 March 1933.",
             "confidence": "high", "sources": ["https://www.iwm.org.uk/history/z"]},
        ],
        "assets": [
            {"id": "a01", "type": "photo", "license": "public-domain",
             "attribution": "Bundesarchiv, Bild 183-x", "source_url": "https://www.bundesarchiv.de/x",
             "usable_on_youtube": True},
            {"id": "a02", "type": "document", "license": "public-domain",
             "attribution": "NARA, RG 208", "source_url": "https://www.archives.gov/y",
             "usable_on_youtube": True},
        ],
        "script": [
            {"id": "b01", "act": 1, "text": "Berlin, the morning of 30 January 1933.",
             "claims": ["c01"], "assets": ["a01"], "seconds": 45},
            {"id": "b02", "act": 2, "text": "The republic had been fragile for years.",
             "claims": ["c01"], "assets": ["a01"], "seconds": 70, "loop": "q1"},
            {"id": "b03", "act": 3, "text": "A fire in the Reichstag changed the law overnight.",
             "claims": ["c02"], "assets": ["a02"], "seconds": 70, "closes": "q1", "loop": "q2"},
            {"id": "b04", "act": 4, "text": "Then the decrees came, one office at a time.",
             "claims": ["c02", "c03"], "assets": ["a02"], "seconds": 80},
            {"id": "b05", "act": 5, "text": "On 23 March the parliament voted itself away.",
             "claims": ["c03"], "assets": [], "seconds": 75, "closes": "q2"},
        ],
    }


def test_a_reviewed_dossier_is_cut_into_acts_beats_and_shots():
    timeline = script.build_timeline(base_dossier())
    assert timeline["total_seconds"] == 340
    assert [a["act"] for a in timeline["acts"]] == [1, 2, 3, 4, 5]
    assert timeline["stats"]["beats"] == 5
    assert timeline["stats"]["shots"] >= 5
    assert timeline["stats"]["loops_closed"] == timeline["stats"]["loops_opened"] == 2


def test_timeline_is_contiguous_and_tied_to_the_dossier():
    dossier = base_dossier()
    timeline = script.build_timeline(dossier)
    beats = timeline["beats"]
    assert beats[0]["start"] == 0
    for previous, following in zip(beats, beats[1:]):
        assert following["start"] == previous["end"]
    assert timeline["dossier_fingerprint"] == evidence.dossier_fingerprint(dossier)


def test_narration_duration_comes_from_the_series_pace():
    assert script.speak_seconds(" ".join(["word"] * 150)) == 60.0
    assert script.words("one two three") == 3
    # an explicit seconds value wins, so a reviewed cut can be locked
    dossier = base_dossier()
    dossier["script"][0]["seconds"] = 12
    assert script.build_timeline(dossier)["beats"][0]["seconds"] == 12.0


def test_shots_are_readable_and_alternate_the_push():
    beat = {"seconds": 13.5, "assets": ["a01", "a02"]}
    shots = script.plan_shots(beat, {"a01": {"type": "photo"}, "a02": {"type": "document"}})
    assert len(shots) == 3
    assert [s["seconds"] for s in shots] == [4.5, 4.5, 4.5]
    assert [s["push"] for s in shots[:2]] == ["in", "out"]
    assert shots[1]["kind"] == "document-push"
    assert shots[1]["accent"] == "stamp"


def test_no_shot_is_shorter_than_two_seconds():
    shots = script.plan_shots({"seconds": 9.0, "assets": []}, {}, push_start="out")
    assert len(shots) == 2
    assert min(s["seconds"] for s in shots) >= script.MIN_SHOT_SECONDS
    assert shots[0]["kind"] == "card"
    # a single short beat is never chopped below the readable minimum
    assert len(script.plan_shots({"seconds": 3.0, "assets": []}, {})) == 1


def test_a_beat_without_a_claim_never_even_reaches_the_cut():
    dossier = base_dossier()
    dossier["script"][2]["claims"] = []
    # the dossier gate fires first — two independent layers refuse it
    with pytest.raises(evidence.DossierRejected, match="E_SCRIPT_LINE_UNLINKED"):
        script.build_timeline(dossier)


def test_the_cut_keeps_its_own_claim_check(monkeypatch):
    dossier = base_dossier()
    dossier["script"][2]["claims"] = []
    monkeypatch.setattr(
        script.evidence, "assert_renderable",
        lambda d: {"errors": [], "warnings": [], "stats": {"fingerprint": "stub"}},
    )
    with pytest.raises(script.ScriptRejected, match="E_BEAT_NO_CLAIM"):
        script.build_timeline(dossier)


def test_an_unknown_act_is_refused():
    dossier = base_dossier()
    dossier["script"][2]["act"] = 9
    with pytest.raises(script.ScriptRejected, match="E_BEAT_ACT"):
        script.build_timeline(dossier)


def test_missing_acts_are_refused():
    dossier = base_dossier()
    dossier["script"] = [b for b in dossier["script"] if b["act"] != 4]
    with pytest.raises(script.ScriptRejected, match="E_ACTS_MISSING"):
        script.build_timeline(dossier)


def test_the_episode_must_open_on_the_cold_open():
    dossier = base_dossier()
    dossier["script"][0]["act"] = 2
    with pytest.raises(script.ScriptRejected, match="E_COLD_OPEN"):
        script.build_timeline(dossier)


def test_a_loop_left_open_is_refused():
    dossier = base_dossier()
    dossier["script"][4]["closes"] = None
    with pytest.raises(script.ScriptRejected, match="E_LOOP_UNCLOSED"):
        script.build_timeline(dossier)


def test_closing_a_loop_that_was_never_opened_is_refused():
    dossier = base_dossier()
    dossier["script"][4]["closes"] = "q9"
    with pytest.raises(script.ScriptRejected, match="E_LOOP_UNKNOWN"):
        script.build_timeline(dossier)


def test_a_beat_longer_than_140_words_is_refused():
    dossier = base_dossier()
    dossier["script"][1]["text"] = " ".join(["The record shows it."] * 40)
    with pytest.raises(script.ScriptRejected, match="E_BEAT_TOO_LONG"):
        script.build_timeline(dossier)


def test_a_too_short_episode_is_refused():
    dossier = base_dossier()
    for beat in dossier["script"]:
        beat["seconds"] = 5
    with pytest.raises(script.ScriptRejected, match="E_RUNTIME_SHORT"):
        script.build_timeline(dossier)


def test_a_draft_dossier_never_reaches_the_cut():
    draft = evidence.new_dossier("x-topic", "T", "1933")
    with pytest.raises(evidence.DossierRejected):
        script.build_timeline(draft)


def test_long_sentences_and_a_long_cold_open_are_warnings_not_refusals():
    dossier = base_dossier()
    dossier["script"][1]["text"] = " ".join(["word"] * 21) + "."
    dossier["script"][0]["seconds"] = 50
    timeline = script.build_timeline(dossier)
    codes = " ".join(timeline["warnings"])
    assert "W_SENTENCE_LONG" in codes
    assert "W_COLD_OPEN_LONG" in codes


def test_cli_builds_a_timeline_file_and_refuses_a_draft(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    dossier_path = tmp_path / "dossier.json"
    dossier_path.write_text(json.dumps(base_dossier()), encoding="utf-8")
    assert script.main(["--build", str(dossier_path)]) == 0
    written = tmp_path / "state" / "doc_topics" / "hitler-1933" / "timeline.json"
    assert written.exists()
    out = capsys.readouterr().out
    assert "5 beats" in out and "act 1 cold-open" in out

    draft_path = tmp_path / "draft.json"
    draft_path.write_text(json.dumps(evidence.new_dossier("y-topic", "T", "1933")), encoding="utf-8")
    assert script.main(["--build", str(draft_path)]) == 1
