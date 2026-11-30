"""Test alternative partition binding without changing v4 stage behavior."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bukhari_translation_batch_fallback_v4 as fallback


class FallbackTests(unittest.TestCase):
    def setUp(self):
        self.singletons = [["title", "heading", report] for report in ("one", "two", "three")]
        self.whole = ["title", "heading", "one", "two", "three"]
        self.caps = {"inputBytes": 400, "outputBytes": 120}
        self.batches = [
            {"ownedUnitIds": ["one", "two"], "contextUnitIds": ["title", "heading"],
             "unitIds": ["title", "heading", "one", "two"], "inputBytes": 295, "outputBytes": 35},
            {"ownedUnitIds": ["three"], "contextUnitIds": ["title", "heading"],
             "unitIds": ["title", "heading", "three"], "inputBytes": 199, "outputBytes": 27},
        ]

    def validate(self, batches):
        return fallback.validate_partition(self.singletons, self.whole, batches, self.caps)

    def test_keeps_partition_order_and_reviewed_context(self):
        self.validate(self.batches)
        duplicated = deepcopy(self.batches)
        duplicated[0]["ownedUnitIds"][1] = "one"
        with self.assertRaisesRegex(fallback.run.InputError, "distinct owned groups"):
            self.validate(duplicated)
        omitted_context = deepcopy(self.batches)
        omitted_context[0]["unitIds"].remove("title")
        omitted_context[0]["contextUnitIds"].remove("title")
        with self.assertRaisesRegex(fallback.run.InputError, "complete governing context"):
            self.validate(omitted_context)

    def test_enforces_sealed_caps_and_batch_index(self):
        excess = deepcopy(self.batches)
        excess[0]["inputBytes"] = 401
        with self.assertRaisesRegex(fallback.run.InputError, "byte limits"):
            self.validate(excess)
        self.assertEqual(fallback.read_batch({"batches": self.batches}, 2), self.batches[1]["unitIds"])
        for bad in (0, 3, True):
            with self.assertRaisesRegex(fallback.run.InputError, "unknown fallback batch selector"):
                fallback.read_batch({"batches": self.batches}, bad)

    def test_uses_identical_semantic_stage_methods(self):
        self.assertIs(fallback.Batch.inputs, fallback.v4.Batch.inputs)
        self.assertIs(fallback.Batch.output, fallback.v4.Batch.output)
