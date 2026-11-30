import datetime as dt
import unittest

from blockville_social_policy import assert_unique_miniature, expected_cap, initial_history
from seasons_engine_v1 import get_next_season_episode


class BlockvilleSocialPolicyTests(unittest.TestCase):
    def test_ramp_is_three_for_ten_days_then_four_forever(self):
        self.assertEqual(expected_cap(dt.date(2026, 12, 1)), 0)
        self.assertEqual(expected_cap(dt.date(2026, 12, 2)), 3)
        self.assertEqual(expected_cap(dt.date(2026, 12, 11)), 3)
        self.assertEqual(expected_cap(dt.date(2026, 12, 12)), 4)
        self.assertEqual(expected_cap(dt.date(2030, 1, 1)), 4)

    def test_unified_progression_starts_at_s01_ep07(self):
        history = initial_history()
        season, episode = get_next_season_episode(history, mode="short")
        self.assertEqual((season["season_num"], episode["ep_num"]), (1, 7))
        self.assertEqual(episode["ep_slug"], "ep07_word_limit")
        self.assertEqual(len(history["used_ids"]), 6)

    def test_miniature_digest_cannot_cross_episode_boundary(self):
        history = initial_history()
        history["episodes"] = [
            {"episode_id": "ep07_word_limit", "miniature_sha256": "abc123"}
        ]
        # Retrying the same episode with the same cover is valid.
        assert_unique_miniature(history, "ep07_word_limit", "abc123")
        with self.assertRaisesRegex(RuntimeError, "already used"):
            assert_unique_miniature(history, "ep08_time_bank", "abc123")
        assert_unique_miniature(history, "ep08_time_bank", "different")

    def test_policy_declares_exact_three_platform_crosspost(self):
        policy = initial_history()["policy"]
        self.assertEqual(
            policy["platforms"],
            ["youtube_shorts", "facebook_reels", "tiktok"],
        )
        self.assertTrue(policy["same_episode_crossposted"])
        self.assertTrue(policy["unique_miniature_per_episode"])


if __name__ == "__main__":
    unittest.main()
