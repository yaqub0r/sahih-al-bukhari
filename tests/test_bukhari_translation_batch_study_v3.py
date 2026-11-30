"""Verify worker-visible categories and limits against unchanged stage validators."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bukhari_translation_batch_study_v3 as study


workflow = study.run.workflow
contract = study.output_contract.contract


class OutputContractTests(unittest.TestCase):
    def test_all_stages_expose_closed_keys_required_text_and_output_cap(self):
        for stage in workflow.STAGES:
            with self.subTest(stage=stage):
                info = contract(stage)
                self.assertEqual(info["maxOutputBytes"], study.run.MAX_OUTPUT)
                self.assertIn("exactly the specified keys", info["format"])
                self.assertIn("nonempty", info["format"])
                self.assertTrue(info["rules"])

    def test_formula_rules_select_literal_strings_within_each_matching_unit_row(self):
        for stage in ("blind", "adjudication"):
            rules = contract(stage)["rules"]
            with self.subTest(stage=stage):
                self.assertIn("formulaLiterals row by unitId", rules)
                self.assertIn("one selector per string", rules)
                self.assertIn("row's literals array", rules)
                self.assertIn("Return [] if that array is empty", rules)

    def test_comparison_wire_exposes_one_finding_enum_and_preserves_aligned_reference(self):
        runner = study.BatchRun.__new__(study.BatchRun)
        runner.packet = {"units": [{"id": "fixture", "arabic": "abc", "formulaSpans": []}]}
        runner.profile = {"methods": {"comparison": study.v1.trial.METHOD}}
        reference = {"text": "registered fixture witness"}
        runner.reference = reference
        extra = {"referenceLocationByUnit": {"fixture": "fixture-block"}}
        runner.adopter = SimpleNamespace(inputs=lambda *_: extra, source_policy={"spans": []})
        body = runner.envelope("comparison", {"blind": {"units": []}})
        self.assertNotIn("checks", body)
        self.assertEqual(body["outputContract"]["findingCategories"], list(workflow.CHECKS))
        self.assertEqual(body["reference"], reference)
        self.assertEqual(body["adopter"], extra)

    def test_comparison_enum_matches_admission_and_excludes_statuses_and_audit_checks(self):
        for stage in ("critique", "comparison"):
            self.assertEqual(contract(stage)["findingCategories"], list(workflow.CHECKS))
        self.assertNotIn("reference_omission", contract("comparison")["findingCategories"])
        self.assertNotIn("source_alignment", contract("comparison")["findingCategories"])
        row = {"id": "comparison-test", "unitId": "fixture", "category": "omissions",
               "detail": "Synthetic witness lacks the clause.", "start": 0, "end": 3}
        packet = {"units": [{"id": "fixture", "arabic": "abc"}]}
        previous = {"critique": {"findings": []}}
        coverage = {"unitId": "fixture", "start": 0, "end": 3, "referenceLocation": None,
                    "status": "reference-omits", "findingIds": ["comparison-test"]}
        value = {"coverage": [coverage], "findings": [row]}
        workflow.validate_output("comparison", value, packet, {}, previous)
        for bad in ("reference_omission", "source_alignment"):
            with self.subTest(category=bad), self.assertRaisesRegex(workflow.WorkflowError, "invalid finding scope"):
                workflow.validate_output("comparison", {**value, "findings": [{**row, "category": bad}]}, packet, {}, previous)
        with self.assertRaisesRegex(workflow.WorkflowError, "unbound comparison finding"):
            wrong = {**value, "coverage": [{**coverage, "findingIds": ["invented"]}]}
            workflow.validate_output("comparison", wrong, packet, {}, previous)
        with self.assertRaisesRegex(workflow.WorkflowError, "unexpected or missing fields"):
            workflow.validate_output("comparison", {**value, "checks": []}, packet, {}, previous)

    def test_reference_and_adopter_information_remains_excluded_from_blind_stages(self):
        runner = study.BatchRun.__new__(study.BatchRun)
        runner.packet = {"units": [{"id": "fixture", "arabic": "abc", "formulaSpans": []}]}
        runner.profile = {"methods": {stage: study.v1.trial.METHOD for stage in ("blind", "critique")}}
        runner.reference = {"text": "restricted synthetic witness"}
        runner.adopter = SimpleNamespace(inputs=lambda *_: {"private": "closed"}, source_policy={"spans": []})
        prior = {"blind": {"units": []}, "comparison": {"private": "closed"}}
        for stage, expected in (("blind", {}), ("critique", {"blind": {"units": []}})):
            with self.subTest(stage=stage):
                packet = runner.envelope(stage, prior)
                self.assertEqual(packet["outputContract"], contract(stage))
                self.assertEqual(packet["prior"], expected)
                self.assertNotIn("reference", packet)
                self.assertNotIn("adopter", packet)

    def test_adopter_exposes_exact_reference_map_and_narrow_witness_evidence_rules(self):
        adapter = study.Batch.__new__(study.Batch)
        adapter.locations = {"fixture-one": "block-one", "fixture-two": "block-two"}
        with patch.object(study.v2.Batch, "inputs", return_value={"rules": "fixture"}):
            exposed = adapter.inputs("comparison", {})
            self.assertEqual(exposed["referenceLocationByUnit"], adapter.locations)
            self.assertIn("status retrieved", adapter.inputs("witness", {})["rules"])
            self.assertIn("requires that citation", adapter.inputs("witness", {})["rules"])
            self.assertIn("Arabic evidence alone", adapter.inputs("witness", {})["rules"])
            self.assertIn("genuinely needs corroboration", adapter.inputs("witness", {})["rules"])
            self.assertIn("reviewedNames", adapter.inputs("names", {})["rules"])
            self.assertIn("exact source unit order", adapter.inputs("audit", {})["rules"])
