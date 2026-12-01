"""Build and independently qualify exact Arabic occurrence and name bindings."""

import argparse
from collections import Counter
from copy import deepcopy
from pathlib import Path
import re
import sys

import translation_book_evidence_v1 as evidence
import translation_run_v1 as run

sys.path.insert(0, str(run.ROOT))
from scripts import continued_context_v2 as carry

W = run.workflow
PREPARE = (
    "Identify every proper name in these exact Arabic units, including authorial headings/comments, "
    "places and epithets. The listed ledger lookup is only a lexical candidate list. Use existing "
    "stable IDs when the Arabic identity is supported. Ledger candidate rows use "
    "[nameId, canonicalEnglish, [[Arabic, English], ...]]. crowdedForms list exact Arabic literals "
    "with omitted candidate multiplicity; a name identity whose existing binding cannot be checked "
    "requires a specific lookup hold, not a new fabricated identity. Distinguish ambiguous short forms and never "
    "assume a person is a narrator unless source phrasing supports it. Keep complete narrator "
    "qualifiers for graph use and shorter bilingual proper-name spans when grammar requires. "
    "A mention uses its exact source Arabic literal and a left-to-right one-based substring "
    "occurrence in the whole unit. Record distinct nested named entities without creating "
    "artificial English duplication. Include names inside formulas; final alignment distinguishes those. "
    "Inherited source units have frozen mention bindings. New English name renderings are language "
    "forms only, not draft translation. Return {verdict,scopeBasis,extensions:[{nameId,renderings,"
    "basis}],newIdentities:[{id,english,renderings,basis}],mentions:[{unitId,nameId,arabic,occurrence}]}. "
    "A rendering is {arabic,english}. Add forms only for a supported existing ID. NewIds must be "
    "descriptive and avoid identity claims beyond Arabic evidence; no changes to previously registered "
    "pairs. Report a hold with reason for a missing prerequisite and use empty arrays if needed."
)
REVIEW = (
    "Independently review every named occurrence, maximal narrator reference, nested entity and "
    "bilingual rendering against the complete Arabic. Inspect the exact proposed identity/form changes "
    "and each ambiguity. Missing registration or a conflicting source-derived reference is actionable. "
    "Confirm inherited mention bindings remain identical. Protected formulas may contain name spans "
    "but those names must not force a second English rendering outside the formula. Verify nested "
    "English forms can coexist in faithful prose. Evaluate name completeness independently of the "
    "preparer. Return {verdict,checkedUnitIds,basis,issues}. Use pass only with issues: []; otherwise "
    "use hold and write specific actionable issues. Do not author or assess an English draft."
)


def lexical_candidates(source, ledger):
    candidates = []
    for identity in ledger["identities"]:
        forms = []
        for pair in identity["renderings"]:
            arabic = pair["arabic"]
            if len(arabic.strip()) < 3:
                continue
            pattern = re.compile(r"(?<!\w)" + re.escape(arabic) + r"(?!\w)")
            if any(pattern.search(unit["arabic"]) for unit in source["units"]):
                forms.append(pair)
        if forms:
            candidates.append({"id": identity["id"], "english": identity["english"], "renderings": forms})
    return candidates


def qualification_inputs(source_path, ledger_path, inherited, carried_ids):
    source_path, ledger_path = run.private(source_path), run.private(ledger_path)
    source, ledger = run.read(source_path), run.read(ledger_path)
    W.closed(source, ("units", "exclusions"))
    run.need(ledger["version"] == 2, "qualified v2 parent name ledger required")
    used = {row["nameId"] for row in inherited}
    current = lexical_candidates(source, ledger)
    counts = Counter(pair["arabic"] for identity in current for pair in identity["renderings"])
    compact = [
        [row["id"], row["english"], [[pair["arabic"], pair["english"]] for pair in row["renderings"]]]
        for row in current
    ]
    crowded = {}
    if len(run.encoded(compact)) > 28000:
        crowded = {form: count for form, count in counts.items() if count > 20}
        compact = [[ident, canonical, [pair for pair in pairs if pair[0] not in crowded]]
                   for ident, canonical, pairs in compact]
        compact = [row for row in compact if row[2]]
    listed = {row[0] for row in compact}
    for row in ledger["identities"]:
        if row["id"] in used - listed:
            compact.append([row["id"], row["english"],
                            [[pair["arabic"], pair["english"]] for pair in row["renderings"]]])
    return {
        "sourceSha256": W.file_hash(source_path), "parentLedgerSha256": W.file_hash(ledger_path),
        "units": source["units"], "lexicalLedgerCandidates": compact, "crowdedForms": crowded,
        "inheritedMentions": inherited, "carriedUnitIds": carried_ids, "instructions": PREPARE,
        "policyFiles": {path.relative_to(run.ROOT).as_posix(): W.file_hash(path) for path in (
            Path(__file__).resolve(), Path(run.__file__), Path(evidence.__file__),
            Path(evidence.host.__file__), Path(evidence.capacity.__file__), Path(carry.__file__),
        )},
    }


