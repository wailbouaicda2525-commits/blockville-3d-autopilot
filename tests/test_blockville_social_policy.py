import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from blockville_miniature_uniqueness import (
    build_visual_fingerprint,
    sha256_file,
    visual_similarity,
)
from blockville_social_policy import assert_unique_miniature, expected_cap, initial_history
from seasons_engine_v1 import get_next_season_episode
from thumbnail_engine_v1 import (
    extract_vertical_reel_cover_9x16,
    generate_blockville_miniature,
    miniature_art_direction,
)


class BlockvilleSocialPolicyTests(unittest.TestCase):
    def _cover(self, path: Path, variant: str) -> dict:
        image = Image.new("RGB", (540, 960), (11, 20, 38))
        draw = ImageDraw.Draw(image)
        if variant == "top":
            draw.rounded_rectangle([55, 75, 485, 430], radius=45, fill=(245, 196, 25))
            draw.rectangle([80, 690, 460, 825], fill=(225, 32, 62))
        elif variant == "top-word-change":
            draw.rounded_rectangle([55, 75, 485, 430], radius=45, fill=(245, 196, 25))
            draw.rectangle([80, 690, 460, 825], fill=(225, 32, 62))
            draw.rectangle([210, 735, 330, 750], fill=(255, 255, 255))
        else:
            draw.ellipse([75, 475, 465, 865], fill=(20, 210, 220))
            draw.polygon([(55, 110), (485, 110), (270, 390)], fill=(170, 45, 235))
        image.save(path, quality=92)
        return build_visual_fingerprint(path)

    def test_ramp_is_three_for_ten_days_then_four_forever(self):
        self.assertEqual(expected_cap(dt.date(2026, 12, 1)), 0)
        self.assertEqual(expected_cap(dt.date(2026, 12, 2)), 3)
        self.assertEqual(expected_cap(dt.date(2026, 12, 11)), 3)
        self.assertEqual(expected_cap(dt.date(2026, 12, 12)), 4)
        self.assertEqual(expected_cap(dt.date(2030, 1, 1)), 4)

    def test_unified_progression_starts_at_next_public_s01_ep05(self):
        history = initial_history()
        season, episode = get_next_season_episode(history, mode="short")
        self.assertEqual((season["season_num"], episode["ep_num"]), (1, 5))
        self.assertEqual(episode["ep_slug"], "ep05_wifi_currency")
        self.assertEqual(len(history["used_ids"]), 4)

    def test_exact_digest_cannot_cross_episode_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cover.jpg"
            fingerprint = self._cover(path, "top")
            digest = sha256_file(path)
            history = initial_history()
            history["episodes"] = [{
                "episode_id": "ep07_word_limit",
                "miniature_sha256": digest,
                "miniature_fingerprint": fingerprint,
            }]
            assert_unique_miniature(
                history, "ep07_word_limit", digest, fingerprint,
                miniature_art_direction({"season_num": 1, "ep_num": 7, "episode_id": "ep07_word_limit"}),
            )
            with self.assertRaisesRegex(RuntimeError, "already used"):
                assert_unique_miniature(
                    history, "ep08_time_bank", digest, fingerprint,
                    miniature_art_direction({"season_num": 1, "ep_num": 8, "episode_id": "ep08_time_bank"}),
                )

    def test_four_owner_repair_covers_are_pairwise_visually_distinct(self):
        manifest_path = Path(__file__).resolve().parents[1] / "state" / "thumbnail_repair" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["public_episode_count"], 4)
        self.assertEqual(manifest["next_episode_id"], "ep05_wifi_currency")
        fingerprints = [row["miniature_fingerprint"] for row in manifest["videos"]]
        self.assertEqual(len(fingerprints), 4)
        for index, left in enumerate(fingerprints):
            for right in fingerprints[index + 1:]:
                self.assertFalse(visual_similarity(left, right)["near_duplicate"])

    def test_wording_only_change_is_blocked_as_visual_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = Path(tmp) / "first.jpg"
            second = Path(tmp) / "second.jpg"
            fp_first = self._cover(first, "top")
            fp_second = self._cover(second, "top-word-change")
            self.assertNotEqual(sha256_file(first), sha256_file(second))
            self.assertTrue(visual_similarity(fp_first, fp_second)["near_duplicate"])
            history = initial_history()
            history["pre_unified_miniatures"] = [{
                "episode_id": "ep02_gravity_tax",
                "miniature_sha256": sha256_file(first),
                "miniature_fingerprint": fp_first,
            }]
            with self.assertRaisesRegex(RuntimeError, "VISUAL DUPLICATE"):
                assert_unique_miniature(
                    history, "ep03_mandatory_tip", sha256_file(second), fp_second,
                    miniature_art_direction({"season_num": 1, "ep_num": 3, "episode_id": "ep03_mandatory_tip"}),
                )

    def test_genuinely_distinct_composition_is_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = Path(tmp) / "first.jpg"
            second = Path(tmp) / "second.jpg"
            fp_first = self._cover(first, "top")
            fp_second = self._cover(second, "different")
            self.assertFalse(visual_similarity(fp_first, fp_second)["near_duplicate"])
            history = initial_history()
            history["episodes"] = [{
                "episode_id": "ep07_word_limit",
                "miniature_sha256": sha256_file(first),
                "miniature_fingerprint": fp_first,
            }]
            result = assert_unique_miniature(
                history, "ep08_time_bank", sha256_file(second), fp_second,
                miniature_art_direction({"season_num": 1, "ep_num": 8, "episode_id": "ep08_time_bank"}),
            )
            self.assertTrue(result["visual_unique"])
            self.assertEqual(result["closest_prior"]["episode_id"], "ep07_word_limit")

    def test_missing_fingerprint_on_corrected_prior_row_fails_closed(self):
        history = initial_history()
        history["episodes"] = [{
            "episode_id": "ep07_word_limit", "miniature_sha256": "abc123"
        }]
        with tempfile.TemporaryDirectory() as tmp:
            candidate = Path(tmp) / "candidate.jpg"
            fingerprint = self._cover(candidate, "different")
            with self.assertRaisesRegex(RuntimeError, "no visual fingerprint"):
                assert_unique_miniature(
                    history, "ep08_time_bank", sha256_file(candidate), fingerprint,
                    miniature_art_direction({"season_num": 1, "ep_num": 8, "episode_id": "ep08_time_bank"}),
                )

    def test_episode_art_direction_changes_layout_motif_palette_and_recipe(self):
        directions = [
            miniature_art_direction({
                "season_num": 1, "ep_num": number, "episode_id": f"ep{number:02d}"
            })
            for number in range(1, 9)
        ]
        self.assertEqual(len({item["recipe"] for item in directions}), len(directions))
        for left, right in zip(directions, directions[1:]):
            self.assertNotEqual(left["layout"], right["layout"])
            self.assertNotEqual(left["primary_rgb"], right["primary_rgb"])

    def test_renderer_makes_distinct_covers_from_identical_clean_shot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = Image.new("RGB", (960, 540), (30, 165, 220))
            draw = ImageDraw.Draw(raw)
            draw.ellipse([330, 55, 630, 355], fill=(244, 185, 105))
            draw.rectangle([385, 350, 575, 535], fill=(220, 35, 45))
            clean = root / "clean.jpg"
            raw.save(clean, quality=95)
            fingerprints = []
            for number in range(1, 29):
                episode = {
                    "season_num": 1,
                    "ep_num": number,
                    "episode_id": f"ep{number:02d}",
                    "miniature_style": "pixar_comic",
                    "brand_pill": "BLOCKVILLE • S1",
                    "world_theme": {"accent_rgb": [255, 224, 27], "stamp_rgb": [239, 35, 50]},
                    "thumb_top": f"RULE {number}",
                    "thumb_bottom": f"${number}99?!",
                    "thumb_stamp": f"S1 • EP {number:02d}",
                }
                wide = root / f"wide-{number}.jpg"
                vertical = root / f"vertical-{number}.jpg"
                generate_blockville_miniature(clean, episode, wide, aspect="9:16")
                extract_vertical_reel_cover_9x16(wide, vertical)
                fingerprints.append(build_visual_fingerprint(vertical))
            for index, left in enumerate(fingerprints):
                for right in fingerprints[index + 1:]:
                    self.assertFalse(visual_similarity(left, right)["near_duplicate"])

    def test_policy_declares_independent_youtube_stream(self):
        # Owner policy 2026-12-01: YouTube runs alone on a random 4-5h cadence,
        # TikTok keeps its own stream and Facebook is disabled.
        policy = initial_history()["policy"]
        self.assertEqual(policy["platforms"], ["youtube_shorts"])
        self.assertFalse(policy["same_episode_crossposted"])
        self.assertIn("4h", policy["cadence"])
        self.assertIn("disabled", policy["facebook"])
        self.assertTrue(policy["unique_miniature_per_episode"])
        self.assertTrue(policy["perceptual_similarity_fail_closed"])
        self.assertTrue(policy["deterministic_episode_art_direction"])


if __name__ == "__main__":
    unittest.main()
