"""Regression checks for the standalone-to-cumulative projection boundary."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import bukhari_translation_release_v1 as release
from scripts import prepare_bukhari_standalone_release_v1 as bridge
from scripts import prepare_bukhari_translation_v1 as prepare
from scripts import release_distribution as d


class StandaloneProjectionTests(unittest.TestCase):
    def setUp(self):
        self.source = [
            {"sourceUnitId": "a", "arabic": "عنوان", "printedHadithNumber": None},
            {"sourceUnitId": "b", "arabic": "نص", "printedHadithNumber": 42},
            {"sourceUnitId": "c", "arabic": "تعليق", "printedHadithNumber": None},
        ]
        sections = ["Heading\n\n", "42\nNarrator's text.\n\n", "Compiler’s annotation.\n"]
        self.rows = [{
            "id": "unit-000001",
            "source": "عنوان\n\n42\nنص\n\nتعليق\n",
            "english": "".join(sections),
            "uncertainties": ["The original leaves this unstated."],
        }]
        self.alignment = [{
            "unitId": "unit-000001",
            "occurrences": [
                {"sourceUnitId": unit_id, "englishEnd": len("".join(sections[:i]).encode("utf-8"))}
                for i, unit_id in enumerate(("a", "b", "c"), 1)
            ],
            "uncertaintyTargets": ["c"],
        }]

    def project(self):
        return bridge.project_book(self.source, self.rows, self.alignment)

    def test_grouped_unit_preserves_accepted_text_and_uncertainty(self):
        projected, uncertainties = self.project()
        self.assertEqual([row["sourceUnitId"] for row in projected], ["a", "b", "c"])
        self.assertEqual([row["english"] for row in projected],
                         ["Heading", "Narrator's text.", "Compiler’s annotation."])
        self.assertEqual(uncertainties, {
            "a": [], "b": [],
            "c": [{"category": "translation", "summary": "The original leaves this unstated."}],
        })

    def test_inline_report_label_preserves_prose_and_grouped_boundaries(self):
        self.rows[0]["english"] = self.rows[0]["english"].replace("42\n", "42. ")
        for assignment in self.alignment[0]["occurrences"][1:]:
            assignment["englishEnd"] += 1

        projected, uncertainties = self.project()
        self.assertEqual([row["sourceUnitId"] for row in projected], ["a", "b", "c"])
        self.assertEqual([row["english"] for row in projected],
                         ["Heading", "Narrator's text.", "Compiler’s annotation."])
        self.assertEqual(uncertainties, {
            "a": [], "b": [],
            "c": [{"category": "translation", "summary": "The original leaves this unstated."}],
        })

    def test_inline_report_requires_exact_number_separator_and_prose(self):
        for segment in (b"43. Text", b"420. Text", b"042. Text", b"42.Text", b"42: Text",
                        b"42.\tText", b"42.  Text", b"42. \nText", b"42. "):
            with self.subTest(segment=segment):
                with self.assertRaisesRegex(d.ReleaseError, "English segment boundary"):
                    bridge.english_piece(segment, self.source[1])

    def test_wrong_source_label_order_or_note_target_holds_projection(self):
        original = self.rows[0]["source"]
        self.rows[0]["source"] = original.replace("42", "43")
        with self.assertRaisesRegex(d.ReleaseError, "Arabic and labels"):
            self.project()
        self.rows[0]["source"] = original

        segment = self.alignment[0]["occurrences"][1]
        segment["sourceUnitId"] = "c"
        with self.assertRaisesRegex(d.ReleaseError, "source order"):
            self.project()
        segment["sourceUnitId"] = "b"

        self.alignment[0]["uncertaintyTargets"] = ["missing"]
        with self.assertRaisesRegex(d.ReleaseError, "uncertainty"):
            self.project()

    def test_wrong_english_label_or_unassigned_bytes_holds_projection(self):
        original = self.rows[0]["english"]
        self.rows[0]["english"] = original.replace("42", "43")
        with self.assertRaisesRegex(d.ReleaseError, "English segment boundary"):
            self.project()
        self.rows[0]["english"] = original + "\n"
        with self.assertRaisesRegex(d.ReleaseError, "unassigned accepted English bytes"):
            self.project()

    def test_formula_matching_accepts_only_the_exact_source_attached_prefix(self):
        phrase = "سبح الله"
        cases = [
            ("وسبح الله", "He said (وسبح الله).", True),
            ("يسبح الله", "He said (يسبح الله).", True),
            ("وسبح الله", "He said (سبح الله).", True),
            ("سبح الله", "He said (وسبح الله).", False),
            ("يسبح الله", "He said (وسبح الله).", False),
            ("يسبح الله", "He said (سبح الله).", False),
            ("وسبح الله", "He said (موسبح الله).", False),
            ("موسبح الله", "He said (موسبح الله).", False),
            ("وسبح الله", "He said (وسبح اللهُ).", False),
        ]
        for arabic, english, accepted in cases:
            with self.subTest(arabic=arabic, english=english):
                start = arabic.index(phrase)
                source = [{"arabic": arabic, "formulaSpans": [{"start": start, "end": len(arabic)}]}]
                row = {"sourceOrdinal": 1, "sourceUnitId": "synthetic", "formulas": [phrase], "english": english}
                prefixes = bridge.frozen_formula_prefixes(source, [row])
                self.assertEqual(not bridge.formula_findings([row], prefixes), accepted)

    def test_attached_formula_still_needs_every_occurrence_in_source_order(self):
        arabic = "وسبح الله ثم رضي الله ثم وسبح الله"
        phrases = ("سبح الله", "رضي الله", "سبح الله")
        first, second, third = arabic.index(phrases[0]), arabic.index(phrases[1]), arabic.rindex(phrases[2])
        source = [{"arabic": arabic, "formulaSpans": [
            {"start": offset, "end": offset + len(phrase)}
            for offset, phrase in zip((first, second, third), phrases, strict=True)
        ]}]
        row = {"sourceOrdinal": 1, "sourceUnitId": "synthetic", "formulas": phrases}
        prefixes = bridge.frozen_formula_prefixes(source, [row])
        for english, accepted in [
            ("(وسبح الله), then (رضي الله), then (وسبح الله).", True),
            ("(رضي الله), then (وسبح الله), then (وسبح الله).", False),
            ("(وسبح الله), then (رضي الله).", False),
        ]:
            with self.subTest(english=english):
                self.assertEqual(not bridge.formula_findings([{**row, "english": english}], prefixes), accepted)

    def test_formula_source_review_binds_receipt_and_excludes_only_exact_flagged_spans(self):
        row = {"sourceOrdinal": 1, "sourceUnitId": "a", "formulas": ["أ", "ب"], "english": "Text (أ)."}
        frozen = [{"formulaSpans": [{"start": 0, "end": 1}, {"start": 2, "end": 3}]}]
        findings = bridge.formula_findings([row], {"a": ["", ""]})
        packet = {"version": 1, "releaseId": "synthetic", "units": [{**row, **frozen[0]}]}
        report = {"checkedUnitIds": ["a"], "exclusions": [
            {"sourceUnitId": "a", "formulaIndex": 1, "rationale": "A synthetic narrative verb."},
        ]}
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            input_path, output_path, receipt_path = (root / name for name in ("input", "output", "receipt"))
            input_path.write_text(json.dumps(packet), encoding="utf-8")
            output_path.write_text(json.dumps(report), encoding="utf-8")
            receipt_path.write_text(json.dumps({
                "sessionId": "reviewer", "input": {"path": str(input_path), "sha256": d.sha(input_path.read_bytes())},
                "output": {"path": str(output_path), "sha256": d.sha(output_path.read_bytes())}, "hostProof": {},
            }), encoding="utf-8")
            with patch.object(prepare, "private_path", side_effect=Path), patch.object(prepare, "validate_host_proof"):
                excluded = bridge.classify_formula_spans(receipt_path, "synthetic", frozen, [row], findings, set())
                self.assertEqual(bridge.applicable_formulas(row, excluded)["formulas"], ["أ"])
                self.assertEqual(row["formulas"], ["أ", "ب"])
                with self.assertRaisesRegex(d.ReleaseError, "exact release"):
                    bridge.classify_formula_spans(receipt_path, "wrong", frozen, [row], findings, set())
                with self.assertRaisesRegex(d.ReleaseError, "flagged occurrences"):
                    bridge.classify_formula_spans(receipt_path, "synthetic", frozen, [row], {}, set())

    def test_new_scope_requires_exact_predecessor_and_every_new_division(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "release/proposals").mkdir(parents=True)
            predecessor = {"releaseId": "previous", "records": [{"scope": "first source division"}]}
            source = {
                "sourceDivisions": [{"number": i, "startOrdinal": i, "endOrdinal": i} for i in range(1, 4)],
                "sourceUnits": [{"printedHadithNumber": None} for _ in range(3)],
            }
            scope = {
                "title": "Synthetic",
                "scopeDescription": "A synthetic complete-division successor.",
                "fromDivision": 2,
                "throughDivision": 3,
                "predecessorReleaseId": "previous",
                "predecessorRecordsSha256": d.sha(d.canonical(predecessor["records"][0]) + b"\n"),
                "numberedReportCount": 0,
                "standaloneManifestSha256": {"2": d.sha(b"second"), "3": d.sha(b"third")},
                "standaloneTemplateRevision": "b" * 40,
            }

            def save(location, value):
                (root / location).write_text(json.dumps(value), encoding="utf-8")

            def lookup():
                save(release.POLICY, {"version": 1, "scopes": {"successor": scope}, "admitted": {}})
                return release.source_scope("successor")

            save(release.SOURCE, source)
            save("release/proposals/previous.json", predecessor)
            with patch.object(release, "ROOT", root):
                self.assertEqual(lookup()[2], source["sourceUnits"])
                wrong = scope["standaloneManifestSha256"].pop("2")
                with self.assertRaisesRegex(d.ReleaseError, "each new source division"):
                    lookup()
                scope["fromDivision"] = 3
                with self.assertRaisesRegex(d.ReleaseError, "predecessor across"):
                    lookup()
                scope["standaloneManifestSha256"]["2"] = wrong


if __name__ == "__main__":
    unittest.main()