def apply_proposal(source, parent, output, inherited, carried_ids):
    W.closed(output, ("verdict", "scopeBasis", "extensions", "newIdentities", "mentions"))
    run.need(output["verdict"] == "pass", "source name preparation held")
    W.text(output["scopeBasis"])
    run.need(all(type(output[key]) is list for key in ("extensions", "newIdentities", "mentions")),
             "name preparation arrays required")
    ledger = deepcopy(parent)
    source_text = [unit["arabic"] for unit in source["units"]]
    identities = {row["id"]: row for row in ledger["identities"]}

    def add_renderings(identity, pairs):
        run.need(type(pairs) is list and pairs, "nonempty source-specific renderings required")
        for pair in pairs:
            W.closed(pair, ("arabic", "english"))
            W.text(pair["arabic"])
            W.text(pair["english"])
            run.need(pair["arabic"] not in identity["arabicForms"], "existing form cannot be redefined")
            run.need(any(pair["arabic"] in arabic for arabic in source_text),
                     "new rendering is not attested in the qualified Arabic scope")
            identity["arabicForms"].append(pair["arabic"])
            identity["renderings"].append(pair)

    seen = set()
    for change in output["extensions"]:
        W.closed(change, ("nameId", "renderings", "basis"))
        W.text(change["basis"])
        ident = change["nameId"]
        run.need(ident in identities and ident not in seen, "unknown or duplicate ledger extension")
        seen.add(ident)
        add_renderings(identities[ident], change["renderings"])
    for addition in output["newIdentities"]:
        W.closed(addition, ("id", "english", "renderings", "basis"))
        ident = addition["id"]
        W.identifier(ident)
        W.text(addition["english"])
        W.text(addition["basis"])
        run.need(ident not in identities, "already registered stable name identity")
        row = {"id": ident, "english": addition["english"], "arabicForms": [], "renderings": []}
        add_renderings(row, addition["renderings"])
        identities[ident] = row
        ledger["identities"].append(row)
    carry.validate_extension(parent, ledger)
    order = {u["id"]: i for i, u in enumerate(source["units"])}
    by_id = {u["id"]: u for u in source["units"]}
    observed = set()
    mentions, contained, aligned = [], [], []
    for row in output["mentions"]:
        W.closed(row, ("unitId", "nameId", "arabic", "occurrence"))
        uid, ident = row["unitId"], row["nameId"]
        run.need(uid in by_id and ident in identities
                 and row["arabic"] in identities[ident]["arabicForms"], "unregistered name occurrence")
        unit = by_id[uid]
        span = run.exact_span(unit["arabic"], row["arabic"], row["occurrence"])
        start, end = span["start"], span["end"]
        run.need((uid, start, end) not in observed, "multiple identity claims for one Arabic name span")
        observed.add((uid, start, end))
        record = {"unitId": uid, "nameId": ident, "start": start, "end": end}
        mentions.append(record)
        bounds = [(f["start"], f["end"]) for f in unit["formulaSpans"]]
        inside = any(a <= start < end <= z for a, z in bounds)
        run.need(inside or all(end <= a or z <= start for a, z in bounds),
                 "name that crosses a protected formula needs a reviewed boundary")
        (contained if inside else aligned).append(record)
    for rows in (mentions, contained, aligned):
        rows.sort(key=lambda r: (order[r["unitId"]], r["start"], r["end"]))
    run.need([row for row in mentions if row["unitId"] in carried_ids] == inherited,
             "frozen inherited occurrence inventory drift")
    return ledger, {"checkedUnitIds": list(order), "mentions": mentions,
                    "formulaContainedMentions": contained, "alignmentMentions": aligned}


def reviewed(source, result):
    W.closed(result, ("verdict", "checkedUnitIds", "basis", "issues"))
    run.need(result["verdict"] == "pass" and result["issues"] == []
             and result["checkedUnitIds"] == [u["id"] for u in source["units"]],
             "scope-specific independent name review is held")
    W.text(result["basis"])


