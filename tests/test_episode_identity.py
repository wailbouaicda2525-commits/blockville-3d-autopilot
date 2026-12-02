"""One episode == one publication == one script.

Regression for 2026-12-02: two runs of the 4h-5h window both planned S1 EP11
(runs are serialised, but `actions/checkout` handed the second run the commit of
the ping that queued it) and the only duplicate guard compared `social_slot`,
which is a fresh timestamp per run. Result: two "S1 EP11" videos with different
LLM-written scripts.
"""
import json

import pytest

import blockville_social_policy as policy
import story_director_v1 as director


HISTORY = {
    "season_progress": {"short_season": 1, "short_ep_index": 12},
    "episodes": [
        {"content_key": "2026-12-02:stream-20261202T1150:ep11_grocery_surge",
         "season_num": 1, "ep_num": 11, "social_slot": "stream-20261202T1150",
         "date": "2026-12-02", "completed_at_utc": "2026-12-02T12:42:04+00:00",
         "title": "S1 EP11: Mega Mart’s $4,200 Milk Law Crashes Blockville!"},
    ],
}


def test_published_episode_is_found_by_identity_not_by_slot():
    assert policy.published_episode(HISTORY, 1, 11) is not None
    assert policy.published_episode(HISTORY, 1, 12) is None


def test_a_second_publication_of_the_same_episode_is_refused():
    with pytest.raises(RuntimeError) as err:
        policy.assert_episode_not_published(HISTORY, 1, 11)
    assert "EP11 is already published" in str(err.value)


def test_a_new_episode_passes_the_guard():
    policy.assert_episode_not_published(HISTORY, 1, 12)
    policy.assert_episode_not_published({"episodes": []}, 1, 11)


def test_the_script_of_an_episode_is_generated_once_and_reused(tmp_path, monkeypatch):
    cache = tmp_path / "story_cache.json"
    monkeypatch.setenv(director.STORY_CACHE_ENV, str(cache))
    calls = {"n": 0}

    def fake_groq(slug, premise):
        calls["n"] += 1
        return {"title": f"Script number {calls['n']}", "beats": [{"id": "b01", "text": "hello", "chars": []}]}

    monkeypatch.setattr(director, "_call_groq_story", fake_groq)
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    season = {"season_num": 1, "title": "Blockville Crazy Laws", "genre": "comedy",
              "cast_names": {}, "brand_pill": "BLOCKVILLE • S1",
              "world_theme": {"thumb_sub": "S1"}, "short_playlist_title": "Shorts"}
    slot = lambda ep: {"ep_num": ep, "ep_slug": f"ep{ep}", "premise": "Mega Mart milk",
                       "thumb_top": "T", "thumb_bottom": "B", "thumb_stamp": "S",
                       "playlist_title": "Shorts", "is_finale": False}

    first = director.generate_season_short(season, slot(11))
    second = director.generate_season_short(season, slot(11))

    assert calls["n"] == 1, "the script must be generated once per episode"
    assert first["title"] == second["title"]
    assert json.loads(cache.read_text())[director.episode_cache_key(1, 11)]["title"].endswith("1")


def test_the_cache_keeps_different_episodes_apart(tmp_path, monkeypatch):
    cache = tmp_path / "story_cache.json"
    monkeypatch.setenv(director.STORY_CACHE_ENV, str(cache))
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    seq = iter([{"title": "One", "beats": [{"id": "b01", "text": "a", "chars": []}]},
                {"title": "Two", "beats": [{"id": "b01", "text": "b", "chars": []}]}])
    monkeypatch.setattr(director, "_call_groq_story", lambda slug, premise: next(seq))

    season = {"season_num": 1, "title": "T", "genre": "g", "cast_names": {}, "brand_pill": "B",
              "world_theme": {"thumb_sub": "S1"}, "short_playlist_title": "Shorts"}
    def slot(ep):
        return {"ep_num": ep, "ep_slug": f"e{ep}", "premise": "p", "thumb_top": "T",
                "thumb_bottom": "B", "thumb_stamp": "S", "playlist_title": "Shorts", "is_finale": False}

    assert "One" in director.generate_season_short(season, slot(11))["title"]
    assert "Two" in director.generate_season_short(season, slot(12))["title"]


def test_the_tiktok_stream_uses_the_same_episode_guard():
    import blockville_tiktok_stream as stream

    source = open(stream.__file__, encoding="utf-8").read()
    assert "assert_episode_not_published(history, season[\"season_num\"], slot[\"ep_num\"])" in source


def test_a_partial_row_does_not_block_the_retry():
    history = {
        "episodes": [
            {"season_num": 1, "ep_num": 12, "status": "partial",
             "content_key": "2026-12-02:stream-x:ep12", "created_at_utc": "2026-12-02T16:00:00+00:00"}
        ]
    }
    assert policy.published_episode(history, 1, 12) is None
    policy.assert_episode_not_published(history, 1, 12)  # must not raise


def test_a_sent_row_blocks_even_without_a_timestamp():
    history = {"episodes": [{"season_num": 1, "ep_num": 12, "status": "sent"}]}
    with pytest.raises(RuntimeError):
        policy.assert_episode_not_published(history, 1, 12)
