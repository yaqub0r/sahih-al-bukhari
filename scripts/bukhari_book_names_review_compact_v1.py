"""Lossless bounded independent review of an already authenticated names preparation."""

import argparse
from pathlib import Path

import bukhari_book_names_context_v1 as contextual
import bukhari_book_names_v1 as base
import translation_run_v1 as run

W = run.workflow
COLUMNS = ("unitId", "nameId", "start", "end", "arabic", "english")
LOOKUP_COLUMNS = ("unitId", "arabic", "occurrence", "candidateId", "evidence", "start", "end")
EVIDENCE_COLUMNS = ("authority", "location", "basis")
RULE = (
    "Review every proposed named occurrence, complete Arabic source unit and contextual evidence independently. "
    "The six occurrenceColumns describe each occurrences array row; lookupColumns describes each lookup row. "
    "For every lookup evidence row, evidenceColumns lists the fields in order and the three zero-based indexes "
    "retrieve the exact strings in evidenceTexts. In lookup, candidateId retrieves the full "
    "original existingIdentity in identitiesById. Every competingMappings row is [id,canonicalEnglish,exactPairs], "
    "and each pair contains Arabic and English. Every original competitor and evidence row is present. "
    "Use the original review instructions and the same strictly closed ordinary output shape."
)


def compress(body):
    result = dict(body)
    rows = result.pop("properNameOccurrences")
    lookup = result.pop("contextualLookup")
    competitors = result.pop("competingLedgerMappings")
    identities, grouped = {}, {}
    for item in lookup:
        ident = item["candidateId"]
        existing = item["existingIdentity"]
        run.need(ident not in identities or identities[ident] == existing, "competing contextual identity encoding")
        identities[ident] = existing
    for ident, canonical, pair in competitors:
        row = grouped.setdefault(ident, [ident, canonical, []])
        run.need(row[1] == canonical, "different canonical forms for one competing identity")
        row[2].append(pair)
    texts = {}
    compact_lookup = []
    for item in lookup:
        encoded = [[texts.setdefault(row[key], len(texts)) for key in EVIDENCE_COLUMNS] for row in item["evidence"]]
        compact_lookup.append([encoded if key == "evidence" else item[key] for key in LOOKUP_COLUMNS])
    result.update(
        occurrenceColumns=list(COLUMNS),
        occurrences=[[row[key] for key in COLUMNS] for row in rows],
        lookupColumns=list(LOOKUP_COLUMNS),
        lookup=compact_lookup,
        evidenceColumns=list(EVIDENCE_COLUMNS),
        evidenceTexts=list(texts),
        identitiesById=identities,
        competingMappings=list(grouped.values()),
    )
    return result


def expand(compact):
    body = dict(compact)
    columns = body.pop("occurrenceColumns")
    run.need(columns == list(COLUMNS), "lossless occurrence columns changed")
    rows = body.pop("occurrences")
    lookup_columns, evidence_columns = body.pop("lookupColumns"), body.pop("evidenceColumns")
    run.need(lookup_columns == list(LOOKUP_COLUMNS) and evidence_columns == list(EVIDENCE_COLUMNS),
             "lossless lookup columns changed")
    lookup = [dict(zip(lookup_columns, row, strict=True)) for row in body.pop("lookup")]
    texts = body.pop("evidenceTexts")
    identities = body.pop("identitiesById")
    competitors = body.pop("competingMappings")
    for item in lookup:
        item["evidence"] = [dict(zip(evidence_columns, (texts[idx] for idx in row), strict=True))
                            for row in item["evidence"]]
        item["existingIdentity"] = identities[item["candidateId"]]
    body.update(
        properNameOccurrences=[dict(zip(columns, row, strict=True)) for row in rows],
        contextualLookup=lookup,
        competingLedgerMappings=[[ident, canonical, pair] for ident, canonical, pairs in competitors for pair in pairs],
    )
    return body


