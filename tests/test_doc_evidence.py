"""The evidence gate: a history video cannot exist without checkable sources."""
import json

import pytest

import doc_evidence as doc


def ready_dossier(**overrides):
    dossier = {
        "schema_version": 1,
        "status": "ready",
        "topic": {
            "slug": "hitler-1933",
            "title": "How Hitler Took Power in 11 Months",
            "thesis": "A democratic republic dismantled itself from the inside.",
            "period": "1933-1934",
            "language": "en",
            "format": "longform-16x9",
            "target_minutes": 12,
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
             "confidence": "high", "sources": ["https://www.ushmm.org/learn/timeline-of-events/y"]},
        ],
        "assets": [
            {"id": "a01", "type": "photo", "license": "public-domain",
             "attribution": "Bundesarchiv, Bild 183-x", "source_url": "https://www.bundesarchiv.de/x",
             "usable_on_youtube": True},
        ],
        "script": [
            {"id": "s01", "act": 1, "text": "Berlin, January 1933.", "claims": ["c01"], "assets": ["a01"]},
            {"id": "s02", "act": 2, "text": "The decree changed everything.", "claims": ["c02"], "assets": []},
        ],
    }
    dossier.update(overrides)
    return dossier


def codes(report):
    return " ".join(report["errors"])


def test_a_complete_dossier_passes_the_gate():
    report = doc.audit_dossier(ready_dossier())
    assert report["errors"] == [], report["errors"]
    assert report["stats"]["claims"] == 2
    assert report["stats"]["claims_with_tier1"] == 2
    doc.assert_renderable(ready_dossier())  # must not raise


def test_a_draft_scaffold_is_never_renderable():
    draft = doc.new_dossier("hitler-1933", "T", "1933")
    report = doc.audit_dossier(draft)
    assert "E_STATUS" in codes(report)
    assert "E_CLAIMS" in codes(report)
    with pytest.raises(doc.DossierRejected):
        doc.assert_renderable(draft)


def test_a_claim_without_a_source_is_refused():
    dossier = ready_dossier()
    dossier["claims"][0]["sources"] = []
    assert "E_CLAIM_NO_SOURCE" in codes(doc.audit_dossier(dossier))


def test_one_institutional_source_is_enough_but_a_blog_is_not():
    one_tier1 = ready_dossier()
    assert doc.audit_dossier(one_tier1)["errors"] == []

    weak = ready_dossier()
    weak["claims"][0]["sources"] = ["https://someblog.example.com/post"]
    assert "E_CLAIM_WEAK_SOURCES" in codes(doc.audit_dossier(weak))

    two_academic = ready_dossier()
    two_academic["claims"][0]["sources"] = [
        "https://history.yale.edu/a", "https://www.cambridge.org/b"]
    # the claim itself is now acceptable; only the editorial tier-1 quota complains
    assert "E_CLAIM_WEAK_SOURCES" not in codes(doc.audit_dossier(two_academic))


def test_fewer_than_two_institutional_claims_is_refused():
    dossier = ready_dossier()
    dossier["claims"][1]["sources"] = ["https://history.yale.edu/a", "https://www.cambridge.org/b"]
    assert "E_ETHICS_TIER1" in codes(doc.audit_dossier(dossier))


def test_a_quote_needs_an_institutional_source():
    dossier = ready_dossier()
    dossier["claims"][0]["sources"] = ["https://history.yale.edu/a", "https://www.cambridge.org/b"]
    dossier["claims"][0]["quote"] = "We are not a party of the state."
    assert "E_CLAIM_QUOTE" in codes(doc.audit_dossier(dossier))


def test_an_asset_without_a_licence_or_attribution_is_refused():
    dossier = ready_dossier()
    dossier["assets"][0]["license"] = "found-on-google"
    dossier["assets"][0]["attribution"] = ""
    report = codes(doc.audit_dossier(dossier))
    assert "E_ASSET_LICENSE" in report
    assert "E_ASSET_ATTRIBUTION" in report


