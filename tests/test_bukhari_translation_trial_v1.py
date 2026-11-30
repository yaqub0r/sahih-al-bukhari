from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bukhari_translation_trial_v1 as trial


class TrialPolicyTests(unittest.TestCase):
    def test_invalid_operator_does_not_initialize_runtime(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            trial_root = root / ".runtime" / "trial"
            trial_root.mkdir(parents=True)
            target = trial_root / "fixture"
            with patch.object(trial.run, "ROOT", root), patch.object(trial, "TRIAL_ROOT", trial_root):
                with self.assertRaisesRegex(trial.host.HostError, "invalid host session"):
                    trial.initialize("not-a-session", target)
            self.assertFalse(target.exists())

    def test_invalid_trial_path_does_not_escape_private_root(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            trial_root = root / ".runtime" / "trial"
            trial_root.mkdir(parents=True)
            with patch.object(trial.run, "ROOT", root), patch.object(trial, "TRIAL_ROOT", trial_root):
                with self.assertRaisesRegex(trial.run.InputError, "immediate child"):
                    trial.trial_directory(trial_root / ".." / "outside")
                with self.assertRaisesRegex(trial.run.InputError, "immediate child"):
                    trial.trial_directory(trial_root / "inside" / "nested")
                target = trial_root / "inside"
                target.mkdir()
                link = trial_root / "link"
                try:
                    link.symlink_to(target, target_is_directory=True)
                except OSError:
                    self.skipTest("directory symlinks require host support")
                with self.assertRaisesRegex(trial.run.InputError, "reparse"):
                    trial.trial_directory(link)

    def test_graph_packing_preserves_rows_order_and_other_fields(self):
        node = {"id": "first", "kind": "person", "start": 1, "end": 2, "nameId": None, "status": "fixture", "note": "detail"}
        edge = {"id": "edge", "from": "first", "to": "second", "start": None, "end": None, "mode": "fixture", "note": "edge"}
        graph = {"version": 2, "units": [{"id": "fixture-unit", "nodes": [node, {**node, "id": "second"}],
                                         "edges": [edge], "paths": [{"arbitrary": "value"}]}]}
        expected = trial.run.encoded(graph)
        packed = trial.compact_graph(graph)
        unpacked = {**packed, "units": [{**unit, **{
            kind: [dict(zip(columns, row, strict=True)) for row in unit[kind]]
            for kind, columns in trial.GRAPH_COLUMNS.items()}}
            for unit in packed["units"]]}
        self.assertEqual(trial.run.encoded(unpacked), expected)
        self.assertEqual(trial.run.encoded(graph), expected)
        graph["units"][0]["nodes"][0] = {**node, "unexpected": 1}
        with self.assertRaises(trial.run.workflow.WorkflowError):
            trial.compact_graph(graph)

    def test_retrieved_omission_citation_binds_exact_block_and_finding(self):
        adapter = trial.FridayTrial.__new__(trial.FridayTrial)
        adapter.registry = {"witnessId": "fixture-witness"}
        adapter.sections = [{"id": "unrelated", "start": 0, "end": 4, "text": "Else"},
                            {"id": "relevant", "start": 4, "end": 9, "text": "Exact"},
                            {"id": "another", "start": 9, "end": 13, "text": "More"}]
        unit = trial.UNITS[1]
        comparison = {"findings": [{"unitId": unit, "id": "fixture-omission"}],
                      "coverage": [{"status": "reference-omits", "findingIds": ["fixture-omission"]}]}
        previous = {"comparison": comparison}
        job = adapter.inputs("witness", previous)
        self.assertEqual(job["witnessId"], "fixture-witness")
        self.assertEqual(job["blocks"], [{"unitId": unit, "location": "relevant:4:9", "text": "Exact",
                                         "sha256": trial.host.digest(b"Exact")}])
        good = {"witnessId": job["witnessId"], "status": "retrieved", "location": "relevant:4:9",
                "sha256": trial.host.digest(b"Exact")}
        decision = {"findingId": "fixture-omission", "status": "resolved", "evidence": [good]}
        adapter.validate_witness({"decisions": [decision]}, previous)
        wrong = [{"location": "unrelated:0:4", "sha256": trial.host.digest(b"Else")},
                 {"location": "relevant:4:8"}, {"sha256": "0" * 64},
                 {"witnessId": "unknown"}, {"status": "unavailable"}, {"location": None}, {"sha256": None}]
        mutations = [dict(good, **fields) for fields in wrong]
        for field in ("location", "sha256"):
            mutations.append({key: val for key, val in good.items() if key != field})
        for citation in mutations:
            with self.subTest(citation=citation), self.assertRaisesRegex(trial.run.InputError, "exact supplied block"):
                adapter.validate_witness({"decisions": [{**decision, "evidence": [citation]}]}, previous)
        with self.assertRaisesRegex(trial.run.InputError, "requires its exact supplied witness citation"):
            adapter.validate_witness({"decisions": [{**decision, "evidence": []}]}, previous)
        for status in ("unavailable", "unresolved"):
            adapter.validate_witness({"decisions": [{**decision, "status": status, "evidence": []}]}, previous)

    def test_exact_reviewed_name_coverage_preserves_nested_aliases(self):
        outer = {"unitId": "fixture-unit", "start": 5, "end": 15, "nameId": "fixture-long"}
        inner = {"unitId": "fixture-unit", "start": 8, "end": 15, "nameId": "fixture-short"}
        reviewed = [outer, inner]
        trial.require_name_coverage([inner, outer], reviewed)
        for names in ([], [outer], [outer, inner, inner], [outer, {**inner, "nameId": "different"}]):
            with self.subTest(names=names), self.assertRaisesRegex(trial.run.InputError, "exact reviewed occurrence"):
                trial.require_name_coverage(names, reviewed)


if __name__ == "__main__":
    unittest.main()

