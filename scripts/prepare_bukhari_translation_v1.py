"""Validate and package a private, independently reviewed translation draft."""

import argparse
from collections import defaultdict
from pathlib import Path
import json
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import bukhari_translation_release_v1 as release
from scripts import release_distribution as d
from scripts import translation_run_host_v1 as codex_host


def source_rows(authority_path, release_id):
    frozen, scope, units, _, predecessor, _ = release.source_scope(release_id)
    d.require(d.sha(authority_path.read_bytes()) == frozen["authoritySha256"],
              "exact frozen Arabic authority required")
    authority = d.read(authority_path)["units"]
    inherited = len(predecessor["records"])
    rows = []
    for unit in units[inherited:]:
        original = authority[unit["sourceOrdinal"] - 1]
        arabic = original["arabic"]
        d.require(original["id"] == unit["sourceUnitId"] and original["kind"] == unit["kind"]
                  and d.sha(arabic.encode("utf-8")) == unit["arabicSha256"],
                  "exact Arabic occurrence required")
        formulas = [arabic[span["start"]:span["end"]] for span in original["formulaSpans"]]
        rows.append({**unit, "arabic": arabic, "formulas": formulas})
    return rows, scope, predecessor


def english_by_id(rows):
    d.require(isinstance(rows, list), "ordered translation rows required")
    result = {}
    for row in rows:
        d.closed(row, "sourceUnitId english", "aligned translation")
        d.text(row["sourceUnitId"])
        d.text(row["english"])
        d.require(row["sourceUnitId"] not in result, "duplicate aligned occurrence")
        result[row["sourceUnitId"]] = row["english"]
    return result


def aligned_units(source, draft, reuse):
    expected = [row["sourceUnitId"] for row in source]
    inherited = english_by_id(reuse)
    incoming = english_by_id(draft)
    d.require(list(inherited) == [unit_id for unit_id in expected if unit_id in inherited]
              and list(incoming) == [unit_id for unit_id in expected if unit_id not in inherited],
              "exact ordered draft and inherited occurrence coverage required")
    combined = {**incoming, **inherited}
    return [{**row, "english": combined[row["sourceUnitId"]]} for row in source]


def private_path(path):
    runtime = (release.ROOT / ".runtime").resolve()
    path = Path(path).resolve()
    d.require(path.is_relative_to(runtime) and path != runtime,
              "lean production artifacts must stay in private .runtime")
    return path


def read_bound(ref):
    d.closed(ref, "path sha256", "private artifact binding")
    d.hexsha(ref["sha256"])
    path = private_path(ref["path"])
    d.require(d.sha(path.read_bytes()) == ref["sha256"], "private artifact checksum mismatch")
    return path


def review_packet(release_id, units, language, reference=None):
    d.require(re.fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]+)*", language), "invalid language code")
    d.require((language == "ar") == (reference is None) and not language.startswith("ar-"),
              "reference must match review language")
    return {
        "version": 1, "releaseId": release_id, "language": language,
        "units": units, "reference": reference,
    }


def validate_witness(scope, language, witness, ids):
    d.closed(witness, "payload qualification", "qualified witness")
    registered = scope["qualifiedWitnesses"].get(language)
    d.require(registered is not None, "witness language not qualified for this scope")
    payload, qualification = witness["payload"], witness["qualification"]
    d.require(d.digest(payload) == registered["payloadSha256"]
              and d.digest(qualification) == registered["qualificationSha256"],
              "witness payload or qualification differs from reviewed binding")
    if "locationsByUnit" in payload:
        d.require(qualification["privateComparisonAllowed"] is True
                  and qualification["referenceSha256"] == payload["excerpt"]["sha256"]
                  and qualification["witnessId"] == payload["witnessId"],
                  "private English comparison qualification mismatch")
        blocks = {row["id"] for row in payload["blocks"] if row["text"].strip()}
        coverage = {unit_id for unit_id, locators in payload["locationsByUnit"].items()
                    if locators and all(locator in blocks for locator in locators)}
    else:
        d.require(payload["language"] == language
                  and any(entry["language"] == language for entry in qualification["witnesses"].values()),
                  "reference alignment language mismatch")
        coverage = {row["sourceId"] for row in payload["sourceAlignment"] if row["referenceIds"]}
    d.require(set(ids) <= coverage, "qualified witness does not cover every reviewed occurrence")


