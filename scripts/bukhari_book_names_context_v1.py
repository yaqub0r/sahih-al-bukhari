"""Qualify name occurrences with a sealed lookup for short, ambiguous forms."""

import argparse
from pathlib import Path

import bukhari_book_names_v1 as base

run, W = base.run, base.W


def contextual_inputs(source_path, ledger_path, carry_path, lookup_path):
    source, parent, ctx = (run.read(run.private(p)) for p in (source_path, ledger_path, carry_path))
    W.closed(ctx, ("carriedUnitIds", "inheritedMentions"))
    carried_ids, inherited = ctx["carriedUnitIds"], ctx["inheritedMentions"]
    originals = {row["id"]: row["arabic"] for row in source["units"]}
    run.need(type(carried_ids) is list and type(inherited) is list and len(set(carried_ids)) == len(carried_ids)
             and set(carried_ids) <= originals.keys()
             and all(row.get("unitId") in carried_ids for row in inherited), "invalid carried name bindings")
    inputs = base.qualification_inputs(source_path, ledger_path, inherited, carried_ids)
    lookup = run.read(run.private(lookup_path))
    W.closed(lookup, ("version", "sourceSha256", "parentLedgerSha256", "items"))
    run.need(type(lookup["version"]) is int and lookup["version"] == 1
             and lookup["sourceSha256"] == inputs["sourceSha256"]
             and lookup["parentLedgerSha256"] == inputs["parentLedgerSha256"]
             and type(lookup["items"]) is list and lookup["items"], "source-bound contextual lookup required")
    identities = {row["id"]: row for row in parent["identities"]}
    selected = []
    for item in lookup["items"]:
        W.closed(item, ("unitId", "arabic", "occurrence", "candidateId", "evidence"))
        uid = item["unitId"]
        run.need(uid in originals and uid not in carried_ids and item["candidateId"] in identities,
                 "contextual lookup escapes scope or the immutable parent ledger")
        span = run.exact_span(originals[uid], item["arabic"], item["occurrence"])
        run.need(type(item["evidence"]) is list and item["evidence"], "specific cited identity evidence required")
        for row in item["evidence"]:
            W.closed(row, ("authority", "location", "basis"))
            for value in row.values():
                W.text(value)
        selected.append({**item, **span, "existingIdentity": identities[item["candidateId"]]})
    inputs.update(contextualLookup=selected, contextualLookupSha256=W.file_hash(lookup_path))
    inputs["policyFiles"][Path(__file__).resolve().relative_to(run.ROOT).as_posix()] = W.file_hash(Path(__file__))
    inputs["instructions"] += (
        " Consider contextualLookup as independently checkable evidence, not a dictated answer. "
        "Each lookup addresses its exact printed occurrence. Select the existing identity only "
        "when the Arabic and cited evidence support it. The target language maintains the printed "
        "short versus expanded form. A familiar name never supplies a new chain or imported wording. "
        "Resolve other scope names under the same independent coverage rules."
    )
    return inputs, source, parent, carried_ids, inherited


def operate(action, source_path, ledger_path, carry_path, lookup, preparation, review, operator, output=None):
    inputs, source, parent, carried_ids, inherited = contextual_inputs(source_path, ledger_path, carry_path, lookup)
    prepared = base.job("source-preparation", operator, inputs)
    if action in ("prepare", "plan"):
        return base.operate_job(action, preparation, prepared)
    proposal, preparation_proof = base.operate_job("authenticate", preparation, prepared)
    ledger, coverage = base.apply_proposal(source, parent, proposal, inherited, carried_ids)
    used = {row["nameId"] for row in coverage["mentions"]}
    selected = {row["id"]: row for row in ledger["identities"] if row["id"] in used}
    units = {u["id"]: u["arabic"] for u in source["units"]}
    realized = []
    for mention in coverage["mentions"]:
        arabic = units[mention["unitId"]][mention["start"]:mention["end"]]
        pair = next(r for r in selected[mention["nameId"]]["renderings"] if r["arabic"] == arabic)
        realized.append({**mention, **pair})
    forms = {row["arabic"] for row in realized}
    for item in inputs["contextualLookup"]:
        run.need(any(row["unitId"] == item["unitId"] and row["start"] == item["start"]
                     and row["end"] == item["end"] for row in realized),
                 "contextual lookup occurrence was not independently accounted for")
    review_input = {
        "units": inputs["units"], "sourceSha256": inputs["sourceSha256"],
        "parentLedgerSha256": inputs["parentLedgerSha256"],
        "proposedLedgerSha256": base.evidence.host.digest(run.encoded(ledger)),
        "properNameOccurrences": realized, "inheritedMentions": inherited, "carriedUnitIds": carried_ids,
        "competingLedgerMappings": [[ident, canonical, pair] for ident, canonical, pairs in
                                    inputs["lexicalLedgerCandidates"] for pair in pairs if pair[0] in forms],
        "crowdedForms": inputs["crowdedForms"], "contextualLookup": inputs["contextualLookup"],
        "contextualLookupSha256": inputs["contextualLookupSha256"], "extensions": proposal["extensions"],
        "newIdentities": proposal["newIdentities"],
        "sourcePreparationOutputSha256": preparation_proof["manifest"]["outputSha256"],
        "policyFiles": inputs["policyFiles"],
        "instructions": base.REVIEW + " Independently assess the exact contextual name evidence and "
                        "whether the printed short form was preserved rather than silently expanded.",
    }
    review_job = base.job("source-review", operator, review_input)
    if action in ("prepare-review", "plan-review"):
        return base.operate_job(action.removesuffix("-review"), review, review_job)
    result, review_proof = base.operate_job("authenticate", review, review_job)
    base.reviewed(source, result)
    out = run.private(output)
    out.mkdir(exist_ok=True)
    run.save(out / "names.json", ledger)
    coverage.update(sourceSha256=inputs["sourceSha256"], ledgerSha256=W.file_hash(out / "names.json"))
    run.save(out / "occurrences.json", coverage)
    receipt = {
        "version": 2, "kind": "private-contextual-book-name-qualification-v1",
        "source": run.pin(run.private(source_path)), "parent": run.pin(run.private(ledger_path)),
        "ledger": run.pin(out / "names.json"), "inventory": run.pin(out / "occurrences.json"),
        "contextualLookup": run.pin(run.private(lookup)),
        "preparation": preparation_proof, "review": review_proof,
    }
    run.save(out / "name-qualification.json", receipt)
    return run.pin(out / "name-qualification.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "plan", "prepare-review", "plan-review", "admit"))
    parser.add_argument("--operator", required=True)
    for label in ("source", "ledger", "carry", "lookup", "preparation", "review"):
        parser.add_argument("--" + label, required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    print(run.host.canonical(operate(args.action, args.source, args.ledger, args.carry, args.lookup,
                                     args.preparation, args.review, args.operator, args.out)))


if __name__ == "__main__":
    main()
