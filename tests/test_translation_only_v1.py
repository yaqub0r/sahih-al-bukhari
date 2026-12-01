"""Targeted regressions for translation-only stage and distribution boundaries."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import bukhari_translation_release_v1 as release
from scripts import prepare_bukhari_translation_v1 as prepare
from scripts import release_distribution as d
from scripts import translation_usage_v1 as usage


class TranslationOnlyTests(unittest.TestCase):
    def test_frozen_successor_projection(self):
        full, _, units, divisions, previous, admitted = release.source_scope(
            "bukhari-through-two-eids-working-5"
        )
        self.assertEqual(len(units), 1669)
        self.assertEqual(divisions[-1], {"number": 19, "startOrdinal": 1596, "endOrdinal": 1669})
        self.assertEqual([row["printedHadithNumber"] for row in units[1595:]
                          if row["printedHadithNumber"] is not None], list(range(906, 946)))
        self.assertEqual(len(previous["records"]), 1595)
        config = d.read(release.ROOT / release.CONFIG)
        schema, _ = d.load_contract(release.ROOT, config)
        before = d.digest(previous)
        records = [release.projected_record(row) for row in previous["records"]]
        for row in records:
            d.schema_check(schema, row)
        self.assertEqual(d.digest(previous), before)
        self.assertTrue(all("isnad" not in row for row in records))
        self.assertEqual(sum(len(row["uncertainties"]) for row in records),
                         sum(len(row["uncertainties"]) for row in previous["records"]))

    def test_independent_corrected_review_preserves_disclosed_uncertainty(self):
        with TemporaryDirectory() as dirname:
            root = Path(dirname)
            runtime = root / ".runtime"
            runtime.mkdir()
            with patch.object(release, "ROOT", root):
                self.review_fixture(runtime)

    def review_fixture(self, runtime):
        def artifact(name, value):
            path = runtime / (name + ".json")
            path.write_bytes(d.canonical(value) + b"\n")
            return {"path": str(path), "sha256": d.sha(path.read_bytes())}

        release_id = "synthetic-edition"
        draft = [{"sourceUnitId": "b", "english": "another draft"}]
        reuse = [{"sourceUnitId": "a", "english": "draft"}]
        source = [{"sourceUnitId": "a", "arabic": "شاهد", "formulas": []},
                  {"sourceUnitId": "b", "arabic": "عنوان", "formulas": []}]
        units = prepare.aligned_units(source, draft, reuse)
        corrected = [{"sourceUnitId": "a", "english": "edited"}]
        origin = artifact("draft", draft)
        original_reuse = artifact("prior", reuse)
        english = {
            "payload": {"locationsByUnit": {"a": ["heading"], "b": ["heading"]}, "excerpt": {"sha256": "en-excerpt"},
                        "witnessId": "en-witness", "blocks": [{"id": "heading", "text": "A heading"}]},
            "qualification": {"privateComparisonAllowed": True, "referenceSha256": "en-excerpt",
                              "witnessId": "en-witness"},
        }
        urdu = {
            "payload": {"language": "ur", "sourceAlignment": [{"sourceId": "a", "referenceIds": ["title"]},
                                                            {"sourceId": "b", "referenceIds": ["title2"]}]},
            "qualification": {"witnesses": {"urdu": {"language": "ur"}}},
        }
        scope = {"minimumReferenceLanguages": 2, "draftOrigin": "imported",
                 "draftArtifactSha256": origin["sha256"], "qualifiedWitnesses": {
                     language: {"payloadSha256": d.digest(witness["payload"]),
                                "qualificationSha256": d.digest(witness["qualification"])}
                     for language, witness in (("en", english), ("ur", urdu))
                 }}
        hosts = {}
        issue = {"id": "ar-1", "sourceUnitId": "a", "locator": "draft", "summary": "Fix the sense."}
        style = {"id": "ur-1", "sourceUnitId": "b", "locator": "draft", "summary": "Style variant."}
        uncertainty = {"id": "verify-1", "sourceUnitId": "a", "locator": "edited",
                       "summary": "The antecedent remains ambiguous."}

        def execution(name, packet, result):
            proof = artifact(name + "-proof", {
                "threadId": name, "inputPath": packet["path"], "inputSha256": packet["sha256"],
                "outputPath": result["path"], "outputSha256": result["sha256"],
            })
            observation = {"threadId": name, "report": result["path"], "reportSha256": result["sha256"],
                           "receipt": proof["path"], "receiptSha256": proof["sha256"]}
            process = {"exit_code": 0, "output": json.dumps(observation)}
            meta = {"internal_chat_message_metadata_passthrough": {"turn_id": "initial"}}
            hosts[name] = SimpleNamespace(spawn=True, turns={"initial": {}}, rows=[
                ("response_item", {**meta, "type": "custom_tool_call", "name": "exec", "call_id": "tool-call"}),
                ("response_item", {**meta, "type": "custom_tool_call_output", "call_id": "tool-call",
                                   "output": [{"text": json.dumps(process)}]}),
                ("event_msg", {"type": "task_complete", "turn_id": "initial"}),
            ])
            return {"sessionId": name, "input": packet, "output": result, "hostProof": proof}

        def review(name, language, rows, findings, witness=None):
            packet = artifact(name + "-packet", prepare.review_packet(release_id, rows, language, witness))
            result = artifact(name + "-result", {"checkedUnitIds": [row["sourceUnitId"] for row in rows],
                                                "findings": findings})
            return execution(name, packet, result)

        prior_uncertainty = {**uncertainty, "id": "ar-2"}
        evidence = {
            "version": 1,
            "origin": {"kind": "imported", "artifact": origin, "alignment": origin,
                       "reuse": original_reuse, "alignmentSessionId": "alignment"},
            "reviews": [review("fidelity", "ar", units, [issue, prior_uncertainty]),
                        review("english", "en", units, [], english),
                        review("urdu", "ur", units, [style], urdu)],
            "resolutions": [
                {"findingId": "ar-1", "state": "corrected", "note": "Repaired the sense."},
                {"findingId": "ar-2", "state": "uncertain", "note": uncertainty["summary"]},
                {"findingId": "ur-1", "state": "dismissed", "note": "Preserve equivalent wording."},
                {"findingId": "verify-1", "state": "uncertain", "note": uncertainty["summary"]},
            ],
            "correction": {
                "sessionId": "editor",
                "input": artifact("edit-request", {"units": units, "findings": [issue, prior_uncertainty, style]}),
                "output": artifact("edit", corrected),
            },
            "verification": [review("verify", "ar", [{**units[0], "english": "edited"}], [uncertainty])],
        }

        def validate():
            with patch.object(prepare.codex_host, "Session", side_effect=hosts.__getitem__):
                return prepare.reviewed_units(release_id, units, scope, evidence, Path(origin["path"]),
                                              Path(original_reuse["path"]))

        final, visible = validate()
        self.assertEqual(final[0]["english"], "edited")
        self.assertEqual(visible["a"], [{"category": "translation", "summary": uncertainty["summary"]}])
        self.assertEqual(units[0]["english"], "draft")
        self.assertEqual(d.read(original_reuse["path"]), reuse)
        self.assertEqual(final[1]["english"], "another draft")
        extra = artifact("surplus-edit", [*corrected, {"sourceUnitId": "b", "english": "Surplus"}])
        original_output = evidence["correction"]["output"]
        evidence["correction"]["output"] = extra
        with self.assertRaisesRegex(d.ReleaseError, "only marked occurrences"):
            validate()
        evidence["correction"]["output"] = original_output
        disclosure = evidence["resolutions"].pop()
        with self.assertRaisesRegex(d.ReleaseError, "needs correction or explicit disclosure"):
            validate()
        evidence["resolutions"].append(disclosure)
        evidence["verification"][0]["sessionId"] = "editor"
        with self.assertRaisesRegex(d.ReleaseError, "independent"):
            validate()
        evidence["verification"][0]["sessionId"] = "verify"

        saved = evidence["reviews"].pop()
        with self.assertRaisesRegex(d.ReleaseError, "complete multilingual"):
            validate()
        fake = {"qualification": urdu["qualification"], "payload": {}}
        evidence["reviews"].append(review("fake-urdu", "ur", units, [], fake))
        with self.assertRaisesRegex(d.ReleaseError, "differs from reviewed binding"):
            validate()
        evidence["reviews"][-1] = saved

        prior_output = saved["output"]
        saved["output"] = evidence["reviews"][1]["output"]
        with self.assertRaisesRegex(d.ReleaseError, "verdict path reused"):
            validate()
        saved["output"] = prior_output

        process_result = hosts["urdu"].rows.pop(1)
        with self.assertRaisesRegex(d.ReleaseError, "proof missing or repeated"):
            validate()
        hosts["urdu"].rows.insert(1, process_result)

        second_issue = {"id": "verify-2", "sourceUnitId": "a", "locator": "edited",
                        "summary": "The revision added an unsupported qualifier."}
        evidence["resolutions"][2] = {"findingId": "ur-1", "state": "corrected", "note": "Fixed wording."}
        evidence["resolutions"].append({"findingId": "verify-2", "state": "corrected",
                                        "note": "Removed the qualifier."})
        evidence["correction"]["output"] = artifact(
            "two-edits", [*corrected, {"sourceUnitId": "b", "english": "second original edit"}]
        )
        first_pass = [{**units[0], "english": "edited"}, {**units[1], "english": "second original edit"}]
        evidence["verification"] = [review("first-pass", "ar", first_pass, [uncertainty, second_issue])]
        retry_receipt = execution("retry-writer",
                                  artifact("retry-request", {"units": first_pass[:1], "findings": [second_issue]}),
                                  artifact("retry-response", [{"sourceUnitId": "a", "english": "final edit"}]))
        evidence["retry"] = {"correction": retry_receipt,
                             "verification": review("retry-fresh", "ar", [{**first_pass[0], "english": "final edit"}], [])}
        final, visible = validate()
        self.assertEqual([row["english"] for row in final], ["final edit", "second original edit"])
        self.assertEqual(visible["a"], [{"category": "translation", "summary": uncertainty["summary"]}])

        evidence["retry"]["verification"] = review("retry-stale", "ar", first_pass[:1], [])
        with self.assertRaisesRegex(d.ReleaseError, "input or explicit occurrence coverage mismatch"):
            validate()

        with self.assertRaisesRegex(d.ReleaseError, "does not cover every"):
            prepare.validate_witness(scope, "en", english, ["other-occurrence"])

    def test_ledger_preserves_missing_usage_and_disjoint_retry_view(self):
        snapshot = {"since": "start", "updated_at": "end", "tasks": [
            {"id": "draft", "models": [], "coverage_complete": True,
             "tokens": {"input_tokens": 5, "cached_input_tokens": 2, "output_tokens": 3,
                        "reasoning_output_tokens": 1, "responses": 1}},
            {"id": "review", "models": [], "coverage_complete": False, "tokens": None},
        ]}
        ledger = {"version": 1, "sessions": [
            {"sessionId": "draft", "phase": "translation", "attempt": "initial"},
            {"sessionId": "review", "phase": "reference_review:ur", "attempt": "retry"},
            {"sessionId": "unseen", "phase": "packaging", "attempt": "initial"},
        ]}
        report = usage.summarize(snapshot, ledger)
        self.assertEqual(report["byFunction"]["translation"]["knownTokens"]["uncached_input_tokens"], 3)
        self.assertEqual(report["byAttempt"]["retry"]["knownSessions"], 0)
        self.assertEqual(report["byPhase"]["reference_review:ur"]["sessions"], 1)
        self.assertEqual(report["missingObservedSessions"], ["unseen"])
        ledger["sessions"].append(dict(ledger["sessions"][0]))
        with self.assertRaisesRegex(d.ReleaseError, "multiple usage assignments"):
            usage.summarize(snapshot, ledger)
