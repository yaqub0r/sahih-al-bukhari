"""Produce a source-only H2 graph and a distinct final bilingual audit."""

import argparse
from pathlib import Path
import re
import sys

import bukhari_book_names_v1 as jobs
import bukhari_book_output_v1 as wire
import translation_book_evidence_v1 as evidence
import translation_run_v1 as run

sys.path.insert(0, str(run.ROOT))
from scripts import hadith_integrity as integrity
from scripts import hadith_occurrence_checks as occurrence
from scripts import hadith_structure_v2 as h2


COLUMNS = {
    "segments": ("start", "end", "kind"),
    "nodes": ("id", "kind", "start", "end", "nameId", "status", "note"),
    "edges": ("id", "from", "to", "start", "end", "mode", "note"),
    "paths": ("id", "kind", "nodeIds", "edgeIds", "status", "note"),
    "reports": ("id", "start", "end", "pathIds", "status", "note"),
    "reciprocalCommunications": ("id", "edgeIds", "note"),
}
LIMIT = "Ordered textual transmission does not authenticate historical contact. Human scholarly review is unreviewed."
EXTRACT = (
    "Extract every printed transmission from the exact Arabic, including headings, commentary, "
    "follow-ups, branches and embedded narrated transmissions. Work only on owned IDs. "
    "Return {verdict,basis,units:[{id,segments,nodes,edges,paths,reports,status,note}]}; "
    "reciprocalCommunications is optional per unit when genuinely required. Each graph table "
    "uses data rows in its supplied column order. Do not emit unit hashes. Use Unicode code point "
    "offsets. Word offsets are hints; use exact literal spans with no source changes. "
    "Honor exact sourceNotes. An unresolved attachment means a separate uncertain source span "
    "with no speaker or extra isnad asserted. An authorial textual allusion is not a printed path. "
    "Segments partition all Arabic, with kind isnad, matn, comment, heading or uncertain. "
    "Reports are exact outer envelopes, nonoverlapping, whose paths and all bound "
    "parts are contained. Every numbered report needs an envelope. Headings and comments may "
    "also have report and path inventories. Preserve textual relationships rather than inferring "
    "historical continuity. Ordinary quoted people are not automatically narrators. Distinct physical "
    "mentions of the same person retain distinct nodes. Use reviewed exact narrator form and ID "
    "where source supports it. A missing supported ledger form is hold, not an unknown actor. "
    "Nodes are compiler, narrator or gap, statuses resolved, unresolved or implicit. Compiler is "
    "implicit with null name and span. A gap is unresolved, null identity, exact cue span or both "
    "null; do not infer its cardinality. Narrators use exact source spans and resolved stable ID "
    "or null unresolved. Edge direction is textual recipient toward the person credited as source. "
    "Modes are explicit, implicit, suspended, uncertain. Explicit edges require the whole exact "
    "transmission phrase, excluding names. Gap edges are suspended or uncertain. Paths use ordered "
    "node IDs joined by exactly the ordered edge IDs, kinds primary, parallel, embedded, commentary, "
    "heading, with complete or uncertain status; no unused graph members. Suspended/uncertain "
    "edges and unresolved actors make paths uncertain. Uncertain paths or absent paths make reports "
    "uncertain. Report status and unit status are exactly complete or uncertain. Mark each fully "
    "represented unit/report complete when all remaining relationships are certain. The value resolved "
    "is valid for narrator status only, never unit/report/path status. All report envelopes cover "
    "each isnad/matn segment completely, and uncertain "
    "reports or segments make units uncertain. Unit, report and path notes are concise and nonempty. "
    "A reciprocal pair, if printed, has distinct opposed explicit edges joining the same "
    "two physical narrators, in nonoverlapping source order, each in a separate exclusive embedded "
    "two-node path. No other cycles. Do not invent continuity or duplicate physical nodes "
    "to avoid a cycle. The sole evidence of authorial meaning is Arabic. verdict is pass or hold."
)
AUDIT = (
    "Independently audit complete Arabic, final English, every graph item and attribution across "
    "all source IDs in order. The existing graph is evidence to test. Independently look for "
    "omitted reports or embedded transmission even in a comment or quotation, incorrect physical "
    "nodes, guessed earlier links, false actor attribution and boundaries. Review final English "
    "alignment, uncertainty, formulas and named referents. In particular address every substantive "
    "sourceNotes uncertainty, without importing language from any private auxiliary corroboration. "
    "The nine exact ordered check IDs are "
    "supplied. Return {verdict,checkedUnitIds,checks,findings,limits}. Each finding is "
    "{id,unitId,reportId,status,detail}, with reportId null for a unit-only issue. On a pass, "
    "findings are resolved or human-only. Every uncertain report needs its own human-only "
    "finding, and each uncertain unit without uncertain reports needs a null-report human-only "
    "finding. Actionable errors mean verdict hold, with concrete findings. Each detail is an "
    "independently written substantive limitation or explanation, excluding private paths, "
    "evidence details and comparator wording. Include the requiredLimit verbatim."
)


