"""Targeted regressions for translation-only stage and distribution boundaries."""

from pathlib import Path
from tempfile import TemporaryDirectory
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
        scope = {"minimumReferenceLanguages": 2, "draftOrigin": "imported",
                 "draftArtifactSha256": origin["sha256"]}
        issue = {"id": "ar-1", "sourceUnitId": "a", "locator": "draft", "summary": "Fix the sense."}
        uncertainty = {"id": "verify-1", "sourceUnitId": "a", "locator": "edited",
                       "summary": "The antecedent remains ambiguous."}

        def review(name, language, rows, findings, witness=None):
            return {
                "sessionId": name,
                "input": artifact(name + "-packet", prepare.review_packet(release_id, rows, language, witness)),
                "output": artifact(name + "-result", {"checkedUnitIds": ["a"], "findings": findings}),
            }

        evidence = {
            "version": 1,
            "origin": {"kind": "imported", "artifact": origin, "alignment": origin,
                       "reuse": None, "alignmentSessionId": "alignment"},
            "reviews": [review("fidelity", "ar", units, [issue]),
                        review("english", "en", units, [], ["witness in English"]),
                        review("urdu", "ur", units, [], ["دوسری عبارت"])],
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
        evidence["reviews"].pop()
        with self.assertRaisesRegex(d.ReleaseError, "complete multilingual"):
            validate()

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
