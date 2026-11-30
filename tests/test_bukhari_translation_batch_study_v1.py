"""Check source-only reviewed annotations without exposing witness material."""

from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bukhari_translation_batch_study_v1 as study


class BatchStudyTests(unittest.TestCase):
    def setUp(self):
        self.unit = {"id": "fixture", "arabic": "أب123", "formulaSpans": []}
        self.row = {"unitId": "fixture", "start": 2, "end": 5, "literal": "123",
                    "classification": "nonlinguistic-transcription-residue"}
        self.decision = "a" * 64

    def test_exact_reviewed_span_and_private_evidence_bindings(self):
        exposure = study.reviewed_source_policy([self.row], [self.unit], self.decision)
        self.assertEqual(exposure["decisionSha256"], self.decision)
        self.assertEqual(exposure["spans"], [self.row])
        for candidate in ([{**self.row, "literal": "999"}], [{**self.row, "start": 1}],
                          [{**self.row, "unitId": "absent"}], [self.row, self.row]):
            with self.subTest(candidate=candidate), self.assertRaisesRegex(study.run.InputError, "source policy"):
                study.reviewed_source_policy(candidate, [self.unit], self.decision)

    def test_blind_and_critique_show_source_annotation_without_witness(self):
        runner = study.BatchRun.__new__(study.BatchRun)
        runner.packet = {"units": [self.unit]}
        runner.profile = {"methods": {stage: study.trial.METHOD for stage in ("blind", "critique")}}
        runner.reference = {"text": "restricted synthetic witness"}
        policy = study.reviewed_source_policy([self.row], [self.unit], self.decision)
        runner.adopter = SimpleNamespace(source_policy=policy, inputs=lambda *_: {"private": "section"})
        previous = {"blind": {"units": []}, "comparison": {"forbidden": "witness"}}
        for stage, allowed in (("blind", {}), ("critique", {"blind": {"units": []}})):
            with self.subTest(stage=stage):
                body = runner.envelope(stage, previous)
                self.assertEqual(body["sourcePolicy"], policy)
                self.assertEqual(body["prior"], allowed)
                self.assertNotIn("reference", body)
                self.assertNotIn("adopter", body)
        runner.adopter.source_policy = {**policy, "spans": []}
        self.assertNotIn("sourcePolicy", runner.envelope("blind", {}))

    def test_primary_study_does_not_retry(self):
        runner = study.BatchRun.__new__(study.BatchRun)
        with self.assertRaisesRegex(study.run.InputError, "one attempt"):
            runner.next(retry=True)
