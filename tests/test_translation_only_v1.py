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
        draft = [{"sourceUnitId": "a", "english": "draft"}]
        units = [{"sourceUnitId": "a", "arabic": "شاهد", "english": "draft", "formulas": []}]
        corrected = [{"sourceUnitId": "a", "english": "edited"}]
        origin = artifact("draft", draft)
        english = {
            "payload": {"locationsByUnit": {"a": ["heading"]}, "excerpt": {"sha256": "en-excerpt"},
                        "witnessId": "en-witness", "blocks": [{"id": "heading", "text": "A heading"}]},
            "qualification": {"privateComparisonAllowed": True, "referenceSha256": "en-excerpt",
                              "witnessId": "en-witness"},
        }
        urdu = {
            "payload": {"language": "ur", "sourceAlignment": [{"sourceId": "a", "referenceIds": ["title"]}]},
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
        uncertainty = {"id": "verify-1", "sourceUnitId": "a", "locator": "edited",
                       "summary": "The antecedent remains ambiguous."}

        def review(name, language, rows, findings, witness=None):
            packet = artifact(name + "-packet", prepare.review_packet(release_id, rows, language, witness))
            result = artifact(name + "-result", {"checkedUnitIds": ["a"], "findings": findings})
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

        evidence = {
            "version": 1,
            "origin": {"kind": "imported", "artifact": origin, "alignment": origin,
                       "reuse": None, "alignmentSessionId": "alignment"},
            "reviews": [review("fidelity", "ar", units, [issue]),
                        review("english", "en", units, [], english),
                        review("urdu", "ur", units, [], urdu)],
            "resolutions": [
                {"findingId": "ar-1", "state": "corrected", "note": "Repaired the sense."},
                {"findingId": "verify-1", "state": "uncertain", "note": uncertainty["summary"]},
            ],
            "correction": {
                "sessionId": "editor",
                "input": artifact("edit-request", {"units": units, "findings": [issue]}),
                "output": artifact("edit", corrected),
            },
            "verification": [review("verify", "ar", [{**units[0], "english": "edited"}], [uncertainty])],
        }

        def validate():
            with patch.object(prepare.codex_host, "Session", side_effect=hosts.__getitem__):
                return prepare.reviewed_units(release_id, units, [], scope, evidence, Path(origin["path"]), None)

        final, visible = validate()
        self.assertEqual(final[0]["english"], "edited")
        self.assertEqual(visible["a"], [{"category": "translation", "summary": uncertainty["summary"]}])
        self.assertEqual(units[0]["english"], "draft")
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

        hosts["urdu"].rows.pop(1)
        with self.assertRaisesRegex(d.ReleaseError, "proof missing or repeated"):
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