def tool_processes(session, turn):
    calls = set()
    for kind, item in session.rows:
        if kind != "response_item" or codex_host.turn_of(item) != turn:
            continue
        if item.get("type") == "custom_tool_call" and item.get("name") == "exec":
            calls.add(item["call_id"])
        if item.get("type") != "custom_tool_call_output" or item.get("call_id") not in calls:
            continue
        for content in item["output"]:
            try:
                process = codex_host.parse(content["text"])
            except (KeyError, TypeError, ValueError):
                continue
            if isinstance(process, dict) and process.get("exit_code") == 0:
                yield process


def validate_host_proof(session_id, input_path, input_digest, output_path, output_digest, proof_ref):
    proof_path = read_bound(proof_ref)
    proof = d.read(proof_path)
    d.require(proof["threadId"] == session_id and private_path(proof["inputPath"]) == input_path
              and proof["inputSha256"] == input_digest and private_path(proof["outputPath"]) == output_path
              and proof["outputSha256"] == output_digest, "worker proof does not bind the exact review")
    session = codex_host.Session(session_id)
    turn = next(iter(session.turns))
    d.require(session.spawn and any(kind == "event_msg" and item.get("type") == "task_complete"
                                    and item.get("turn_id") == turn for kind, item in session.rows),
              "completed initial independent worker turn required")
    matches = 0
    for process in tool_processes(session, turn):
        for line in process.get("output", "").splitlines():
            try:
                ledger = json.loads(line)
            except ValueError:
                continue
            if not isinstance(ledger, dict) or ledger.get("threadId") != session_id:
                continue
            if (ledger.get("reportSha256") == output_digest
                and ledger.get("receiptSha256") == proof_ref["sha256"]
                and private_path(ledger["report"]) == output_path
                and private_path(ledger["receipt"]) == proof_path):
                matches += 1
    d.require(matches == 1, "exact review and proof missing or repeated in the worker host result")


def read_review(receipt, release_id, units, used_sessions, used_outputs):
    d.closed(receipt, "sessionId input output hostProof", "execution receipt")
    session = receipt["sessionId"]
    d.text(session)
    d.require(session not in used_sessions, "independent review session required")
    used_sessions.add(session)
    input_path = read_bound(receipt["input"])
    output_path = read_bound(receipt["output"])
    d.require(output_path not in used_outputs, "review verdict path reused across sessions")
    used_outputs.add(output_path)
    validate_host_proof(session, input_path, receipt["input"]["sha256"],
                        output_path, receipt["output"]["sha256"], receipt["hostProof"])
    packet = d.read(input_path)
    result = d.read(output_path)
    d.closed(packet, "version releaseId language units reference", "review input")
    d.closed(result, "checkedUnitIds findings", "review result")
    ids = [row["sourceUnitId"] for row in packet["units"]]
    wanted = [row for row in units if row["sourceUnitId"] in set(ids)]
    d.require(ids and packet == review_packet(release_id, wanted, packet["language"], packet["reference"])
              and result["checkedUnitIds"] == ids, "review input or explicit occurrence coverage mismatch")
    d.require(isinstance(result["findings"], list), "findings list required")
    for finding in result["findings"]:
        d.closed(finding, "id sourceUnitId locator summary", "review finding")
        for key in ("id", "locator", "summary"):
            d.text(finding[key])
        d.require(finding["sourceUnitId"] in ids, "finding outside reviewed occurrence coverage")
    return packet["language"], ids, result["findings"], packet["reference"]


