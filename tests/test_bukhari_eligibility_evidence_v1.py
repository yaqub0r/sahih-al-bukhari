"""Regressions for the wrapped eligibility evidence and whole Arabic diagnosis."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bukhari_book_eligibility_diagnosis_v1 as diagnose
import bukhari_book_eligibility_evidence_v1 as eligibility
import bukhari_book_eligibility_recovery_v1 as recovery
import bukhari_book_future_core_v1 as future
import bukhari_book_textual_name_structure_v1 as textual
import bukhari_book_terminal_retry_v1 as handshake
import bukhari_book_names_review_compact_v1 as compact_names


class EligibilityEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.units = [{"id": "report-1", "arabic": "alpha beta"}]
        checks = list(eligibility.W.AUDIT_CHECKS)
        self.value = {
            "core": {"checkedUnitIds": ["report-1"], "checks": checks, "publicEligible": True, "unresolved": [
                {"findingId": "source-limitation", "unitId": "report-1", "publicSummary": "Textual limit.",
                 "humanOnly": True},
            ]},
            "reasons": [{"checkId": check, "status": "human-only" if check == "uncertainty" else "pass",
                         "reason": "Exact source limit retained and independently disclosed."} for check in checks],
            "actionable": [],
        }

    def make_hold(self):
        self.value["core"]["publicEligible"] = False
        reason = next(row for row in self.value["reasons"] if row["checkId"] == "attribution")
        reason["status"] = "actionable"
        self.value["actionable"].append(
            {"id": "speaker-issue", "checkId": "attribution", "unitId": "report-1", "start": 0, "end": 5,
             "literal": "alpha", "detail": "The speaker and source are reversed."}
        )

    def test_human_only_pass_adopts_legacy_and_preserves_private_raw(self):
        initial = deepcopy(self.value)
        actual = eligibility.legacy_audit(self.value, self.units)
        self.assertEqual(actual, self.value["core"])
        self.assertNotIn("reasons", actual)
        self.assertEqual(self.value, initial)

    def test_false_requires_actionable_evidence(self):
        self.value["core"]["publicEligible"] = False
        with self.assertRaisesRegex(ValueError, "contradicts actionable evidence"):
            eligibility.legacy_audit(self.value, self.units)

    def test_false_retains_exact_artifact_for_existing_legacy_hold(self):
        self.make_hold()
        closed = eligibility.legacy_audit(self.value, self.units)
        with self.assertRaisesRegex(ValueError, "public output eligibility failed"):
            eligibility.W.validate_output("audit", closed, {"units": self.units}, {}, {})

    def test_drifted_reason_inventory_and_source_span_rejected(self):
        self.make_hold()
        for changes in ("order", "span", "missing-finding", "claimed-pass"):
            with self.subTest(changes=changes):
                value = deepcopy(self.value)
                if changes == "order":
                    value["reasons"].reverse()
                elif changes == "span":
                    value["actionable"][0]["literal"] = "beta"
                elif changes == "missing-finding":
                    value["actionable"] = []
                else:
                    value["core"]["publicEligible"] = True
                with self.assertRaises(ValueError):
                    eligibility.legacy_audit(value, self.units)

    def test_recovery_preserves_other_english_and_original_finding_decisions(self):
        targets = {"report-1": {"start": 5, "end": 8}}
        baseline = {"units": [{"id": "report-1", "english": "Left old right"}, {"id": "title", "english": "Title"}],
                    "decisions": [{"findingId": "same", "disposition": "unresolved"}]}
        candidate = deepcopy(baseline)
        candidate["units"][0]["english"] = "Left corrected right"
        recovery.verify_english(baseline, candidate, targets)
        candidate["units"][0]["english"] = "left corrected right"
        with self.assertRaisesRegex(ValueError, "beyond the exact"):
            recovery.verify_english(baseline, candidate, targets)

    def test_future_profile_changes_only_the_explicit_adjudication_method(self):
        ordinary = {"id": "bukhari-blind-sol-low", "model": "gpt-6.1-sol", "reasoning": "low"}
        base = {"policyFiles": {}, "coordinatorMethod": ordinary, "methods": {
            "blind": ordinary,
            "adjudication": {"id": "bukhari-adjudication-sol-low", "model": "gpt-6.1-sol", "reasoning": "low"},
            "audit": ordinary,
        }}
        original = deepcopy(base)
        derived = future.profile_for_future(base)
        self.assertEqual(base, original)
        self.assertEqual(derived["methods"]["adjudication"], future.ADJUDICATION)
        self.assertEqual(derived["methods"]["blind"], base["methods"]["blind"])
        self.assertEqual(derived["methods"]["audit"], base["methods"]["audit"])
        self.assertEqual(derived["coordinatorMethod"], base["coordinatorMethod"])

    def test_patch_preserves_formula_and_rejects_unapproved_edit_offsets(self):
        unit = {"id": "report-1", "english": "A old FORM", "formulaTargets": [{"start": 6, "end": 10}]}
        proposed = {"unitId": "report-1", "start": 2, "end": 5, "replacement": "newer"}
        target = {key: proposed[key] for key in ("unitId", "start", "end")}
        actual = recovery.patched_unit(unit, proposed, target)
        self.assertEqual(actual, {"id": "report-1", "english": "A newer FORM",
                                  "formulaTargets": [{"start": 8, "end": 12}]})
        with self.assertRaisesRegex(ValueError, "exact reviewed"):
            recovery.patched_unit(unit, {**proposed, "start": 1}, target)

    def test_local_textual_id_never_removes_historical_path_uncertainty(self):
        aux = {"items": [{"unitId": "report-1", "category": textual.CATEGORY}]}
        notes = [{"unitId": "report-1", "classification": "textual-uncertainty", "start": 4, "end": 14}]
        coverage = {"alignmentMentions": [
            {"unitId": "report-1", "start": 4, "end": 14, "nameId": "local-actor"},
            {"unitId": "report-1", "start": 40, "end": 49, "nameId": "named-non-narrator"},
        ]}
        unit = {"id": "report-1", "status": "uncertain",
                "nodes": [{"id": "node-1", "kind": "narrator", "start": 4, "end": 14, "status": "resolved",
                           "nameId": "local-actor", "note": "The fuller identity remains unknown."}],
                "paths": [{"id": "path-1", "nodeIds": ["node-1"], "status": "uncertain"}],
                "reports": [{"pathIds": ["path-1"], "status": "uncertain"}]}
        textual.validate(aux, notes, coverage, {"units": [unit]})
        unit["paths"][0]["status"] = "complete"
        with self.assertRaisesRegex(ValueError, "preserve path, report and unit uncertainty"):
            textual.validate(aux, notes, coverage, {"units": [unit]})

    def test_compact_review_preserves_ambiguous_ids_and_all_exact_evidence(self):
        shared = {"authority": "Primary", "location": "Exact source", "basis": "One contributor."}
        alice = {"id": "first-name", "renderings": [{"arabic": "alpha", "english": "Name"}]}
        roles = [{"unitId": "report-1", "arabic": "alpha", "candidateId": "first-name", "occurrence": n,
                  "start": 5 * n, "end": 5 * n + 5, "evidence": [shared], "existingIdentity": alice}
                 for n in (1, 2)]
        evidence = {
            "contextualLookup": roles, "properNameOccurrences": [
                {"unitId": "report-1", "nameId": "first-name", "start": 5, "end": 10,
                 "arabic": "alpha", "english": "Name"},
            ],
            "competingLedgerMappings": [
                ["first-name", "Name", ["alpha", "Name"]],
                ["distinct-name", "Name", ["alpha", "Name"]],
            ],
            "units": self.units, "newIdentities": [{"id": "new-name"}], "extensions": [],
        }
        compressed = compact_names.compress(evidence)
        self.assertEqual(len(compressed["identitiesById"]), 1)
        self.assertEqual(len(compressed["evidenceTexts"]), 3)
        self.assertEqual(compact_names.expand(compressed), evidence)
        compressed["evidenceColumns"].reverse()
        with self.assertRaisesRegex(ValueError, "lookup columns changed"):
            compact_names.expand(compressed)

    def test_terminal_clarification_changes_only_the_authorized_retry_task_text(self):
        candidate = object.__new__(handshake.HandshakeRun)
        normal = (Path("input.json"), {"sealed": True}, "Original verbatim manifest instruction.",
                  {"model": "gpt-6.2-sol", "reasoning_effort": "medium"}, ("read", "commit"))
        with patch.object(future.EligibilityRun, "planned", return_value=normal):
            self.assertEqual(candidate.planned("adjudication", 1, {}), normal)
            self.assertEqual(candidate.planned("names", 2, {}), normal)
            adjusted = candidate.planned("adjudication", 2, {})
        self.assertEqual((*adjusted[:2], *adjusted[3:]), (*normal[:2], *normal[3:]))
        self.assertEqual(adjusted[2], normal[2] + "\n" + handshake.INSTRUCTION)
        self.assertIn("collaboration.send_message", adjusted[2])

    def test_diagnosis_rejects_coverage_gaps_and_undisclosed_graph_edges(self):
        self.make_hold()
        body = {"units": self.units, "ownedUnitIds": ["report-1"],
                "orderedGraph": {"units": [{"nodes": [], "edges": [{"id": "edge-1", "start": 1, "end": 3}]}]}}
        result = {"verdict": "pass", "reasons": self.value["reasons"], "actionable": self.value["actionable"],
                  "units": [{"unitId": "report-1", "coverage": [{"start": 0, "end": 10, "basis": "Attributed."}],
                             "edges": [{"id": "edge-1", "status": "misattributed", "basis": "Exact term."}]}]}
        self.assertEqual(diagnose.qualify(body, result), result)
        for changed in ("coverage", "edges", "graph-hold", "nonoverlap"):
            with self.subTest(changed=changed):
                invalid = deepcopy(result)
                if changed == "coverage":
                    invalid["units"][0]["coverage"][0]["end"] = 9
                elif changed == "edges":
                    invalid["units"][0]["edges"] = []
                elif changed == "graph-hold":
                    invalid["units"][0]["edges"][0]["status"] = "graph-hold"
                else:
                    invalid["actionable"][0].update(start=6, end=10, literal="beta")
                with self.assertRaises(ValueError):
                    diagnose.qualify(body, invalid)


if __name__ == "__main__":
    unittest.main()
