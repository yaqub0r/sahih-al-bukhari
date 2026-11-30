"""Check exact input envelope and byte boundaries with synthetic records."""

import base64
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import translation_run_input_capacity_v1 as capacity


v1 = capacity.v1
METHOD = {"provider": "fixture", "model": "fixture-model", "reasoning": "low"}


class CapacityTests(unittest.TestCase):
    def test_preserves_existing_envelope_and_exact_task_instructions(self):
        stage = "critique"
        packet = {"runId": "fixture-id", "units": [{"id": "test", "arabic": "أب", "formulaSpans": []}]}
        profile = {"methods": {stage: METHOD}, "policyFiles": {capacity.POLICY: "unused"}}
        prior = {"blind": {"units": []}, "comparison": {"private": "witness"}}
        extra = {"any": "value"}
        runner = capacity.Run.__new__(capacity.Run)
        runner.path, runner.packet, runner.profile, runner.reference = Path("fixture"), packet, profile, None
        runner.adopter = SimpleNamespace(inputs=lambda *_: extra)
        current = v1.input_and_task(runner.path, packet, profile, prior, stage, 1, None, extra)
        expanded = runner.planned(stage, 1, prior)
        self.assertEqual(current[:2], expanded[:2])
        self.assertEqual(current[2], expanded[2].replace("translation_run_input_capacity_v1.py", "translation_run_v1.py"))
        self.assertEqual(current[3], expanded[3])
        self.assertNotIn("reference", expanded[1])
        self.assertNotIn("adopter", expanded[1])
        runner.profile["policyFiles"].clear()
        with self.assertRaisesRegex(v1.InputError, "capacity pin required"):
            runner.planned(stage, 1, prior)

    def test_input_limit_counts_complete_marked_utf8(self):
        raw = v1.encoded({"fixture": "مُرَاجَعَة🙂" * 15_000})
        exposed = v1.marker(raw)
        bytes_used = len(exposed.encode("utf-8"))
        self.assertGreater(bytes_used, len(exposed))
        with patch.object(capacity, "MAX_INPUT", bytes_used):
            self.assertEqual(capacity.check_input(raw), exposed)
        with patch.object(capacity, "MAX_INPUT", bytes_used - 1), self.assertRaisesRegex(v1.InputError, "expanded byte cap"):
            capacity.check_input(raw)

    def test_saves_unchanged_output_manifest_and_rejects_drift_or_excess(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / ".runtime" / "fixture"
            job = directory / "attempts" / "blind-01"
            job.mkdir(parents=True)
            raw = v1.encoded({"fixture": "🙂"})
            (job / "input.json").write_bytes(raw)
            sha = v1.host.digest(raw)
            output = v1.encoded({"response": "Ä🙂"})
            data = base64.b64encode(output).decode("ascii")
            with patch.object(v1, "ROOT", root), patch.object(v1, "MAX_OUTPUT", len(output)):
                self.assertEqual(capacity.worker_command(directory, "blind", 1, sha, "read"), v1.marker(raw))
                self.assertEqual(v1.host.parse(capacity.worker_command(directory, "blind", 1, sha, "commit", data)),
                                 {"stage": "blind", "inputSha256": sha, "outputSha256": v1.host.digest(output)})
                with self.assertRaisesRegex(v1.InputError, "stage input drift"):
                    capacity.worker_command(directory, "blind", 1, "0" * 64, "read")
                with self.assertRaisesRegex(v1.InputError, "bounded"):
                    capacity.worker_command(directory, "blind", 1, sha, "commit", data + "AAAA")
                self.assertEqual((job / "output.json").read_bytes(), output)