def apply_correction(correction, units, findings, corrected, sessions, allowed_session=None):
    fields = "sessionId input output hostProof" if "hostProof" in correction else "sessionId input output"
    d.closed(correction, fields, "correction receipt")
    d.text(correction["sessionId"])
    d.require(correction["sessionId"] not in sessions - {allowed_session},
              "correction must preserve independent review")
    sessions.add(correction["sessionId"])
    input_path = read_bound(correction["input"])
    output_path = read_bound(correction["output"])
    if "hostProof" in correction:
        validate_host_proof(correction["sessionId"], input_path, correction["input"]["sha256"],
                            output_path, correction["output"]["sha256"], correction["hostProof"])
    correction_input = d.read(input_path)
    d.closed(correction_input, "units findings", "targeted correction input")
    selected = {row["sourceUnitId"] for row in correction_input["units"]}
    flagged = {finding["sourceUnitId"] for finding in findings.values()}
    d.require(corrected and corrected <= selected <= flagged
              and correction_input["units"] == [row for row in units if row["sourceUnitId"] in selected]
              and correction_input["findings"] == [finding for finding in findings.values()
                                                   if finding["sourceUnitId"] in selected],
              "correction input must bind exact flagged source, English and findings")
    edits = english_by_id(d.read(output_path))
    d.require(list(edits) == [row["sourceUnitId"] for row in units if row["sourceUnitId"] in corrected],
              "targeted correction must cover only marked occurrences in source order")
    revised = []
    for row in units:
        unit_id = row["sourceUnitId"]
        if unit_id in edits:
            d.require(edits[unit_id] != row["english"], "marked correction did not change translation")
        revised.append({**row, "english": edits.get(unit_id, row["english"])})
    return revised


def reviewed_units(release_id, units, scope, evidence, draft_path, reuse_path):
    fields = "version origin reviews resolutions correction verification"
    d.closed(evidence, fields + (" retry" if "retry" in evidence else ""), "lean review file")
    retry = evidence.get("retry")
    d.require(type(evidence["version"]) is int and evidence["version"] == 1, "lean review version")
    origin = evidence["origin"]
    d.closed(origin, "kind artifact alignment reuse alignmentSessionId", "draft provenance")
    d.require(origin["kind"] == scope["draftOrigin"], "declare actual draft origin")
    d.text(origin["alignmentSessionId"])
    read_bound(origin["artifact"])
    if scope["draftArtifactSha256"] is not None:
        d.require(origin["artifact"]["sha256"] == scope["draftArtifactSha256"],
                  "registered original draft artifact mismatch")
    d.require(read_bound(origin["alignment"]) == draft_path, "review alignment artifact drift")
    d.require((read_bound(origin["reuse"]) if origin["reuse"] else None) == reuse_path,
              "historical English reuse binding differs")
    reviewed = defaultdict(set)
    findings = {}
    alignment_session = origin["alignmentSessionId"]
    sessions = {alignment_session}
    outputs = set()
    expected = {row["sourceUnitId"] for row in units}
    for receipt in evidence["reviews"]:
        language, ids, new_findings, reference = read_review(receipt, release_id, units, sessions, outputs)
        if reference is not None:
            d.require(reviewed["ar"] == expected, "complete Arabic-first review required")
            validate_witness(scope, language, reference, ids)
        d.require(reviewed[language].isdisjoint(ids), "overlapping accepted review coverage")
        reviewed[language].update(ids)
        for finding in new_findings:
            d.require(finding["id"] not in findings, "duplicate review finding ID")
            findings[finding["id"]] = finding
    reference_languages = {language.split("-", 1)[0] for language in reviewed if language != "ar"}
    d.require(reviewed["ar"] == expected and "en" in reference_languages
              and len(reference_languages) >= scope["minimumReferenceLanguages"]
              and all(ids == expected for ids in reviewed.values()), "complete multilingual review coverage required")

    resolved = set()
    corrected = set()
    verification_notes = {}
    uncertainties = defaultdict(list)
    for note in evidence["resolutions"]:
        d.closed(note, "findingId state note", "finding resolution")
        ident = note["findingId"]
        d.require(ident not in resolved and ident not in verification_notes, "duplicate finding resolution")
        d.text(note["note"])
        state = note["state"]
        d.require(state in ("corrected", "dismissed", "uncertain"), "invalid finding disposition")
        if ident not in findings:
            d.require(state == "uncertain" or (state == "corrected" and retry is not None),
                      "an unresolved verification finding must be disclosed or corrected in a verified retry")
            verification_notes[ident] = note
            continue
        resolved.add(ident)
        unit_id = findings[ident]["sourceUnitId"]
        if state == "corrected":
            corrected.add(unit_id)
        if state == "uncertain":
            uncertainties[unit_id].append({"category": "translation", "summary": note["note"]})
    d.require(resolved == findings.keys(), "undisposed review finding")

    correction = evidence["correction"]
    if correction is None:
        d.require(not corrected and not evidence["verification"] and not verification_notes and retry is None,
                  "missing correction or unexpected verification")
        return units, uncertainties
    revised = apply_correction(correction, units, findings, corrected, sessions, alignment_session)
    targets = [row for row in revised if row["sourceUnitId"] in corrected]
    checked = set()
    disposed = set()
    retry_findings = {}
    for receipt in evidence["verification"]:
        language, ids, remaining, _ = read_review(receipt, release_id, targets, sessions, outputs)
        d.require(language == "ar" and checked.isdisjoint(ids),
                  "corrected English needs independent Arabic verification")
        for finding in remaining:
            ident = finding["id"]
            d.require(ident in verification_notes and ident not in disposed,
                      "remaining verification finding needs correction or explicit disclosure")
            disposed.add(ident)
            note = verification_notes[ident]
            if note["state"] == "corrected":
                retry_findings[ident] = finding
            else:
                visible = {"category": "translation", "summary": note["note"]}
                entries = uncertainties[finding["sourceUnitId"]]
                if visible not in entries:
                    entries.append(visible)
        checked.update(ids)
    d.require(checked == corrected and disposed == verification_notes.keys(),
              "corrected occurrence verification or uncertainty disclosure incomplete")

    d.require(bool(retry_findings) == (retry is not None), "retry has no corresponding verification finding")
    if retry is not None:
        d.closed(retry, "correction verification", "targeted verification retry")
        d.require("hostProof" in retry["correction"], "retry requires an observed correction result")
        retried = {finding["sourceUnitId"] for finding in retry_findings.values()}
        revised = apply_correction(retry["correction"], revised, retry_findings, retried, sessions)
        superseded = [row for row in revised if row["sourceUnitId"] in retried]
        language, ids, remaining, _ = read_review(retry["verification"], release_id, superseded, sessions, outputs)
        d.require(language == "ar" and set(ids) == retried and not remaining,
                  "retried occurrences must pass fresh Arabic verification")
    return revised, uncertainties


