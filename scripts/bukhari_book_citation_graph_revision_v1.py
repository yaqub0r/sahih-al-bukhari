"""Replay a historical scoped citation correction without storing source text.

The frozen execution code is checked as data and never executed here. The two
original job envelopes and their isolated actors are authenticated again.
"""

import argparse
from pathlib import Path

import bukhari_book_output_v1 as wire
import bukhari_book_structure_v1 as h2run
import bukhari_book_terminal_retry_v1 as handshake
import translation_book_evidence_v1 as evidence
import translation_run_v1 as run

W, H2 = run.workflow, h2run.h2
KIND = "private-source-printed-citation-graph-revision-v2"
COMPANION = "private-fear-prayer-citation-composite-companion-v3"
HISTORICAL_EXECUTABLE_SHA256 = "37410832fea7ecd2029ac69d5b38676f6c65978220559475e2ffc28c675b8c7d"
UNIT_ID = "bukhari-l005694"
RULE = (
    "Independently extract only the omitted, separately printed citation at the end of the exact "
    "Arabic commentary unit. Use the existing whole unit and its closed H2 row contract. Preserve "
    "all old graph nodes, edges, paths, reports, reciprocal rows and prefix segments verbatim. "
    "Retain their IDs. Split only the last comment segment to express the printed citation. Add "
    "two exact separately printed narrator occurrences, the later al-Walid and the Prophet, "
    "using their exact reviewed name IDs; add one unresolved gap without estimating missing "
    "transmitters. Add only the two gap links in recipient-to-source order, a separate embedded "
    "path and a separate nonoverlapping report inventory row, both uncertain, for the printed "
    "citation and quoted statement. Each non-null link span must be one of the exact supplied cue "
    "or attributionCue Arabic spans. Use at least one, never reuse a span, and use null offsets "
    "together for an unprinted link. Both gap links are suspended or uncertain; never infer direct hearing. Preserve "
    "Shurahbil's narrative role and do not add him as a transmitter. Keep the Arabic, formulas "
    "and text order exact. No English translation or comparator is supplied. Return exact H2 "
    "{verdict,basis,units} with one compact graph unit and its required closed table order, or hold."
)


def historical_configuration(wrapper):
    refs = run.read(run.private(wrapper))
    W.closed(refs, ("version", "historicalConfiguration", "frozenExecution"))
    run.need(type(refs["version"]) is int and refs["version"] == 3,
             "closed historical graph verifier configuration required")
    frozen = run.pinned(refs["frozenExecution"])
    run.need(W.file_hash(frozen) == HISTORICAL_EXECUTABLE_SHA256, "historical graph execution bytes changed")
    return run.pinned(refs["historicalConfiguration"])


def base_state(configuration):
    request = run.read(configuration)
    W.closed(request, ("version", "configuration", "readiness", "run", "correction", "audit", "out"))
    run.need(type(request["version"]) is int and request["version"] == 2, "closed composite graph recovery request required")
    ready = run.pinned(request["readiness"])
    qualified = handshake.future.verified(ready)
    binding = run.read(qualified.parent / "qualification-binding.json")
    config = run.pinned(request["configuration"])
    run.need(binding["configuration"] == run.pin(config), "original qualification configuration drift")
    cfg = handshake.future.production.configuration(config)
    scope = handshake.HandshakeRun(run.private(request["run"]))
    run.need(scope.packet["issue"] == 60 and scope.config["profile"] == run.read(ready)["profile"],
             "expected precise completed final Core receipt")
    submission = scope.path / "submission.json"
    expected = W.submit(scope.path, scope.packet, scope.profile, run.read(scope.path / "claims-submit.json"))
    run.need(run.read(submission) == expected, "exact original English and claims did not reauthenticate")
    source, ledger, coverage, context, notes = (run.pinned(binding[k]) for k in
                                                ("source", "ledger", "coverage", "context", "annotations"))
    original = cfg["structure"]
    extract, audit, out = (run.private(original[k]) for k in ("extraction", "audit", "out"))
    params = (source, ledger, coverage, context, notes, extract, audit, original["operator"], out)
    graph = run.pinned(h2run.operate("admit-extraction", *params))
    run.need(run.pin(graph) == binding["graph"], "held H2 did not use the exact earlier graph")
    audit_sha = h2run.operate("prepare-audit", *params, submission)
    held, proof = evidence.authenticate(audit, audit_sha)
    W.closed(held, ("verdict", "checkedUnitIds", "checks", "findings", "limits"))
    run.need(held["verdict"] == "hold" and held["checkedUnitIds"] == [u["id"] for u in scope.packet["units"]]
             and held["checks"] == H2.CHECKS and type(held["findings"]) is list,
             "actual whole-packet bilingual H2 hold required")
    actionable = [row for row in held["findings"] if row["status"] not in ("resolved", "human-only")]
    run.need(len(actionable) == 1 and actionable[0]["unitId"] == UNIT_ID
             and actionable[0]["reportId"] is None and actionable[0]["status"] in ("actionable", "unresolved"),
             "only the one actual source-printed commentary citation is in recovery scope")
    W.text(actionable[0]["detail"])
    extraction_proof = out / "extraction-opaque-proof.json"
    extraction_actor = run.read(extraction_proof)["worker"]["sessionId"]
    run.need(extraction_actor in binding["semanticSessions"], "original full extraction actor is unqualified")
    state = {
        "configuration": configuration, "request": request,
        "binding": binding, "scope": scope, "operator": original["operator"],
        "source": source, "ledger": ledger, "coverage": coverage, "context": context,
        "notes": notes, "submission": submission, "oldGraph": graph,
        "oldExtractionInput": run.pin(extract / "input.json"),
        "oldExtractionOutput": run.pin(extract / "output.json"),
        "oldExtractionProof": run.pin(extraction_proof), "oldExtractionActor": extraction_actor,
        "heldAuditInput": run.pin(audit / "input.json"), "heldAuditOutput": run.pin(audit / "output.json"),
        "heldAuditProof": proof, "finding": actionable[0],
    }
    return state


