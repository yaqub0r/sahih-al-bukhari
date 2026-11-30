"""Exercise the audit-only clarification and the unchanged admission guard."""

from pathlib import Path
from unittest.mock import patch
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bukhari_translation_batch_study_v2 as recovery


workflow = recovery.run.workflow


class AuditRecoveryTests(unittest.TestCase):
    def test_explicit_inventory_includes_only_unresolved_adjudication_in_order(self):
        previous = {
            "critique": {"findings": [{"id": "fixture-a", "unitId": "unit-1"},
                                      {"id": "fixture-b", "unitId": "unit-2"}]},
            "comparison": {"findings": [{"id": "fixture-c", "unitId": "unit-1"}]},
            "adjudication": {"decisions": [{"findingId": "fixture-a", "disposition": "unresolved"},
                                           {"findingId": "fixture-b", "disposition": "retained"},
                                           {"findingId": "fixture-c", "disposition": "unresolved"}]},
        }
        adapter = recovery.Batch.__new__(recovery.Batch)
        legacy = {"rules": "independent fixture checks", "graph": {"units": []}}
        with patch.object(recovery.v1.Batch, "inputs", return_value=legacy):
            result = adapter.inputs("audit", previous)
            self.assertIs(adapter.inputs("critique", previous), legacy)
        self.assertEqual(result["expectedTranslationUnresolved"],
                         [{"findingId": "fixture-a", "unitId": "unit-1"},
                          {"findingId": "fixture-c", "unitId": "unit-1"}])
        self.assertIn("translation.unresolved: []", result["rules"])
        self.assertIn("structure.findings", result["rules"])
        self.assertIn("translation.publicEligible:false", result["rules"])
        self.assertIn("structure.verdict:hold", result["rules"])
        self.assertEqual(legacy["rules"], "independent fixture checks")
        self.assertIs(result["graph"], legacy["graph"])

    def test_no_unresolved_decisions_gives_empty_inventory_and_graph_id_still_holds(self):
        previous = {"adjudication": {"decisions": []}, "names": {"names": []}}
        self.assertEqual(recovery.unresolved_inventory(previous), [])
        output = {"checkedUnitIds": ["fixture"], "checks": list(workflow.AUDIT_CHECKS),
                  "publicEligible": True, "unresolved": []}
        packet = {"units": [{"id": "fixture"}]}
        profile = {"nameLedger": {"path": "fixture-ledger"}}
        with patch.object(workflow, "safe_path"), patch.object(workflow, "read", return_value={"version": 1}):
            workflow.validate_output("audit", output, packet, profile, previous)
            with self.assertRaisesRegex(workflow.WorkflowError, "unresolved inventory mismatch"):
                wrong = dict(output, unresolved=[{"findingId": "structure-disclosure", "unitId": "fixture",
                                                  "publicSummary": "Qualified sample", "humanOnly": True}])
                workflow.validate_output("audit", wrong, packet, profile, previous)
            with self.assertRaisesRegex(workflow.WorkflowError, "public output eligibility failed"):
                workflow.validate_output("audit", dict(output, publicEligible=False), packet, profile, previous)