def validate_formulas(row, source_prefixes=None):
    english = row["english"]
    cursor = 0
    prefixes = source_prefixes if source_prefixes is not None else [""] * len(row["formulas"])
    for formula, prefix in zip(row["formulas"], prefixes, strict=True):
        spelling = re.escape(prefix) + ("?" if prefix == "و" else "") + re.escape(formula)
        match = re.compile(r"(?<!\w)" + spelling + r"(?![\w\u064b-\u065f\u0670])").search(english, cursor)
        d.require(match is not None, "frozen source formula omitted or changed: " + row["sourceUnitId"])
        cursor = match.end()


def make_proposal(release_id, scope, predecessor, rows, uncertainties, origin, rights=None, *, formula_prefixes=None):
    source_authority = dict(predecessor["sourceAuthority"])
    attribution = ("Classical Arabic by Muhammad ibn Ismail al-Bukhari, transcribed by OpenITI "
                   "as JK000110 at the pinned revision. Working English by the Sahih al-Bukhari project.")
    if origin == "imported":
        attribution += " The new division includes an independently reviewed owner-supplied English draft."
    source_authority["attribution"] = attribution
    source_authority["limitations"] = [
        "Text-only transcription using the pinned Arabic source.",
        "Printed labels follow the source edition. The same label may identify distinct source occurrences.",
    ]
    if rights is None:
        rights = {
            **predecessor["rights"],
            "status": "pending",
            "decisionId": release_id + "-private-preparation",
            "arabicBasis": "Underlying classical Arabic from the pinned transcript. Modern apparatus is excluded. "
                           "The project records separate decisions on edition and database risk for each distribution scope.",
            "residualRisk": "The source may carry modern editorial expression or database rights. "
                            "The project's license covers original English and notes.",
        }
    prior = [release.projected_record(row) for row in predecessor["records"]]
    frozen = d.read(release.ROOT / release.SOURCE)
    sections = {
        ordinal: f"source-division-{division['number']:03d}"
        for division in frozen["sourceDivisions"][scope.get("fromDivision", scope["throughDivision"]) - 1:scope["throughDivision"]]
        for ordinal in range(division["startOrdinal"], division["endOrdinal"] + 1)
    }
    records = list(prior)
    for row in rows:
        validate_formulas(row, (formula_prefixes or {}).get(row["sourceUnitId"]))
        records.append({
            **{key: value for key, value in row.items() if key != "formulas"},
            "bookSection": sections[row["sourceOrdinal"]],
            "machineState": "agent_complete",
            "humanReview": "unreviewed",
            "uncertainties": uncertainties[row["sourceUnitId"]],
        })
    return {
        "version": 1,
        "releaseId": release_id,
        "previousReleaseId": predecessor["releaseId"],
        "bookId": predecessor["bookId"],
        "title": scope["title"],
        "sourceAuthority": source_authority,
        "rights": rights,
        "scope": release.proposal_scope(scope, records, len(records) == frozen["totalUnits"]),
        "records": records,
    }