def test_an_asset_not_cleared_for_monetisation_is_refused():
    dossier = ready_dossier()
    dossier["assets"][0]["usable_on_youtube"] = False
    assert "E_ASSET_NOT_USABLE" in codes(doc.audit_dossier(dossier))


def test_a_script_line_without_a_claim_is_refused():
    dossier = ready_dossier()
    dossier["script"].append({"id": "s03", "act": 3, "text": "And that is why…", "claims": []})
    assert "E_SCRIPT_LINE_UNLINKED" in codes(doc.audit_dossier(dossier))


def test_a_script_line_citing_an_unknown_claim_or_asset_is_refused():
    dossier = ready_dossier()
    dossier["script"].append(
        {"id": "s03", "act": 3, "text": "…", "claims": ["c99"], "assets": ["a99"]})
    report = codes(doc.audit_dossier(dossier))
    assert "E_SCRIPT_LINE_UNKNOWN_CLAIM" in report
    assert "E_SCRIPT_LINE_UNKNOWN_ASSET" in report


def test_the_ethics_sign_off_is_mandatory():
    dossier = ready_dossier()
    dossier["ethics"]["denial_checked"] = False
    dossier["ethics"]["reviewed_by"] = ""
    report = codes(doc.audit_dossier(dossier))
    assert "E_ETHICS_DENIAL" in report
    assert "E_ETHICS_REVIEW" in report


def test_only_english_narration_is_accepted():
    dossier = ready_dossier()
    dossier["topic"]["language"] = "ar"
    assert "E_TOPIC" in codes(doc.audit_dossier(dossier))


def test_duplicate_ids_are_refused():
    dossier = ready_dossier()
    dossier["claims"].append(dict(dossier["claims"][0]))
    dossier["assets"].append(dict(dossier["assets"][0]))
    report = codes(doc.audit_dossier(dossier))
    assert "E_CLAIM_ID_DUP" in report
    assert "E_ASSET_ID_DUP" in report


def test_unused_claims_and_assets_are_only_warnings():
    dossier = ready_dossier()
    dossier["claims"].append({"id": "c03", "text": "Unused but sourced claim here.",
                              "confidence": "medium",
                              "sources": ["https://www.iwm.org.uk/z"]})
    report = doc.audit_dossier(dossier)
    assert report["errors"] == []
    assert any("W_UNUSED_CLAIM: c03" in w for w in report["warnings"])


def test_the_fingerprint_changes_when_the_dossier_changes():
    first = doc.dossier_fingerprint(ready_dossier())
    changed = ready_dossier()
    changed["claims"][0]["text"] += " "
    assert doc.dossier_fingerprint(changed) != first


def test_cli_init_creates_a_draft_and_check_rejects_it(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert doc.main(["--init", "test-topic", "--title", "T", "--period", "1900"]) == 0
    path = tmp_path / "state" / "doc_topics" / "test-topic" / "dossier.json"
    assert path.exists()
    assert json.loads(path.read_text())["status"] == "draft"
    assert doc.main(["--check", str(path)]) == 1
    # --init refuses to clobber an existing dossier
    assert doc.main(["--init", "test-topic", "--title", "T"]) == 2


def test_cli_check_passes_for_a_ready_dossier(tmp_path):
    path = tmp_path / "dossier.json"
    path.write_text(json.dumps(ready_dossier()), encoding="utf-8")
    assert doc.main(["--check", str(path)]) == 0
    assert doc.main(["--report", str(path)]) == 0


def test_source_tiers_are_graded_by_domain():
    assert doc.source_tier("https://encyclopedia.ushmm.org/x") == "tier1"
    assert doc.source_tier("https://www.bundesarchiv.de/x") == "tier1"
    assert doc.source_tier("https://history.yale.edu/x") == "tier2"
    assert doc.source_tier("https://medium.com/x") == "tier3"
