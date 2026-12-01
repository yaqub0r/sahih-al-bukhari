"""Synthetic regressions for the bounded book production admission boundaries."""

from copy import deepcopy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bukhari_book_composed_revision_v1 as composition
import bukhari_book_core_v1 as core
import bukhari_book_core_revision_v1 as revision
import bukhari_book_core_strict_v1 as strict
import bukhari_book_mixed_revision_v1 as mixed
import bukhari_book_names_v1 as names
import bukhari_book_output_v1 as wire
import bukhari_book_reference_v1 as reference
import bukhari_book_scope_v1 as scope
import bukhari_book_structure_v1 as structure


def unit(uid, arabic, *, contexts=(), formulas=(), kind="heading"):
    return {"id": uid, "arabic": arabic, "kind": kind, "contextIds": list(contexts),
            "formulaSpans": list(formulas), "location": "lines:1-1"}


class ProductionBindingTests(unittest.TestCase):
    def test_scoped_source_preserves_ownership_and_full_boundary_formula(self):
        first = unit("earlier-title", "Earlier")
        second = unit("new-title", "prefix formula", contexts=(first["id"],))
        source = {"units": [first, second], "exclusions": []}
        payload = {"ownedUnitIds": [second["id"]], "units": [second], "earlierSourceCandidates": [first]}
        reviewed = {"verdict": "pass", "scopeBasis": "Fixture",
                    "units": [{"id": second["id"], "basis": "Fixture",
                               "formulaSpans": [{"start": 7, "end": 14, "referent": "fixture"}],
                               "notes": [{"start": 7, "end": 14, "literal": "formula",
                                          "classification": "boundary-formula", "treatment": "Separate fixture."}]}],
                    "cut": {"ownedUnitIds": [second["id"]], "additionalContextUnitIds": [], "detail": "Fixture"}}
        result, _, notes, context = scope.apply_scope(source, payload, reviewed)
        self.assertEqual([row["id"] for row in result["units"]], [second["id"]])
        self.assertEqual(context, [first["id"]])
        self.assertEqual(notes[0]["literal"], "formula")
        for mutate in (
            lambda output: output.update(verdict="hold"),
            lambda output: output["cut"].update(additionalContextUnitIds=[second["id"]]),
            lambda output: output["units"][0]["notes"][0].update(start=8),
            lambda output: output["units"][0].update(formulaSpans={}),
        ):
            altered = deepcopy(reviewed)
            mutate(altered)
            with self.assertRaises(ValueError):
                scope.apply_scope(source, payload, altered)

    def test_preparation_preserves_parent_names_and_exact_second_occurrence(self):
        source = {"units": [unit("carried-title", "Other"), unit("new-title", "Name Name New")],
                  "exclusions": []}
        identity = {"id": "example-name", "english": "Name", "arabicForms": ["Name"],
                    "renderings": [{"arabic": "Name", "english": "Name"}]}
        ledger = {"version": 2, "identities": [identity], "decisions": []}
        output = {"verdict": "pass", "scopeBasis": "Fixture", "extensions": [], "newIdentities": [],
                  "mentions": [{"unitId": "new-title", "nameId": identity["id"], "arabic": "Name", "occurrence": 2}]}
        result, coverage = names.apply_proposal(source, ledger, output, [], ["carried-title"])
        self.assertEqual(result, ledger)
        self.assertEqual(coverage["alignmentMentions"],
                         [{"unitId": "new-title", "nameId": identity["id"], "start": 5, "end": 9}])
        for mutate in (
            lambda item: item["mentions"][0].update(occurrence=0),
            lambda item: item["mentions"][0].update(unitId="carried-title"),
            lambda item: item["extensions"].append(
                {"nameId": identity["id"], "renderings": [{"arabic": "Not seen", "english": "Elsewhere"}],
                 "basis": "Fixture"}),
        ):
            altered = deepcopy(output)
            mutate(altered)
            with self.assertRaises(ValueError):
                names.apply_proposal(source, ledger, altered, [], ["carried-title"])

    def test_reference_alignment_rejects_missing_and_unknown_blocks(self):
        report = unit("source-report", "Fixture", kind="report")
        payload = {"units": [report], "witnessBlocks": [{"id": "report-1", "start": 0}]}
        reviewed = {"verdict": "pass", "editionBasis": "Fixture", "limitations": ["Private fixture"],
                    "units": [{"unitId": report["id"], "blockIds": ["report-1"], "basis": "Fixture"}]}
        self.assertEqual(reference.validate_alignment(payload, reviewed), {report["id"]: ["report-1"]})
        for block_ids in (["report-2"], ["report-1", "report-1"], []):
            altered = deepcopy(reviewed)
            altered["units"][0]["blockIds"] = block_ids
            with self.assertRaises(ValueError):
                reference.validate_alignment(payload, altered)

    def test_revision_requires_each_case_sensitive_literal_and_unique_target(self):
        anchors = [
            {"unitId": "fixture-report", "english": "the Name", "start": i, "end": i + 1}
            for i in range(4)
        ]
        translations = [{"id": "fixture-report", "english": "The Name. The Name. the Name. The Name."}]
        self.assertEqual(revision.name_deficits(translations, anchors),
                         [{"unitId": "fixture-report", "english": "the Name", "required": 4, "observed": 1}])
        revision.require_unique_targets([{"unitId": "fixture-report", "targetStart": i, "targetEnd": i + 1}
                                         for i in range(4)])
        with self.assertRaises(ValueError):
            revision.require_unique_targets([{"unitId": "fixture-report", "targetStart": 0, "targetEnd": 1}] * 2)
        # Match the existing names selector's occurrence semantics, even when
        # two distinct exact literal occurrences share some characters.
        overlapping = [{"unitId": "fixture-report", "english": "aba"}] * 2
        self.assertEqual(revision.name_deficits([{"id": "fixture-report", "english": "ababa"}], overlapping), [])

    def test_verbatim_adjudication_reviews_exact_bytes_and_every_source_relation(self):
        inputs = {"source": {"id": "fixture-report", "arabic": "word"}, "proposedEnglishSha256": "a" * 64,
                  "graph": {"edges": [{"id": "e1", "mode": "explicit"}, {"id": "e2", "mode": "implicit"}]}}
        good = {"verdict": "accept", "unitId": "fixture-report", "englishSha256": "a" * 64,
                "coverage": [{"start": 0, "end": 4, "basis": "Fixture"}],
                "edgeChecks": [{"id": "e1", "status": "preserved", "basis": "Fixture"},
                               {"id": "e2", "status": "implicit-retained", "basis": "Fixture"}],
                "attribution": "pass", "formulas": "pass", "findings": [], "basis": "Fixture"}
        self.assertEqual(composition.review_only(inputs, good), good)
        for change in (
            lambda value: value.update(english="Replacement should not be accepted."),
            lambda value: value.update(englishSha256="b" * 64),
            lambda value: value["coverage"][0].update(end=3),
            lambda value: value["edgeChecks"].pop(0),
            lambda value: value["edgeChecks"][1].update(status="preserved"),
            lambda value: value.update(attribution="hold"),
        ):
            bad = deepcopy(good)
            change(bad)
            with self.assertRaises(ValueError):
                composition.review_only(inputs, bad)

    def test_mixed_revision_validates_each_explicit_transmission_and_freezes_other_units(self):
        source = unit("fixture-report", "Exact fixture", kind="report")
        older = {"id": source["id"], "english": "Old prose.", "formulaTargets": []}
        carried = {"id": "carried-title", "english": "Keep this exact row.", "formulaTargets": []}
        old = SimpleNamespace(previous={"adjudication": {"units": [older, carried], "decisions": []}},
                              adopter=SimpleNamespace(name_anchors=[{"unitId": source["id"], "english": "Narrator"}],
                                                      output=lambda stage, value, previous: value))
        inputs = {"scopeUnit": source, "currentEnglish": older["english"],
                  "orderedGraph": {"edges": [{"id": "edge-one", "mode": "explicit"},
                                             {"id": "edge-two", "mode": "implicit"}]},
                  "independentArabicDiagnosis": {"findings": [{"id": "fix-edge", "category": "omission"}]}}
        outcome = {"verdict": "pass",
                   "unit": {"id": source["id"], "english": "Narrator reported from a source.", "formulaTargets": []},
                   "transmissions": [{"id": "edge-one", "englishPhrase": "reported from", "occurrence": 1, "basis": "Fixture"},
                                     {"id": "edge-two", "englishPhrase": None, "occurrence": None, "basis": "Fixture"}],
                   "diagnosisDecisions": [{"id": "fix-edge", "disposition": "corrected", "basis": "Fixture"}]}
        self.assertEqual(mixed.POLICIES["adjudication"]["reasoning"], "medium")
        self.assertEqual(mixed.POLICIES["audit"]["reasoning"], "low")
        self.assertEqual(mixed.validate_correction(inputs, outcome, old)["units"][1], carried)
        repeated = deepcopy(inputs)
        repeated["orderedGraph"]["edges"][1]["mode"] = "explicit"
        shared = deepcopy(outcome)
        shared["transmissions"][1].update(englishPhrase="reported from", occurrence=1)
        with self.assertRaisesRegex(ValueError, "distinct exact English target spans"):
            mixed.validate_correction(repeated, shared, old)
        for mutate in (
            lambda output: output["transmissions"].pop(0),
            lambda output: output["transmissions"][0].update(occurrence=2),
            lambda output: output["transmissions"][1].update(englishPhrase="from", occurrence=1),
            lambda output: output["diagnosisDecisions"].clear(),
            lambda output: output["diagnosisDecisions"][0].update(disposition="retained"),
            lambda output: output["unit"].update(english="Unrelated text reported from a source."),
        ):
            changed = deepcopy(outcome)
            mutate(changed)
            with self.assertRaises(ValueError):
                mixed.validate_correction(inputs, changed, old)

    def test_mixed_final_audit_false_requires_actionable_source_findings(self):
        old = SimpleNamespace(packet={"units": [unit("fixture-report", "Source", kind="report")]})
        with self.assertRaisesRegex(ValueError, "lacks an exact source-based reason"):
            mixed.validate_followup("audit", {"audit": {"publicEligible": False}, "actionable": []}, old, {})

    def test_strict_first_run_keeps_blind_transport_and_exposes_exact_name_counts(self):
        class Fixture:
            name_anchors = [{"unitId": "fixture-report", "english": "the Name"}] * 4

        instance = strict.StrictRun.__new__(strict.StrictRun)
        instance.adopter = Fixture()
        with patch.object(core.BookRun, "envelope", lambda *args: {"rules": "Base rules."}):
            self.assertEqual(instance.envelope("blind", {}), {"rules": "Base rules."})
            adjudication = instance.envelope("adjudication", {})
            self.assertEqual(adjudication["requiredNameLiteralCounts"],
                             [{"unitId": "fixture-report", "english": "the Name", "count": 4}])
            self.assertIn("distinct exact English target span", instance.envelope("names", {})["rules"])

    def test_core_requires_positive_assignment_before_prepare_and_resume(self):
        for issue in (None, False, 0, -1, "5"):
            with self.assertRaisesRegex(ValueError, "positive live assignment issue"):
                core.prepare(None, None, issue, "fixture-operator")
            def fake_packet(current, *args):
                current.packet = {"issue": issue}
            with patch.object(core.capacity.Run, "__init__", fake_packet):
                with self.assertRaisesRegex(ValueError, "positive live assignment issue"):
                    core.BookRun("fixture-run")
        core.positive_issue(55)

    def test_core_wire_gives_actual_unit_and_decision_order(self):
        packet = {"units": [unit("first-unit", "First"), unit("second-unit", "Second")]}
        previous = {"critique": {"findings": [{"id": "critique-first"}]},
                    "comparison": {"findings": [{"id": "comparison-next"}]},
                    "adjudication": {"decisions": [
                        {"findingId": "critique-first", "disposition": "retained"},
                        {"findingId": "comparison-next", "disposition": "unresolved"},
                    ]}}
        self.assertEqual(set(wire.CORE), set(wire.run.workflow.STAGES))
        witness = wire.core_contract("witness", packet, previous)
        self.assertEqual(witness["sourceUnitIds"], ["first-unit", "second-unit"])
        self.assertEqual(witness["orderedFindingIds"], ["critique-first", "comparison-next"])
        self.assertEqual(witness["enums"]["citation.status"], ("retrieved",))
        audit = wire.core_contract("audit", packet, previous)
        self.assertEqual(audit["orderedUnresolvedFindingIds"], ["comparison-next"])
        self.assertEqual(audit["rowKeys"]["unresolved"], ("findingId", "unitId", "publicSummary", "humanOnly"))

    def test_h2_wire_unit_and_report_status_match_validation_and_audit_targets(self):
        report = unit("source-report", "Fixture", kind="report")
        source = {"units": [report], "exclusions": []}
        row = {"id": report["id"], "segments": [[0, 7, "matn"]], "nodes": [], "edges": [],
               "paths": [], "reports": [["example-report", 0, 7, [], "uncertain", "Fixture"]],
               "status": "uncertain", "note": "Fixture"}
        self.assertEqual(set(row), set(wire.EXTRACTION["unitKeys"]))
        self.assertEqual(wire.EXTRACTION["enums"]["unit.status"], ("complete", "uncertain"))
        self.assertEqual(wire.EXTRACTION["enums"]["report.status"], ("complete", "uncertain"))
        output = {"verdict": "pass", "basis": "Fixture", "units": [row]}
        graph = structure.records_from_wire(output, source, {})
        structure.h2.validate(source, graph, {"identities": []})
        audit = wire.audit_contract(graph, structure.h2.CHECKS, structure.LIMIT)
        self.assertEqual(audit["requiredUncertainty"], [{"unitId": report["id"], "reportId": "example-report"}])
        self.assertEqual(audit["enums"]["passingFinding.status"], ("resolved", "human-only"))
        review = {"verdict": "pass", "checkedUnitIds": [report["id"]], "checks": structure.h2.CHECKS,
                  "findings": [{"id": "example-finding", "unitId": report["id"], "reportId": "example-report",
                                "status": "human-only", "detail": "Fixture"}], "limits": [structure.LIMIT]}
        structure.h2.validate_audit(graph, review)
        for field in ("unit", "report"):
            bad = deepcopy(output)
            target = bad["units"][0]
            if field == "unit":
                target["status"] = "resolved"
            else:
                target["reports"][0][4] = "resolved"
            with self.assertRaisesRegex(ValueError, f"invalid {field} status"):
                structure.h2.validate(source, structure.records_from_wire(bad, source, {}), {"identities": []})
        bad_review = deepcopy(review)
        bad_review["findings"] = []
        with self.assertRaises(ValueError):
            structure.h2.validate_audit(graph, bad_review)

    def test_extraction_expands_owned_graph_without_changing_carried_rows(self):
        old, new = unit("carried-title", "First"), unit("owned-title", "Second")
        structure_row = {"id": old["id"], "sha256": structure.h2.sha(b"First"),
                         "segments": [{"start": 0, "end": 5, "kind": "heading"}],
                         "nodes": [], "edges": [], "paths": [], "reports": [],
                         "status": "complete", "note": "Fixture"}
        compact = {"id": new["id"], "segments": [[0, 6, "heading"]], "nodes": [], "edges": [],
                   "paths": [], "reports": [], "status": "complete", "note": "Fixture"}
        extraction = {"verdict": "pass", "basis": "Fixture", "units": [compact]}
        source = {"units": [old, new]}
        graph = structure.records_from_wire(extraction, source, {old["id"]: structure_row})
        self.assertEqual(graph["units"][0], structure_row)
        self.assertEqual(graph["units"][1]["segments"], [{"start": 0, "end": 6, "kind": "heading"}])
        structure.h2.validate(source, graph, {"identities": []})
        altered = deepcopy(extraction)
        altered["units"][0]["segments"] = [[0, 6]]
        with self.assertRaises(ValueError):
            structure.records_from_wire(altered, source, {old["id"]: structure_row})


if __name__ == "__main__":
    unittest.main()