def write_new(path, value):
    path = private_path(path)
    data = d.canonical(value) + b"\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as out:
        out.write(data)
    print(f"{path.name} {d.sha(data)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", required=True)
    parser.add_argument("--authority", type=Path, required=True)
    parser.add_argument("--draft", type=Path, required=True)
    parser.add_argument("--reuse", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    packet = commands.add_parser("packet")
    packet.add_argument("--language", default="ar")
    packet.add_argument("--reference", type=Path)
    packet.add_argument("--qualification", type=Path)
    packet.add_argument("--ordinals", type=int, nargs=2, metavar=("START", "END"))
    proposal = commands.add_parser("proposal")
    proposal.add_argument("--review", type=Path, required=True)
    proposal.add_argument("--rights", type=Path)
    args = parser.parse_args()

    source, scope, predecessor = source_rows(private_path(args.authority), args.release)
    d.require("standaloneManifestSha256" not in scope, "use the standalone release preparation command")
    draft_path = private_path(args.draft)
    reuse_path = private_path(args.reuse) if args.reuse else None
    reuse_digest = d.sha(reuse_path.read_bytes()) if reuse_path else None
    d.require(reuse_digest == scope["requiredReuseSha256"], "exact registered historical English reuse required")
    reuse = d.read(reuse_path) if reuse_path else []
    units = aligned_units(source, d.read(draft_path), reuse)
    if args.command == "packet":
        d.require(bool(args.reference) == bool(args.qualification),
                  "reference and qualification are required together")
        witness = ({"payload": d.read(private_path(args.reference)),
                    "qualification": d.read(private_path(args.qualification))}
                   if args.reference else None)
        if args.ordinals:
            first, last = args.ordinals
            units = [row for row in units if first <= row["sourceOrdinal"] <= last]
            d.require(units and len(units) == last - first + 1, "complete owned ordinal range required")
        if witness is not None:
            validate_witness(scope, args.language, witness, [row["sourceUnitId"] for row in units])
        write_new(args.out, review_packet(args.release, units, args.language, witness))
        return

    evidence = d.read(private_path(args.review))
    revised, uncertainty = reviewed_units(args.release, units, scope, evidence, draft_path, reuse_path)
    rights = d.read(private_path(args.rights)) if args.rights else None
    candidate = make_proposal(args.release, scope, predecessor, revised, uncertainty, evidence["origin"]["kind"], rights)
    config = d.read(release.ROOT / release.CONFIG)
    schema, _ = d.load_contract(release.ROOT, config)
    # Check the private candidate. Public compilation still requires a reviewed admission.
    d.validate_proposal(candidate, config, schema, PrivateCandidate)
    write_new(args.out, candidate)


class PrivateCandidate:
    validate_records = staticmethod(release.validate_candidate)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print("lean translation preparation failed: " + str(exc), file=sys.stderr)
        sys.exit(1)