def repair_input(state):
    source = next(u for u in run.read(state["source"])["units"] if u["id"] == UNIT_ID)
    original = next(u for u in run.read(state["oldGraph"])["units"] if u["id"] == UNIT_ID)
    # The captured source-only input supplies coordinates. The authentication
    # below must match the complete reconstructed envelope and original read.
    retained = run.read(run.private(state["request"]["correction"]) / "input.json")["inputs"]
    raw = source["arabic"]
    citation = retained["exactCitation"]
    W.closed(citation, ("priorEnd", "cue", "attributionCue", "quotation", "start", "end"))
    names = retained["nameOccurrences"]
    run.need(type(names) is list and len(names) == 2, "two historical printed name anchors required")
    spans = []
    for key in ("cue", "attributionCue", "quotation"):
        span = citation[key]
        W.closed(span, ("start", "end"))
        spans.append(span)
    cue, attribution, quotation = spans
    for row in names:
        run.need(type(row) is dict and row["unitId"] == UNIT_ID, "historical citation name unit differs")
        spans.append({"start": row["start"], "end": row["end"]})
    for span in spans:
        run.need(type(span["start"]) is int and type(span["end"]) is int
                 and 0 <= span["start"] < span["end"] <= len(raw), "historical citation span outside frozen Arabic")
    old_end = original["reports"][-1]["end"]
    recipient, cited = names
    run.need(source["kind"] == "comment" and citation["priorEnd"] == old_end
             and old_end <= cue["start"] == citation["start"]
             and cue["end"] <= recipient["start"] < recipient["end"] <= attribution["start"]
             and attribution["end"] <= cited["start"] < cited["end"] <= quotation["start"]
             and quotation["end"] == citation["end"] and raw[old_end:cue["start"]].strip() == "",
             "historical citation coordinates differ from the separate printed text")
    coverage = run.read(state["coverage"])["alignmentMentions"]
    for row in names:
        exact = [entry for entry in coverage if entry["unitId"] == UNIT_ID
                 and (entry["start"], entry["end"]) == (row["start"], row["end"])]
        run.need(exact == [row], "historical citation name differs from exact reviewed occurrence")
    return {
        "units": [source], "originalUnit": original, "nameOccurrences": names,
        "exactCitation": citation,
        "actualSourceGroundedFinding": state["finding"],
        "heldAuditProofSha256": W.digest(state["heldAuditProof"]),
        "originalGraphSha256": run.pin(state["oldGraph"])["sha256"],
        "sourceSha256": run.pin(state["source"])["sha256"], "columns": h2run.COLUMNS,
        "outputContract": wire.EXTRACTION, "instructions": RULE,
        "executableSha256": HISTORICAL_EXECUTABLE_SHA256,
    }