def job(role, operator, inputs):
    return {"version": 1, "role": role, "operatorSession": operator, "inputs": inputs}


def operate_job(action, directory, document):
    directory = run.private(directory)
    raw = run.encoded(document)
    digest = evidence.host.digest(raw)
    if action == "prepare":
        evidence.capacity.check_input(raw)
        directory.mkdir(exist_ok=True)
        run.save(directory / "input.json", document)
        return digest
    if action == "plan":
        return evidence.plan(directory, digest)
    return evidence.authenticate(directory, digest)


def operate(action, source_path, ledger_path, carry_path, preparation, review, operator, output=None):
    source = run.read(run.private(source_path))
    parent = run.read(run.private(ledger_path))
    carry_record = run.read(run.private(carry_path))
    W.closed(carry_record, ("carriedUnitIds", "inheritedMentions"))
    carried_ids, inherited = carry_record["carriedUnitIds"], carry_record["inheritedMentions"]
    run.need(type(carried_ids) is list and type(inherited) is list and len(set(carried_ids)) == len(carried_ids)
             and set(carried_ids) <= {u["id"] for u in source["units"]}
             and all(row.get("unitId") in carried_ids for row in inherited), "invalid carried name bindings")
    inputs = qualification_inputs(source_path, ledger_path, inherited, carried_ids)
    preparation_job = job("source-preparation", operator, inputs)
    if action in ("prepare", "plan"):
        return operate_job(action, preparation, preparation_job)
    proposal, preparation_proof = operate_job("authenticate", preparation, preparation_job)
    ledger, coverage = apply_proposal(source, parent, proposal, inherited, carried_ids)
    used = {row["nameId"] for row in coverage["mentions"]}
    selected = {row["id"]: row for row in ledger["identities"] if row["id"] in used}
    # Present exact occurrence renderings plus every explicitly proposed new form.
    locator = {u["id"]: u["arabic"] for u in source["units"]}
    realized = []
    for mention in coverage["mentions"]:
        row = selected[mention["nameId"]]
        arabic = locator[mention["unitId"]][mention["start"]:mention["end"]]
        pair = next(r for r in row["renderings"] if r["arabic"] == arabic)
        realized.append({**mention, **pair})
    review_inputs = {
        "units": inputs["units"], "sourceSha256": inputs["sourceSha256"],
        "parentLedgerSha256": inputs["parentLedgerSha256"],
        "proposedLedgerSha256": evidence.host.digest(run.encoded(ledger)),
        "properNameOccurrences": realized, "inheritedMentions": inherited, "carriedUnitIds": carried_ids,
        "competingLedgerMappings": [[ident, canonical, pair] for ident, canonical, pairs in inputs["lexicalLedgerCandidates"]
                                    for pair in pairs if pair[0] in {row["arabic"] for row in realized}],
        "crowdedForms": inputs["crowdedForms"],
        "extensions": proposal["extensions"], "newIdentities": proposal["newIdentities"],
        "sourcePreparationOutputSha256": preparation_proof["manifest"]["outputSha256"],
        "instructions": REVIEW, "policyFiles": inputs["policyFiles"],
    }
    review_job = job("source-review", operator, review_inputs)
    if action in ("prepare-review", "plan-review"):
        return operate_job(action.removesuffix("-review"), review, review_job)
    result, review_proof = operate_job("authenticate", review, review_job)
    reviewed(source, result)
    out = run.private(output)
    out.mkdir(exist_ok=True)
    run.save(out / "names.json", ledger)
    coverage.update(sourceSha256=inputs["sourceSha256"], ledgerSha256=W.file_hash(out / "names.json"))
    run.save(out / "occurrences.json", coverage)
    receipt = {
        "version": 1, "kind": "private-book-name-qualification-v1",
        "source": run.pin(run.private(source_path)), "parent": run.pin(run.private(ledger_path)),
        "ledger": run.pin(out / "names.json"), "inventory": run.pin(out / "occurrences.json"),
        "preparation": preparation_proof, "review": review_proof,
    }
    run.save(out / "name-qualification.json", receipt)
    return run.pin(out / "name-qualification.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "plan", "prepare-review", "plan-review", "admit"))
    parser.add_argument("--operator", required=True)
    for name in ("source", "ledger", "carry", "preparation", "review"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    print(evidence.host.canonical(operate(args.action, args.source, args.ledger, args.carry,
                                          args.preparation, args.review, args.operator, args.out)))


if __name__ == "__main__":
    main()
