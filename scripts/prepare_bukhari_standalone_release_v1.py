"""Project accepted standalone deliveries into the existing cumulative release contract."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import bukhari_translation_release_v1 as release
from scripts import prepare_bukhari_translation_v1 as prepare
from scripts import release_distribution as d


def command(root, *args):
    return subprocess.run(args, cwd=root, check=True, encoding="utf-8", stdout=subprocess.PIPE).stdout.strip()


def template_revision(root):
    d.require(not command(root, "git", "status", "--porcelain", "--untracked-files=no"),
              "use a clean tracked template checkout to authenticate packages")
    revision = command(root, "git", "rev-parse", "HEAD")
    d.hexsha(revision, 40)
    return revision


def accepted_package(template, run, expected_manifest):
    scope_path = prepare.private_path(run / "scope.json")
    d.require(d.read(scope_path)["witnessLanguages"] == ["en", "ur"],
              "accepted standalone run must bind the English and Urdu reviews")
    verified = json.loads(command(
        template, sys.executable, "scripts/standalone_translation.py", "validate",
        "--run", str(run), "--source", str(prepare.private_path(run / "source.txt")),
    ))
    package = prepare.private_path(verified["package"])
    d.require(verified["manifestSha256"] == expected_manifest and package.is_relative_to(run),
              "registered accepted standalone package required")
    manifest_path = prepare.private_path(package / "manifest.json")
    manifest_raw = manifest_path.read_bytes()
    d.require(d.sha(manifest_raw) == expected_manifest, "standalone manifest changed")
    manifest = json.loads(manifest_raw, object_pairs_hook=d.pairs)
    d.require(manifest["sourceLanguage"] == "ar", "Arabic authority required")
    raw = prepare.private_path(package / "units.jsonl").read_bytes()
    d.require({"bytes": len(raw), "sha256": d.sha(raw)} == manifest["files"]["units.jsonl"],
              "standalone unit bytes changed")
    rows = [json.loads(line, object_pairs_hook=d.pairs) for line in raw.splitlines()]
    return rows, {"manifest": str(manifest_path), "manifestSha256": expected_manifest}


def source_piece(row):
    number = row["printedHadithNumber"]
    return row["arabic"] if number is None else f"{number}\n{row['arabic']}"


def english_piece(raw, row):
    segment = raw.decode("utf-8").strip()
    number = row["printedHadithNumber"]
    if number is not None:
        match = re.match(rf"{number}(?:[ \t]*\r?\n+|\. (?=\S))", segment)
        d.require(match is not None, "exact printed report label required at the English segment boundary")
        segment = segment[match.end():].strip()
    d.text(segment)
    return segment


def project_book(source, rows, alignment):
    d.require(isinstance(alignment, list) and len(rows) == len(alignment),
              "alignment must cover every standalone unit in order")
    projected, uncertainties = [], {}
    offset = 0
    for unit, group in zip(rows, alignment, strict=True):
        d.closed(group, "unitId occurrences uncertaintyTargets", "standalone alignment group")
        d.require(group["unitId"] == unit["id"] and isinstance(group["occurrences"], list)
                  and group["occurrences"], "ordered nonempty standalone occurrence groups required")
        count = len(group["occurrences"])
        expected = source[offset:offset + count]
        d.require(len(expected) == count, "alignment exceeds the frozen division")
        actual_arabic = unit["source"].split()
        frozen_arabic = "\n".join(map(source_piece, expected)).split()
        d.require(actual_arabic == frozen_arabic, "standalone Arabic and labels differ from the frozen occurrences")
        offset += count

        targets = group["uncertaintyTargets"]
        ids = {row["sourceUnitId"] for row in expected}
        d.require(isinstance(targets, list) and len(targets) == len(unit["uncertainties"])
                  and all(isinstance(target, str) and target in ids for target in targets),
                  "each accepted uncertainty needs an occurrence in its own unit")
        for unit_id in ids:
            uncertainties[unit_id] = []
        for target, note in zip(targets, unit["uncertainties"], strict=True):
            uncertainties[target].append({"category": "translation", "summary": note})

        raw = unit["english"].encode("utf-8")
        start = 0
        for assignment, row in zip(group["occurrences"], expected, strict=True):
            d.closed(assignment, "sourceUnitId englishEnd", "standalone occurrence boundary")
            end = assignment["englishEnd"]
            d.require(assignment["sourceUnitId"] == row["sourceUnitId"]
                      and type(end) is int and start < end <= len(raw),
                      "exact source order and contiguous English boundaries required")
            d.require(end == len(raw) or raw[end - 1:end] in (b"\n", b"\r", b" ", b"\t"),
                      "English boundaries must fall between text segments")
            projected.append({**row, "english": english_piece(raw[start:end], row)})
            start = end
        d.require(start == len(raw), "unassigned accepted English bytes")
    d.require(offset == len(source), "standalone alignment omitted frozen occurrences")
    return projected, uncertainties



def apply_supplemental_review(review_path, release_id, packages, projected, uncertainties):
    receipt = d.read(review_path)
    d.closed(receipt, "sessionId input output hostProof", "supplemental uncertainty receipt")
    input_path = prepare.read_bound(receipt["input"])
    report_path = prepare.read_bound(receipt["output"])
    prepare.validate_host_proof(receipt["sessionId"], input_path, receipt["input"]["sha256"],
                                report_path, receipt["output"]["sha256"], receipt["hostProof"])
    packet = d.read(input_path)
    d.closed(packet, "version releaseId baselineManifestSha256 trialUnitsSha256 units",
             "supplemental uncertainty packet")
    d.require(type(packet["version"]) is int and packet["version"] == 1 and packet["releaseId"] == release_id,
              "supplemental uncertainty review is for another release")
    baseline = packet["baselineManifestSha256"]
    matching = [item["division"] for item in packages if item["manifestSha256"] == baseline]
    d.require(len(matching) == 1, "supplemental uncertainty review requires its exact baseline package")
    d.require(isinstance(packet["trialUnitsSha256"], list) and packet["trialUnitsSha256"],
              "supplemental uncertainty review must bind its lead inputs")
    for digest in packet["trialUnitsSha256"]:
        d.hexsha(digest)

    frozen = d.read(release.ROOT / release.SOURCE)["sourceDivisions"][matching[0] - 1]
    baseline_rows = {
        row["sourceUnitId"]: row for row in projected
        if frozen["startOrdinal"] <= row["sourceOrdinal"] <= frozen["endOrdinal"]
    }
    checked = {}
    d.require(isinstance(packet["units"], list) and packet["units"], "supplemental review needs checked occurrences")
    for row in packet["units"]:
        d.closed(row, "sourceUnitId arabic english trialNotes", "supplemental review occurrence")
        unit_id = row["sourceUnitId"]
        d.require(unit_id in baseline_rows and unit_id not in checked
                  and row["arabic"] == baseline_rows[unit_id]["arabic"]
                  and row["english"] == baseline_rows[unit_id]["english"],
                  "supplemental uncertainty review differs from the accepted baseline")
        checked[unit_id] = baseline_rows[unit_id]["sourceOrdinal"]
    d.require(list(checked.values()) == sorted(checked.values()), "supplemental review reordered source occurrences")

    report = d.read(report_path)
    d.closed(report, "checkedUnitIds findings notes", "supplemental uncertainty report")
    d.require(report["checkedUnitIds"] == list(checked) and report["findings"] == []
              and isinstance(report["notes"], list),
              "supplemental uncertainty review omitted coverage or found an actionable defect")
    for note in report["notes"]:
        d.closed(note, "sourceUnitId summary", "supplemental uncertainty")
        unit_id = note["sourceUnitId"]
        d.require(unit_id in checked, "supplemental uncertainty outside reviewed baseline")
        d.text(note["summary"])
        entry = {"category": "translation", "summary": note["summary"]}
        d.require(entry not in uncertainties[unit_id], "duplicate uncertainty")
        uncertainties[unit_id].append(entry)

def frozen_formula_prefixes(authority_units, rows):
    prefixes = {}
    for row in rows:
        original = authority_units[row["sourceOrdinal"] - 1]
        arabic = original["arabic"]
        variants = []
        for span in original["formulaSpans"]:
            # A frozen span can begin just after a coordinating wāw or an imperfect yāʾ.
            before = arabic[:span["start"]]
            prefix = before[-1:]
            variants.append(prefix if prefix in ("و", "ي") and not re.search(r"[\w\u064b-\u065f\u0670][وي]$", before) else "")
        prefixes[row["sourceUnitId"]] = variants
    return prefixes


def formula_findings(projected, prefixes):
    findings = {}
    for row in projected:
        unit_id = row["sourceUnitId"]
        try:
            prepare.validate_formulas(row, prefixes[unit_id])
        except d.ReleaseError:
            finding_id = "frozen-formula-" + unit_id
            findings[finding_id] = {
                "id": finding_id,
                "sourceUnitId": unit_id,
                "locator": "Frozen source formula sequence",
                "summary": "Check each attested formula against the Arabic and restore missing, "
                           "changed or misplaced wording at the corresponding location.",
            }
    return findings


def classify_formula_spans(path, release_id, authority_units, projected, findings, sessions):
    receipt = d.read(path)
    d.closed(receipt, "sessionId input output hostProof", "source span classification receipt")
    input_path = prepare.read_bound(receipt["input"])
    output_path = prepare.read_bound(receipt["output"])
    prepare.validate_host_proof(
        receipt["sessionId"], input_path, receipt["input"]["sha256"],
        output_path, receipt["output"]["sha256"], receipt["hostProof"],
    )
    sessions.add(receipt["sessionId"])
    packet = d.read(input_path)
    d.closed(packet, "version releaseId units", "source span classification packet")
    d.require(type(packet["version"]) is int and packet["version"] == 1 and packet["releaseId"] == release_id,
              "source span classification requires the exact release")
    ids = [row["sourceUnitId"] for row in packet["units"]]
    flagged = {finding["sourceUnitId"] for finding in findings.values()}
    expected = [{**row, "formulaSpans": authority_units[row["sourceOrdinal"] - 1]["formulaSpans"]}
                for row in projected if row["sourceUnitId"] in ids]
    d.require(ids and set(ids) <= flagged and packet["units"] == expected,
              "source span classification must bind exact and ordered flagged occurrences")

    report = d.read(output_path)
    d.closed(report, "checkedUnitIds exclusions", "source span classification report")
    d.require(report["checkedUnitIds"] == ids and isinstance(report["exclusions"], list) and report["exclusions"],
              "independent source span classification omitted coverage or exclusions")
    span_counts = {row["sourceUnitId"]: len(row["formulaSpans"]) for row in expected}
    excluded = {}
    for item in report["exclusions"]:
        d.closed(item, "sourceUnitId formulaIndex rationale", "qualified non-formula span")
        unit_id = item["sourceUnitId"]
        index = item["formulaIndex"]
        d.require(unit_id in span_counts and type(index) is int and 0 <= index < span_counts[unit_id],
                  "non-formula classification must identify one exact frozen span")
        found = excluded.setdefault(unit_id, set())
        d.require(index not in found, "duplicate source span classification")
        d.text(item["rationale"])
        found.add(index)
    return excluded


def applicable_formulas(row, excluded):
    return {**row, "formulas": [formula for index, formula in enumerate(row["formulas"])
                               if index not in excluded.get(row["sourceUnitId"], ())]}


def apply_formula_correction(path, release_id, projected, uncertainties, findings, changed, excluded, sessions):
    receipts = d.read(path)
    d.closed(receipts, "version correction verification", "standalone formula correction")
    d.require(type(receipts["version"]) is int and receipts["version"] == 1,
              "unsupported standalone formula correction version")
    correction = receipts["correction"]
    d.closed(correction, "sessionId input output hostProof", "authenticated formula correction")
    packet = d.read(prepare.read_bound(correction["input"]))
    selected = {row["sourceUnitId"] for row in packet["units"]}
    initially_flagged = {finding["sourceUnitId"] for finding in findings.values()}
    d.require(selected in (changed, initially_flagged),
              "author input must cover the exact current or pre-classification findings")
    revised = prepare.apply_correction(correction, projected, findings, changed, sessions)
    review_rows = [{**applicable_formulas(row, excluded), "uncertainties": uncertainties[row["sourceUnitId"]]}
                   for row in revised if row["sourceUnitId"] in changed]
    language, ids, open_findings, _ = prepare.read_review(
        receipts["verification"], release_id, review_rows, sessions, set(),
    )
    d.require(language == "ar" and ids == [row["sourceUnitId"] for row in review_rows]
              and not open_findings, "corrected standalone rows require complete fresh Arabic verification")
    return revised


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", required=True)
    parser.add_argument("--authority", type=Path, required=True)
    parser.add_argument("--template", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--supplemental-review", type=Path)
    parser.add_argument("--formula-source-review", type=Path)
    formula_options = parser.add_mutually_exclusive_group()
    formula_options.add_argument("--formula-packet", type=Path)
    formula_options.add_argument("--formula-correction", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()

    authority = prepare.private_path(args.authority)
    source, scope, previous = prepare.source_rows(authority, args.release)
    d.require("standaloneManifestSha256" in scope, "standalone release scope required")
    input_path = prepare.private_path(args.inputs)
    input_raw = input_path.read_bytes()
    inputs = json.loads(input_raw, object_pairs_hook=d.pairs)
    d.closed(inputs, "version books", "standalone preparation inputs")
    divisions = list(range(scope["fromDivision"], scope["throughDivision"] + 1))
    d.require(type(inputs["version"]) is int and inputs["version"] == 1 and isinstance(inputs["books"], list)
              and len(inputs["books"]) == len(divisions), "exact registered standalone book group required")

    revision = template_revision(args.template)
    d.require(revision == scope["standaloneTemplateRevision"], "registered standalone template revision required")
    frozen = d.read(release.ROOT / release.SOURCE)["sourceDivisions"]
    start = source[0]["sourceOrdinal"]
    projected, uncertainties, packages = [], {}, []
    for division, book in zip(divisions, inputs["books"], strict=True):
        d.closed(book, "division run alignment", "standalone book group")
        d.require(type(book["division"]) is int and book["division"] == division, "standalone division order changed")
        run = prepare.private_path(book["run"])
        rows, package_binding = accepted_package(args.template, run, scope["standaloneManifestSha256"][str(division)])
        span = frozen[division - 1]
        left, right = span["startOrdinal"] - start, span["endOrdinal"] - start + 1
        records, notes = project_book(source[left:right], rows, book["alignment"])
        projected.extend(records)
        uncertainties.update(notes)
        packages.append({"division": division, **package_binding})
    d.require(template_revision(args.template) == revision, "template revision changed during authentication")

    supplemental = None
    if args.supplemental_review:
        path = prepare.private_path(args.supplemental_review)
        apply_supplemental_review(path, args.release, packages, projected, uncertainties)
        supplemental = d.sha(path.read_bytes())

    authority_units = d.read(authority)["units"]
    prefixes = frozen_formula_prefixes(authority_units, projected)
    findings = formula_findings(projected, prefixes)
    sessions, excluded, formula_evidence = set(), {}, {}
    if args.formula_source_review:
        source_review = prepare.private_path(args.formula_source_review)
        excluded = classify_formula_spans(source_review, args.release, authority_units, projected, findings, sessions)
        formula_evidence["formulaSourceReviewSha256"] = d.sha(source_review.read_bytes())

    applicable_prefixes = {
        unit_id: [prefix for index, prefix in enumerate(variants) if index not in excluded.get(unit_id, ())]
        for unit_id, variants in prefixes.items()
    }
    applicable_rows = [applicable_formulas(row, excluded) for row in projected]
    applicable_findings = formula_findings(applicable_rows, applicable_prefixes) if excluded else findings
    if args.formula_packet:
        d.require(applicable_findings, "no formula findings need a correction packet")
        changed = {finding["sourceUnitId"] for finding in applicable_findings.values()}
        prepare.write_new(args.formula_packet, {
            "units": [row for row in projected if row["sourceUnitId"] in changed],
            "findings": list(applicable_findings.values()),
        })
        return
    d.require(bool(applicable_findings) == bool(args.formula_correction),
              "verified correction is required exactly when the projected rows have formula findings")
    if applicable_findings:
        correction_path = prepare.private_path(args.formula_correction)
        changed = {finding["sourceUnitId"] for finding in applicable_findings.values()}
        revised = apply_formula_correction(
            correction_path, args.release, projected, uncertainties, findings, changed, excluded, sessions,
        )
        applicable_rows = [applicable_formulas(row, excluded) for row in revised]
        formula_evidence["formulaCorrectionSha256"] = d.sha(correction_path.read_bytes())

    proposal = prepare.make_proposal(
        args.release, scope, previous, applicable_rows, uncertainties, "standalone",
        formula_prefixes=applicable_prefixes,
    )
    config = d.read(release.ROOT / release.CONFIG)
    schema, _ = d.load_contract(release.ROOT, config)
    d.validate_proposal(proposal, config, schema, prepare.PrivateCandidate)
    prepare.write_new(args.out, proposal)
    prepare.write_new(args.evidence, {
        "version": 1,
        "releaseId": args.release,
        "templateRevision": revision,
        "authoritySha256": d.sha(prepare.private_path(args.authority).read_bytes()),
        "inputsSha256": d.sha(input_raw),
        "supplementalReviewSha256": supplemental,
        **formula_evidence,
        "packages": packages,
        "predecessorRecordsSha256": scope["predecessorRecordsSha256"],
        "proposalSha256": d.digest(proposal),
        "schemaSha256": d.digest(schema),
        "occurrences": len(projected),
    })


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print("standalone release preparation failed: " + str(exc), file=sys.stderr)
        sys.exit(1)