def merge_correction(state, body, result):
    one_source = {"units": body["units"]}
    revised = h2run.records_from_wire(result, one_source, {})["units"][0]
    original = body["originalUnit"]
    for kind, length in (("nodes", 3), ("edges", 2), ("paths", 1), ("reports", 1)):
        run.need(revised[kind][:len(original[kind])] == original[kind]
                 and len(revised[kind]) == len(original[kind]) + length,
                 "existing printed dialogue graph rows must remain exact")
    run.need(revised.get("reciprocalCommunications") == original.get("reciprocalCommunications")
             and revised["segments"][:len(original["segments"]) - 1] == original["segments"][:-1]
             and revised["status"] == original["status"] == "uncertain",
             "only the final commentary segment may change; keep reciprocity and uncertainty")
    tail_nodes = revised["nodes"][-3:]
    known = [n for n in tail_nodes if n["kind"] == "narrator"]
    gap = [n for n in tail_nodes if n["kind"] == "gap"]
    named = {(n["start"], n["end"], n["nameId"]) for n in known if n["status"] == "resolved"}
    run.need(len(known) == 2 and len(gap) == 1 and named == {
        (n["start"], n["end"], n["nameId"]) for n in body["nameOccurrences"]},
        "only the two actual qualified occurrence IDs and one unresolved gap are permitted")
    ordered = {n["start"]: n["id"] for n in known}
    first, second = (ordered[n["start"]] for n in body["nameOccurrences"])
    edges, path, report = revised["edges"][-2:], revised["paths"][-1], revised["reports"][-1]
    bounds = body["exactCitation"]
    cue_spans = {(bounds[key]["start"], bounds[key]["end"]) for key in ("cue", "attributionCue")}
    printed = [(edge["start"], edge["end"]) for edge in edges if edge["start"] is not None]
    run.need(printed and len(printed) == len(set(printed)) and set(printed) <= cue_spans
             and all((edge["start"] is None) == (edge["end"] is None) for edge in edges),
             "printed gap links must use distinct exact source cues")
    run.need(path["nodeIds"] == [first, gap[0]["id"], second] and path["status"] == "uncertain"
             and path["kind"] == "embedded" and report["pathIds"] == [path["id"]]
             and report["status"] == "uncertain" and bounds["priorEnd"] <= report["start"] <= bounds["start"]
             and bounds["end"] <= report["end"]
             and all(edge["mode"] in ("suspended", "uncertain") for edge in edges),
             "exact separately cited statement must have a nonoverlapping uncertain report and printed gap cue")
    graph = run.read(state["oldGraph"])
    graph["units"] = [revised if row["id"] == UNIT_ID else row for row in graph["units"]]
    full_source, ledger, coverage = (run.read(state[k]) for k in ("source", "ledger", "coverage"))
    H2.validate(full_source, graph, ledger)
    h2run.integrity.validate(full_source, graph)
    run.need(not h2run.occurrence.diagnostics(full_source, graph, coverage), "revised graph conflicts with reviewed names")
    return graph


def audit_input(state, path):
    body, source, _, _, _ = h2run.payload(state["source"], state["ledger"], state["coverage"],
                                           state["context"], state["notes"])
    graph = run.read(path)
    citation_report = next(unit for unit in graph["units"] if unit["id"] == UNIT_ID)["reports"][-1]
    return {
        "units": source["units"], "translation": run.read(state["submission"])["units"], "structure": graph,
        "nameOccurrences": body["nameOccurrences"], "wordSpans": body["wordSpans"], "sourceNotes": body["sourceNotes"],
        "sourceNotesSha256": body["sourceNotesSha256"], "checks": H2.CHECKS, "requiredLimit": h2run.LIMIT,
        "contractSha256": H2.contract_hash(), "outputContract": wire.audit_contract(graph, H2.CHECKS, h2run.LIMIT),
        "sourceSha256": body["sourceSha256"], "structureSha256": H2.file_hash(path),
        "translationSha256": H2.file_hash(state["submission"]), "ledgerSha256": body["ledgerSha256"],
        "inputSha256": H2.audit_input_hash(state["source"], state["submission"], path, state["ledger"]),
        "policyFiles": {**body["policyFiles"],
                        handshake.future.core.relative(Path(__file__)): HISTORICAL_EXECUTABLE_SHA256},
        "instructions": h2run.AUDIT + (
            f" Independently inspect the separate printed citation in {UNIT_ID}, report {citation_report['id']}. "
            "On pass, supply a report-specific human-only finding disclosing its unknown transmission links. "
            "Hold if the citation, its relation, or any other part of the exact bilingual packet has an actionable defect."
        ),
    }