def qualified_preparation(source_path, ledger_path, carry_path, lookup_path, preparation, operator):
    inputs, source, parent, carried, inherited = contextual.contextual_inputs(
        source_path, ledger_path, carry_path, lookup_path
    )
    proposal, proof = base.operate_job("authenticate", preparation, base.job("source-preparation", operator, inputs))
    ledger, coverage = base.apply_proposal(source, parent, proposal, inherited, carried)
    identities = {row["id"]: row for row in ledger["identities"]}
    units = {u["id"]: u["arabic"] for u in source["units"]}
    realized = []
    for row in coverage["mentions"]:
        literal = units[row["unitId"]][row["start"]:row["end"]]
        pair = next(p for p in identities[row["nameId"]]["renderings"] if p["arabic"] == literal)
        realized.append({**row, **pair})
    forms = {row["arabic"] for row in realized}
    exact = {(row["unitId"], row["start"], row["end"]) for row in realized}
    run.need(all((row["unitId"], row["start"], row["end"]) in exact for row in inputs["contextualLookup"]),
             "each sealed contextual occurrence needs an actual preparer decision")
    ordinary = {
        "units": inputs["units"], "sourceSha256": inputs["sourceSha256"],
        "parentLedgerSha256": inputs["parentLedgerSha256"], "proposedLedgerSha256": run.host.digest(run.encoded(ledger)),
        "properNameOccurrences": realized, "inheritedMentions": inherited, "carriedUnitIds": carried,
        "competingLedgerMappings": [[ident, canonical, pair] for ident, canonical, pairs in
                                    inputs["lexicalLedgerCandidates"] for pair in pairs if pair[0] in forms],
        "crowdedForms": inputs["crowdedForms"], "contextualLookup": inputs["contextualLookup"],
        "contextualLookupSha256": inputs["contextualLookupSha256"], "extensions": proposal["extensions"],
        "newIdentities": proposal["newIdentities"],
        "sourcePreparationOutputSha256": proof["manifest"]["outputSha256"], "policyFiles": inputs["policyFiles"],
        "instructions": base.REVIEW + " Independently assess the exact contextual name evidence and "
                        "whether the printed short form was preserved rather than silently expanded.",
    }
    return source, ledger, coverage, proof, ordinary


def operate(action, source, ledger_path, carry, lookup, preparation, review, operator, out=None):
    authority, ledger, coverage, prep_proof, ordinary = qualified_preparation(source, ledger_path, carry, lookup,
                                                                               preparation, operator)
    compact = compress(ordinary)
    run.need(expand(compact) == ordinary, "bounded review representation did not reconstruct the exact evidence")
    original_job = base.job("source-review", operator, ordinary)
    job = base.job("source-review", operator, {
        **compact, "compactWireInstructions": RULE,
        "compactWirePolicy": W.file_hash(Path(__file__)), "exactExpandedReviewSha256": W.digest(original_job),
    })
    if action == "measure":
        old_raw, new_raw = map(run.encoded, (original_job, job))
        return {"ordinaryRawBytes": len(old_raw), "ordinaryMarkedBytes": len(run.marker(old_raw).encode("utf-8")),
                "compactRawBytes": len(new_raw), "compactMarkedBytes": len(run.marker(new_raw).encode("utf-8")),
                "markedLimit": base.evidence.capacity.MAX_INPUT, "expandedDigest": W.digest(original_job)}
    if action in ("prepare", "plan"):
        return base.operate_job(action, review, job)
    result, review_proof = base.operate_job("authenticate", review, job)
    base.reviewed(authority, result)
    run.need(prep_proof["worker"]["sessionId"] != review_proof["worker"]["sessionId"],
             "names review must use a distinct actual independent worker")
    out = run.private(out)
    out.mkdir(exist_ok=True)
    run.save(out / "names.json", ledger)
    coverage.update(sourceSha256=ordinary["sourceSha256"], ledgerSha256=W.file_hash(out / "names.json"))
    run.save(out / "occurrences.json", coverage)
    receipt = {
        "version": 3, "kind": "private-lossless-contextual-name-qualification-v1",
        "source": run.pin(run.private(source)), "parent": run.pin(run.private(ledger_path)),
        "ledger": run.pin(out / "names.json"), "inventory": run.pin(out / "occurrences.json"),
        "contextualLookup": run.pin(run.private(lookup)), "preparation": prep_proof, "review": review_proof,
        "exactExpandedReviewSha256": W.digest(original_job), "reviewPolicySha256": W.file_hash(Path(__file__)),
    }
    run.save(out / "name-qualification.json", receipt)
    return run.pin(out / "name-qualification.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("measure", "prepare", "plan", "admit"))
    for arg in ("source", "ledger", "carry", "lookup", "preparation", "review"):
        parser.add_argument("--" + arg, type=Path, required=True)
    parser.add_argument("--operator", required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = operate(args.action, args.source, args.ledger, args.carry, args.lookup, args.preparation,
                     args.review, args.operator, args.out)
    print(run.host.canonical(result))


if __name__ == "__main__":
    main()