def records_from_wire(value, source, carried):
    run.workflow.closed(value, ("verdict", "basis", "units"))
    run.need(value["verdict"] == "pass", "ordered-isnad extraction held")
    run.workflow.text(value["basis"])
    run.need(type(value["units"]) is list and all(type(row) is dict for row in value["units"]),
             "graph units must be objects")
    expected = [unit["id"] for unit in source["units"] if unit["id"] not in carried]
    run.need([row.get("id") for row in value["units"]] == expected,
             "exact ordered owned graph extraction required")
    originals = {u["id"]: u["arabic"] for u in source["units"]}
    expanded = dict(carried)
    for row in value["units"]:
        unit = dict(row)
        uid = row["id"]
        keys = ["id", "segments", "nodes", "edges", "paths", "reports", "status", "note"]
        if "reciprocalCommunications" in row:
            keys.append("reciprocalCommunications")
        run.workflow.closed(row, keys)
        for kind, columns in COLUMNS.items():
            if kind in row:
                run.need(type(row[kind]) is list and all(type(v) is list and len(v) == len(columns) for v in row[kind]),
                         "incorrect compact graph table shape: " + kind)
                unit[kind] = [dict(zip(columns, v, strict=True)) for v in row[kind]]
        unit["sha256"] = h2.sha(originals[uid].encode("utf-8"))
        expanded[uid] = unit
    return {"version": 2, "units": [expanded[u["id"]] for u in source["units"]]}


def payload(source_path, ledger_path, inventory_path, carry_path, notes_path):
    source, ledger, inventory, carry, notes = (run.read(run.private(path)) for path in
                                               (source_path, ledger_path, inventory_path, carry_path, notes_path))
    run.need(type(notes) is list, "qualified source note inventory required")
    source_hash, ledger_hash = h2.file_hash(source_path), h2.file_hash(ledger_path)
    run.need(inventory["sourceSha256"] == source_hash and inventory["ledgerSha256"] == ledger_hash
             and inventory["checkedUnitIds"] == [u["id"] for u in source["units"]],
             "qualified source-name inventory drift")
    run.need(carry["ledgerSha256"] == ledger_hash and carry["contextUnitIds"] == [r["unitId"] for r in carry["inherited"]],
             "continued-context ledger/binding drift")
    run.need(set(carry["ownedUnitIds"]).isdisjoint(carry["contextUnitIds"])
             and set(carry["ownedUnitIds"] + carry["contextUnitIds"]) == set(inventory["checkedUnitIds"]),
             "continued-context ownership drift")
    carried = {entry["unitId"]: entry["record"]["structure"] for entry in carry["inherited"]}
    source_rows = {u["id"]: u for u in source["units"]}
    for note in notes:
        run.workflow.closed(note, ("unitId", "start", "end", "literal", "classification", "treatment"))
        arabic = source_rows[note["unitId"]]["arabic"]
        run.need(note["unitId"] in carry["ownedUnitIds"]
                 and arabic[note["start"]:note["end"]] == note["literal"],
                 "reviewed structural note must bind exact owned source")
    run.need(all(source_rows[row["unitId"]] == row["record"]["source"] for row in carry["inherited"]),
             "continued-context source changed")
    ids = {row["nameId"] for row in inventory["mentions"]}
    forms = {row["id"]: row["arabicForms"] for row in ledger["identities"] if row["id"] in ids}
    name_evidence = []
    for row in inventory["mentions"]:
        arabic = source_rows[row["unitId"]]["arabic"][row["start"]:row["end"]]
        run.need(arabic in forms[row["nameId"]], "qualified narrator form drift")
        name_evidence.append({**row, "arabic": arabic})
    positions = {u["id"]: [[m.start(), m.end(), m[0]] for m in re.finditer(r"\S+", u["arabic"])]
                 for u in source["units"]}
    body = {
        "units": source["units"], "ownedUnitIds": carry["ownedUnitIds"], "nameOccurrences": name_evidence,
        "wordSpans": positions, "inheritedStructure": carried, "sourceSha256": source_hash,
        "sourceNotes": notes, "sourceNotesSha256": h2.file_hash(notes_path),
        "ledgerSha256": ledger_hash, "inventorySha256": h2.file_hash(inventory_path),
        "continuedContextSha256": h2.file_hash(carry_path), "contractSha256": h2.contract_hash(),
        "inputSha256": h2.extraction_input_hash(source_path, ledger_path), "columns": COLUMNS,
        "outputContract": wire.EXTRACTION,
        "policyFiles": {p.relative_to(run.ROOT).as_posix(): h2.file_hash(p) for p in (
            Path(__file__).resolve(), Path(jobs.__file__), Path(evidence.__file__), Path(run.__file__),
            Path(integrity.__file__), Path(occurrence.__file__), Path(evidence.host.__file__),
            Path(evidence.capacity.__file__), Path(h2.__file__), Path(wire.__file__), Path(wire.generic.__file__),
        )},
        "instructions": EXTRACT,
    }
    return body, source, ledger, inventory, carried