def verify(wrapper):
    configuration = historical_configuration(wrapper)
    state = base_state(configuration)
    request = state["request"]
    body = repair_input(state)
    correction = h2run.jobs.job("extraction", state["operator"], body)
    result, author = h2run.jobs.operate_job("authenticate", request["correction"], correction)
    graph = merge_correction(state, body, result)
    sessions = {*state["scope"].sessions, *state["binding"]["semanticSessions"],
                state["heldAuditProof"]["worker"]["sessionId"], state["operator"]}
    run.need(author["worker"]["sessionId"] not in sessions, "fresh independent source-only correction required")
    out = run.private(request["out"])
    out.mkdir(exist_ok=True)
    graph_path = out / "structure.json"
    run.save(graph_path, graph)
    correction_route = run.private(request["correction"])
    lineage = out / "composite-graph-qualification.json"
    run.save(lineage, {
        "version": 2, "kind": KIND, "configuration": run.pin(run.private(configuration)),
        "originalGraph": run.pin(state["oldGraph"]),
        "originalExtractionInput": state["oldExtractionInput"],
        "originalExtractionOutput": state["oldExtractionOutput"],
        "originalExtractionProof": state["oldExtractionProof"],
        "originalHeldAuditInput": state["heldAuditInput"], "originalHeldAuditOutput": state["heldAuditOutput"],
        "originalHeldAuditProof": state["heldAuditProof"],
        "scopedCorrectionInput": run.pin(correction_route / "input.json"),
        "scopedCorrectionOutput": run.pin(correction_route / "output.json"), "scopedCorrectionProof": author,
        "affectedSourceUnit": UNIT_ID, "combinedGraph": run.pin(graph_path),
        "unchangedUnitIds": [row["id"] for row in graph["units"] if row["id"] != UNIT_ID],
        "unchangedEnglish": run.pin(state["submission"]),
    })
    audit_body = audit_input(state, graph_path)
    audit = h2run.jobs.job("structure-audit", state["operator"], audit_body)
    reviewed, auditor = h2run.jobs.operate_job("authenticate", request["audit"], audit)
    run.need(auditor["worker"]["sessionId"] not in sessions | {author["worker"]["sessionId"]},
             "fresh independent whole-packet bilingual audit required")
    H2.validate_audit(graph, reviewed)
    report_id = next(unit for unit in graph["units"] if unit["id"] == UNIT_ID)["reports"][-1]["id"]
    run.need(any(row["unitId"] == UNIT_ID and row["reportId"] == report_id and row["status"] == "human-only"
                 for row in reviewed["findings"]), "printed citation transmission gap must be disclosed")
    run.need(h2run.LIMIT in reviewed["limits"], "required structure audit limitation absent")
    audit_path = out / "audit.json"
    run.save(audit_path, reviewed)
    audit_receipt, audit_host = h2run.bind_host(out, "structure-audit", auditor, audit_body["inputSha256"], audit_path)
    render = out / "structure.txt"
    expected = H2.render(run.read(state["source"]), graph)
    if not render.exists():
        H2.write_new(render, expected)
    run.need(render.read_text(encoding="utf-8") == expected, "revised graph rendering drift")
    manifest = out / "companion.json"
    audit_route = run.private(request["audit"])
    artifacts = {
        "source": state["source"], "translation": state["submission"], "structure": graph_path,
        "ledger": state["ledger"], "graphLineage": lineage, "audit": audit_path, "render": render,
        "auditInput": audit_route / "input.json", "auditOutput": audit_route / "output.json",
        "auditReceipt": audit_receipt, "auditHost": audit_host,
        "auditProof": out / "structure-audit-opaque-proof.json",
    }
    run.save(manifest, {
        "version": 3, "kind": COMPANION, "humanReview": "unreviewed", "contractSha256": H2.contract_hash(),
        "artifacts": {key: run.pin(path) for key, path in artifacts.items()},
        "lineage": "authentic-original-whole-extraction-and-scoped-source-correction",
        "semanticActors": {
            "originalFullExtraction": state["oldExtractionActor"],
            "scopedCorrection": author["worker"]["sessionId"],
            "freshWholeBilingualAudit": auditor["worker"]["sessionId"],
        },
        "limits": reviewed["limits"],
    })
    return run.pin(manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    print(run.host.canonical(verify(args.config)))


if __name__ == "__main__":
    main()
