"""Verify exact adjudication prerequisites and structured hold behavior."""

from contextlib import redirect_stderr
from copy import deepcopy
from io import StringIO
from pathlib import Path
from unittest.mock import patch
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bukhari_translation_batch_study_v4 as study


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.source = [{"id": "fixture-report", "arabic": "زيد [123]"},
                       {"id": "fixture-other", "arabic": "مادة"}]
        self.anchors = [{"unitId": "fixture-report", "start": 0, "end": 3,
                         "nameId": "fixture-name", "arabic": "زيد", "english": "the reporter"}]
        self.ledger = {"version": 2, "identities": [{
            "id": "fixture-name",
            "renderings": [{"arabic": "زيد", "english": "the reporter"}],
        }]}
        self.annotations = [{"unitId": "fixture-report", "literal": "[123]"}]
        self.translations = [{"id": "fixture-report", "english": "So the reporter answered."},
                             {"id": "fixture-other", "english": "The index lists [123]."}]

    def handoff(self, translations):
        return study.require_handoff(self.source, translations, self.ledger, self.anchors, self.annotations)

    def test_exact_registered_case_and_same_unit_are_required(self):
        original = deepcopy(self.translations)
        self.handoff(self.translations)
        self.assertEqual(self.translations, original)
        bad = [{"id": "fixture-report", "english": "The reporter answered."},
               {"id": "fixture-other", "english": "I met the reporter."}]
        with self.assertRaisesRegex(study.run.InputError, "reviewed name pair differs"):
            self.handoff(bad)
        self.assertEqual(bad[0]["english"], "The reporter answered.")

    def test_exact_residue_holds_only_the_annotated_adjudicated_unit(self):
        value = {"units": deepcopy(self.translations), "decisions": []}
        value["units"][0]["english"] += " [123]"
        adapter = study.Batch.__new__(study.Batch)
        adapter.source_units, adapter.name_ledger, adapter.name_anchors = self.source, self.ledger, self.anchors
        adapter.source_policy = {"spans": self.annotations}
        original = deepcopy(value)
        self.assertIs(adapter.output("blind", value, {}), value)
        with self.assertRaisesRegex(study.run.InputError, "nonlinguistic source residue in fixture-report"):
            adapter.output("adjudication", value, {})
        self.assertEqual(value, original)
        value["units"] = self.translations
        self.assertIs(adapter.output("adjudication", value, {}), value)
        self.assertIn("[123]", value["units"][1]["english"])

    def test_adjudication_rule_and_residue_clarification_apply_at_expected_stages(self):
        adapter = study.Batch.__new__(study.Batch)
        adapter.source_policy = {"spans": self.annotations}
        inherited = {"rules": "Existing rules."}
        with patch.object(study.v3.Batch, "inputs", return_value=inherited):
            for stage in ("blind", "critique", "witness", "names"):
                self.assertIs(adapter.inputs(stage, {}), inherited)
            for stage in ("comparison", "adjudication", "audit"):
                self.assertIn("final adjudicated English", adapter.inputs(stage, {})["rules"])
            self.assertIn("case-sensitively", adapter.inputs("adjudication", {})["rules"])
            self.assertIn("substantive witness variance", adapter.inputs("comparison", {})["rules"])
            adapter.source_policy = {"spans": []}
            self.assertIs(adapter.inputs("comparison", {}), inherited)
            self.assertNotIn(study.RESIDUE_RULE, adapter.inputs("adjudication", {})["rules"])

    def test_cli_reports_genuine_hold_without_secondary_exception(self):
        stderr = StringIO()
        with patch.object(study.v1, "study_directory", return_value=Path("fixture")), patch.object(
            study.v3, "BatchRun", side_effect=study.run.InputError("fixture handoff hold")
        ), redirect_stderr(stderr):
            result = study.main(["next", "--run", "fixture"])
        self.assertEqual(result, 2)
        self.assertEqual(study.v1.host.parse(stderr.getvalue()), {
            "action": "hold", "kind": "batch-study-adjudication-handoff", "reason": "fixture handoff hold",
        })
