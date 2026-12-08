"""Synthetic-only checks for the book's Sabiqah viewing declaration."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_sabiqah_view import PROFILE, verify_identity


class ViewingProfileTests(unittest.TestCase):
    def setUp(self):
        self.profile = json.loads(PROFILE.read_bytes())
        self.manifest = json.loads((ROOT / "examples/book-view/manifest.json").read_bytes())

    def test_example_matches_the_selected_view(self):
        verify_identity(self.profile, self.manifest)

    def test_foreign_owner_unknown_version_and_local_projection_fail(self):
        for key, value in (("book", "unrelated"), ("view", "foreign"),
                           ("formatVersion", "99.0.0"), ("origin", "consumer-projection")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_identity(self.profile, {**self.manifest, key: value})
        foreign = copy.deepcopy(self.manifest)
        foreign["source"]["repository"] = "other/book"
        with self.assertRaises(ValueError):
            verify_identity(self.profile, foreign)
