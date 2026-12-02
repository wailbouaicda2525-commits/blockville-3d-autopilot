"""The duplicate-upload guard: what stays on the channel and what is deleted."""
from datetime import datetime, timezone

import blockville_dedup_youtube as dd

LEDGER = {
    "episodes": [
        {"title": "S1 EP10: Sidewalk Meter Madness: $5/Second", "ep_num": 10, "season_num": 1},
        {"title": "S1 EP11: Mega Mart’s $4,200 Milk Law Crashes Blockville!", "ep_num": 11, "season_num": 1},
    ]
}


def _video(vid, title, when):
    return {"video_id": vid, "title": title, "published_at": when}


def test_episode_key_reads_the_season_and_number():
    assert dd.episode_key("S1 EP11: Mega Mart’s $4,200 Milk Law #Shorts") == "S1EP11"
    assert dd.episode_key("S1 EP07: In Blockville, Your Credit Score") == "S1EP7"
    assert dd.episode_key("S1 EP7: leading zero optional") == "S1EP7"
    assert dd.episode_key("Season 1 trailer") is None


def test_ledger_titles_are_indexed_by_episode():
    titles = dd.ledger_titles(LEDGER)
    assert titles["S1EP11"].startswith("S1 EP11: Mega Mart")
    assert len(titles) == 2


def test_the_ledger_title_is_kept_and_the_other_upload_deleted():
    videos = [
        _video("dup123", "S1 EP11: In Blockville, Every Lira Counts #Shorts", "2026-12-02T12:42:00Z"),
        _video("keep11", "S1 EP11: Mega Mart’s $4,200 Milk Law Crashes Blockville! #Shorts", "2026-12-02T12:42:04Z"),
        _video("ep10a", "S1 EP10: Sidewalk Meter Madness: $5/Second #Shorts", "2026-12-02T07:50:44Z"),
    ]
    keep, delete = dd.plan_duplicates(videos, dd.ledger_titles(LEDGER))
    assert [v["video_id"] for v in keep] == ["ep10a", "keep11"] or [v["video_id"] for v in keep] == ["keep11", "ep10a"]
    assert [v["video_id"] for v in delete] == ["dup123"]
    assert delete[0]["kept"] == "keep11"


def test_without_a_ledger_title_the_earliest_upload_survives():
    videos = [
        _video("b", "S1 EP09: Sunlight Subscription Canceled? #Shorts", "2026-12-01T21:05:00Z"),
        _video("a", "S1 EP09: Sunlight Paywall #Shorts", "2026-12-01T21:00:00Z"),
    ]
    keep, delete = dd.plan_duplicates(videos, {})
    assert keep[0]["video_id"] == "a"
    assert [v["video_id"] for v in delete] == ["b"]


def test_a_clean_channel_deletes_nothing():
    videos = [
        _video("x", "S1 EP11: Mega Mart’s $4,200 Milk Law Crashes Blockville! #Shorts", "2026-12-02T12:42:04Z"),
        _video("y", "S1 EP10: Sidewalk Meter Madness: $5/Second #Shorts", "2026-12-02T07:50:44Z"),
    ]
    keep, delete = dd.plan_duplicates(videos, dd.ledger_titles(LEDGER))
    assert len(keep) == 2 and delete == []


def test_a_clean_channel_reports_no_duplicates(capsys, monkeypatch):
    import json as _json
    from pathlib import Path as _Path

    monkeypatch.setattr(dd, "build_service", lambda: None)
    monkeypatch.setattr(dd, "uploads_playlist_id", lambda service: "UU123")
    monkeypatch.setattr(
        dd,
        "recent_uploads",
        lambda service, playlist_id, limit: [
            _video(
                "x",
                "S1 EP11: Mega Mart’s $4,200 Milk Law Crashes Blockville! #Shorts",
                "2026-12-02T12:42:04Z",
            )
        ],
    )
    ledger = _Path("build/t_dedup_ledger.json")
    ledger.parent.mkdir(exist_ok=True)
    ledger.write_text(_json.dumps(LEDGER))
    assert dd.main(["--ledger", str(ledger)]) == 0
    out = capsys.readouterr().out
    assert "channel is clean" in out
    assert "::notice title=DEDUP summary::0 duplicate(s)" in out


def test_only_filter_targets_one_episode(capsys, monkeypatch):
    import json as _json
    from pathlib import Path as _Path

    monkeypatch.setattr(dd, "build_service", lambda: None)
    monkeypatch.setattr(dd, "uploads_playlist_id", lambda service: "UU123")
    monkeypatch.setattr(
        dd,
        "recent_uploads",
        lambda service, playlist_id, limit: [
            _video("ep2a", "S1 EP02: Gravity HOA Gone Wild #Shorts", "2026-11-28T10:00:00Z"),
            _video("ep2b", "S1 EP02: Blockville Chaos: Gravity HOA Gone Wild! #Shorts", "2026-11-29T10:00:00Z"),
            _video("keep11", "S1 EP11: Mega Mart’s $4,200 Milk Law Crashes Blockville! #Shorts", "2026-12-02T12:42:04Z"),
            _video("dup11", "S1 EP11: In Blockville, Every Lie Makes Your Head Bigger #Shorts", "2026-12-02T12:42:02Z"),
        ],
    )
    ledger = _Path("build/t_dedup_ledger2.json")
    ledger.parent.mkdir(exist_ok=True)
    ledger.write_text(_json.dumps(LEDGER))
    assert dd.main(["--ledger", str(ledger), "--only", "S1EP11"]) == 0
    out = capsys.readouterr().out
    assert "dup11" in out and "ep2b" not in out
    assert "1 duplicate(s) of 1 episodes" in out