def bind_host(output_directory, stage, proof, input_sha, output_path):
    capture = {
        **proof["worker"], "stage": stage, "context": "fresh", "inputSha256": input_sha,
        "outputSha256": h2.file_hash(output_path), "launch": proof["launch"],
        "coordinator": proof["coordinator"], "adapter": "codex-jsonl-v1",
    }
    host_path = output_directory / (stage + "-host.json")
    run.save(host_path, capture)
    receipt = {k: capture[k] for k in ("stage", "context", "sessionId", "inputSha256", "outputSha256")}
    receipt["hostCaptureSha256"] = h2.file_hash(host_path)
    receipt_path = output_directory / (stage + "-receipt.json")
    run.save(receipt_path, receipt)
    run.save(output_directory / (stage + "-opaque-proof.json"), proof)
    return receipt_path, host_path


def operate(action, source_path, ledger_path, inventory_path, carry_path, notes, extract, audit, operator,
            output, translation=None):
    body, source, ledger, inventory, carried = payload(source_path, ledger_path, inventory_path, carry_path, notes)
    extraction = jobs.job("extraction", operator, body)
    if action in ("prepare", "plan"):
        return jobs.operate_job(action, extract, extraction)
    draft, extraction_proof = jobs.operate_job("authenticate", extract, extraction)
    graph = records_from_wire(draft, source, carried)
    h2.validate(source, graph, ledger)
    integrity.validate(source, graph)
    run.need(not occurrence.diagnostics(source, graph, inventory), "reviewed narrator occurrence conflict")
    graphs = {unit["id"]: unit for unit in graph["units"]}
    for note in body["sourceNotes"]:
        if note["classification"] == "boundary-formula":
            run.need({"start": note["start"], "end": note["end"], "kind": "uncertain"}
                     in graphs[note["unitId"]]["segments"], "detached formula must remain an uncertain segment")
    out = run.private(output)
    out.mkdir(exist_ok=True)
    graph_path = out / "structure.json"
    run.save(graph_path, graph)
    extraction_receipt, extraction_host = bind_host(out, "extraction", extraction_proof, body["inputSha256"], graph_path)
    if action == "admit-extraction":
        return run.pin(graph_path)
    translation = run.private(translation)
    final = run.read(translation)
    run.need(final["status"] == "agent_complete" and final["humanReview"] == "unreviewed"
             and final["sourceSha256"] == body["sourceSha256"], "exact submitted bilingual candidate required")
    run.need([u["id"] for u in final["units"]] == [u["id"] for u in graph["units"]],
             "translation and graph occurrence order differ")
    audit_input = h2.audit_input_hash(source_path, translation, graph_path, ledger_path)
    audit_body = {
        "units": source["units"], "translation": final["units"], "structure": graph,
        "nameOccurrences": body["nameOccurrences"], "wordSpans": body["wordSpans"],
        "sourceNotes": body["sourceNotes"], "sourceNotesSha256": body["sourceNotesSha256"],
        "checks": h2.CHECKS, "requiredLimit": LIMIT, "contractSha256": h2.contract_hash(),
        "outputContract": wire.audit_contract(graph, h2.CHECKS, LIMIT),
        "sourceSha256": body["sourceSha256"], "structureSha256": h2.file_hash(graph_path),
        "translationSha256": h2.file_hash(translation),
        "ledgerSha256": body["ledgerSha256"], "inputSha256": audit_input, "policyFiles": body["policyFiles"],
        "instructions": AUDIT,
    }
    review_job = jobs.job("structure-audit", operator, audit_body)
    if action in ("prepare-audit", "plan-audit"):
        return jobs.operate_job(action.removesuffix("-audit"), audit, review_job)
    reviewed, audit_proof = jobs.operate_job("authenticate", audit, review_job)
    h2.validate_audit(graph, reviewed)
    run.need(LIMIT in reviewed["limits"], "required structure audit limitation absent")
    audit_path = out / "audit.json"
    run.save(audit_path, reviewed)
    audit_receipt, audit_host = bind_host(out, "structure-audit", audit_proof, audit_input, audit_path)
    render = out / "structure.txt"
    expected = h2.render(source, graph)
    if not render.exists():
        h2.write_new(render, expected)
    run.need(render.read_text(encoding="utf-8") == expected, "rendered graph drift")
    artifacts = {"source": Path(source_path), "translation": translation, "structure": graph_path,
                 "ledger": Path(ledger_path), "extractionReceipt": extraction_receipt,
                 "auditReceipt": audit_receipt, "extractionHost": extraction_host,
                 "auditHost": audit_host, "audit": audit_path, "render": render}
    run.save(out / "companion.json", h2.build_manifest(artifacts))
    return run.pin(out / "companion.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "plan", "admit-extraction",
                                           "prepare-audit", "plan-audit", "admit"))
    parser.add_argument("--operator", required=True)
    for field in ("source", "ledger", "inventory", "carry", "notes", "extract", "audit", "out"):
        parser.add_argument("--" + field, required=True, type=Path)
    parser.add_argument("--translation", type=Path)
    args = parser.parse_args()
    print(evidence.host.canonical(operate(args.action, args.source, args.ledger, args.inventory, args.carry, args.notes,
                                          args.extract, args.audit, args.operator, args.out, args.translation)))


if __name__ == "__main__":
    main()
