"""Verify ordered, atomic ownership and transitive context with synthetic units."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import translation_batch_plan_v1 as planner


def unit(uid, *context):
    return {"id": uid, "contextIds": list(context)}


class PlannerTests(unittest.TestCase):
    def setUp(self):
        self.source = {"units": [unit("title"), unit("intro", "title"), unit("heading", "title"),
                                 unit("first", "heading"), unit("first-comment", "first"), unit("second", "heading")]}
        self.groups = [(["first", "first-comment"], ["intro"]), (["second"], [])]

    @staticmethod
    def measure(scope):
        return len(scope) * 100, len(scope) * 10

    def test_closes_transitive_and_reviewed_context_but_preserves_unique_ownership(self):
        batches = planner.plan(self.source, self.groups, self.measure, max_input=500, max_output=60)
        self.assertEqual([r["unitIds"] for r in batches],
                         [["title", "intro", "heading", "first", "first-comment"], ["title", "heading", "second"]])
        self.assertEqual([r["ownedUnitIds"] for r in batches], [["first", "first-comment"], ["second"]])
        self.assertEqual([r["contextUnitIds"] for r in batches], [["title", "intro", "heading"], ["title", "heading"]])
        combined = planner.plan(self.source, self.groups, self.measure, max_input=650, max_output=60)
        self.assertEqual(len(combined), 1)
        self.assertEqual(combined[0]["ownedUnitIds"], ["first", "first-comment", "second"])

    def test_limits_never_split_atomic_group(self):
        with self.assertRaisesRegex(planner.run.InputError, "group 1 exceeds"):
            planner.plan(self.source, self.groups, self.measure, max_input=500, max_output=49)
        bounded = planner.plan(self.source, self.groups, self.measure, max_input=650, max_output=60, max_groups=1)
        self.assertEqual(len(bounded), 2)

    def test_rejects_unknown_context_and_duplicate_or_out_of_order_ownership(self):
        for groups, reason in (([(["first"], ["absent"])], "unknown governing context"),
                               ([(["first"], []), (["first"], [])], "owned groups"),
                               ([(["second"], []), (["first"], [])], "owned groups")):
            with self.subTest(groups=groups), self.assertRaisesRegex(planner.run.InputError, reason):
                planner.plan(self.source, groups, self.measure, max_input=1000, max_output=1000)
