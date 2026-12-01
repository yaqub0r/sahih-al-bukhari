"""Qualify and admit one bounded Bukhari source cut after a whole-division hold."""

import argparse
from copy import deepcopy
from pathlib import Path
import re

import bukhari_book_source_v1 as base
import translation_book_evidence_v1 as evidence
import translation_run_v1 as run

carry = base.carry
W = run.workflow

RULE = (
    "Review every owned occurrence and formula against the supplied exact raw lines and source authority. "
    "Judge classical text eligibility, complete alignment, heading/comment continuity and whether the owned "
    "cut has all earlier context beyond mechanical contextIds. The preceding/following raw line is "
    "boundary evidence only. Earlier Arabic units are context candidates, never new owned work. "
    "Respect any inherited source exactly. Investigate material linguistic or authority defects and hold "
    "when evidence cannot resolve them. If the printed source genuinely alludes to absent material, distinguish "
    "accurate explicit representation of that absence from a missing input prerequisite; preserve attribution "
    "without inventing a chain or supplying unstated wording. Private auxiliary evidence is only corroboration. "
    "Review every formula referent and use exact Unicode code point offsets. Return {verdict,scopeBasis,units,"
    "cut}. verdict is pass or hold; units exactly [{id,basis,formulaSpans,notes}] in owned source order. "
    "formulaSpans exactly [{start,end,referent}] with nonoverlapping spans; each source note exactly "
    "{start,end,literal,classification,treatment}. A note ordinarily cannot overlap a formula; "
    "boundary-formula is allowed only when its entire span is also an exact formula span. This classification "
    "requires preserved Arabic formula bytes and a separate unattributed boundary treatment in English. "
    "No source text moves, omissions or new unit identities. Do not conflate printed location with secure "
    "authorship or division attachment. cut is exactly {ownedUnitIds,additionalContextUnitIds,detail} "
    "and references only actual earlier units from the supplied authority. Keep private non-source wording "
    "out of any future public note. No English witness or translation is present."
)
BOUNDARY_FORMULA = "boundary-formula"


def pinned_inputs(division, authority, inventory, raw, owned_path, auxiliary_path):
    source, boundary, printed = base.frozen(division, authority, inventory, raw)
    owned = run.read(run.private(owned_path))
    units = source["units"]
    ids = [u["id"] for u in units]
    run.need(type(owned) is list and owned and all(type(uid) is str and uid in ids for uid in owned),
             "specific ordered owned scope required")
    start = ids.index(owned[0])
    stop = start + len(owned)
    run.need(ids[start:stop] == owned, "owned scope must match one contiguous authority interval")
    selected = units[start:stop]
    earlier = units[:start]
    head, tail = [int(re.fullmatch(r"lines:(\d+)-(\d+)", u["location"])[column])
                  for u, column in ((selected[0], 1), (selected[-1], 2))]
    lines = Path(raw).read_bytes().decode("utf-8").splitlines()
    auxiliary = run.read(run.private(auxiliary_path))
    W.closed(auxiliary, ("version", "checkedScope", "items"))
    run.need(type(auxiliary["version"]) is int and auxiliary["version"] == 1
             and auxiliary["checkedScope"] == owned and type(auxiliary["items"]) is list,
             "invalid auxiliary scope evidence")
    for item in auxiliary["items"]:
        W.closed(item, ("unitId", "category", "authority", "location", "observed", "scope"))
        run.need(item["unitId"] in owned, "auxiliary evidence outside ownership scope")
        for key in ("category", "authority", "location", "observed", "scope"):
            W.text(item[key])
    files = (*base.POLICIES, Path(__file__).resolve().relative_to(run.ROOT).as_posix())
    payload = {
        "division": boundary, "ownedUnitIds": owned, "units": selected, "earlierSourceCandidates": earlier,
        "printedReportOccurrences": [row for row in printed if row["unitId"] in owned],
        "sourceRawLines": [[n, lines[n - 1]] for n in range(max(1, head - 1), min(len(lines), tail + 1) + 1)],
        "sourcePins": {"authority": W.file_hash(authority), "inventory": W.file_hash(inventory), "raw": W.file_hash(raw)},
        "auxiliaryEvidence": auxiliary["items"], "auxiliarySha256": W.file_hash(auxiliary_path),
        "policyFiles": {locator: W.file_hash(run.ROOT / locator) for locator in files},
        "instructions": RULE,
    }
    return source, payload


def apply_scope(source, payload, review):
    W.closed(review, ("verdict", "scopeBasis", "units", "cut"))
    run.need(review["verdict"] == "pass", "book source scope is held")
    canonical_owned = {"units": payload["units"], "exclusions": source["exclusions"]}
    review = deepcopy(review)
    carry_notes = {}
    run.need(type(review["units"]) is list, "exact source review unit list required")
    for row in review["units"]:
        W.closed(row, ("id", "basis", "formulaSpans", "notes"))
        run.need(type(row["formulaSpans"]) is list and type(row["notes"]) is list,
                 "source qualification requires ordered notes and formula lists")
        overlapping = []
        ordinary = []
        for note in row["notes"]:
            W.closed(note, ("start", "end", "literal", "classification", "treatment"))
            if note["classification"] == BOUNDARY_FORMULA:
                overlapping.append(note)
            else:
                ordinary.append(note)
        carry_notes[row["id"]] = overlapping
        row["notes"] = ordinary
    reviewed_ownership = payload["ownedUnitIds"]
    # Validate the reviewed owned formulas and ordinary source notes through the
    # preserved v1 consumer. Actual additional earlier scope is validated below.
    checked = {"verdict": "pass", "scopeBasis": review["scopeBasis"], "units": review["units"],
               "cuts": [{"ownedUnitIds": reviewed_ownership, "additionalContextUnitIds": [],
                         "detail": "Validate exact owned row shapes before checking the full cut."}]}
    # Owned chapter packets can depend on an earlier book title. For this shape
    # check, keep all governing IDs available without qualifying them as owned.
    shaping_owned = {"units": [{**u, "contextIds": []} for u in canonical_owned["units"]],
                     "exclusions": canonical_owned["exclusions"]}
    shaped, _, annotations = base.apply_review(shaping_owned, [reviewed_ownership], checked)
    originals = {u["id"]: u for u in canonical_owned["units"]}
    by_id = {u["id"]: {**originals[u["id"]], "formulaSpans": u["formulaSpans"]} for u in shaped["units"]}
    for uid, additions in carry_notes.items():
        unit = by_id[uid]
        formula_bounds = {(v["start"], v["end"]) for v in unit["formulaSpans"]}
        seen = set()
        for note in additions:
            start, end = note["start"], note["end"]
            run.need(type(start) is int and type(end) is int and (start, end) in formula_bounds
                     and (start, end) not in seen and unit["arabic"][start:end] == note["literal"],
                     "boundary classification must bind one exact protected formula")
            W.text(note["treatment"])
            seen.add((start, end))
            annotations.append({"unitId": uid, **note})
    ordered = {u["id"]: i for i, u in enumerate(source["units"])}
    annotations.sort(key=lambda a: (ordered[a["unitId"]], a["start"], a["end"]))
    for previous, current in zip(annotations, annotations[1:]):
        run.need(previous["unitId"] != current["unitId"] or previous["end"] <= current["start"],
                 "overlapping source annotations")
    W.closed(review["cut"], ("ownedUnitIds", "additionalContextUnitIds", "detail"))
    allowed = {u["id"] for u in payload["earlierSourceCandidates"]}
    run.need(type(review["cut"]["additionalContextUnitIds"]) is list
             and set(review["cut"]["additionalContextUnitIds"]) <= allowed,
             "additional context must reference an earlier actual source unit")
    qualified_owned = {"units": list(by_id.values()), "exclusions": source["exclusions"]}
    combined = {"units": [by_id.get(u["id"], u) for u in source["units"]], "exclusions": source["exclusions"]}
    cut = {"version": 1, "verdict": "pass", "sourceCanonicalSha256": carry.digest(combined), **review["cut"]}
    plan = carry.plan(combined, reviewed_ownership, cut)
    return qualified_owned, cut, annotations, plan["contextUnitIds"]


def operate(action, operator, job_path, division, authority, inventory, raw, owned, auxiliary, output=None):
    source, payload = pinned_inputs(division, authority, inventory, raw, owned, auxiliary)
    document = base.source_job(operator, payload)
    digest = evidence.host.digest(run.encoded(document))
    if action == "prepare":
        return base.prepare(job_path, operator, payload)
    if action == "plan":
        return evidence.plan(job_path, digest)
    reviewed, proof = evidence.authenticate(job_path, digest)
    qualified, cut, annotations, contexts = apply_scope(source, payload, reviewed)
    out = run.private(output)
    out.mkdir(exist_ok=True)
    run.save(out / "owned-source.json", qualified)
    run.save(out / "source-notes.json", annotations)
    run.save(out / "cut.json", cut)
    receipt = {"version": 1, "kind": "private-bukhari-source-scope-v1", "qualification": proof,
               "ownedUnitIds": payload["ownedUnitIds"], "contextUnitIds": contexts,
               "source": run.pin(out / "owned-source.json"), "cut": run.pin(out / "cut.json"),
               "sourceNotes": run.pin(out / "source-notes.json")}
    run.save(out / "source-qualification.json", receipt)
    return run.pin(out / "source-qualification.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "plan", "admit"))
    parser.add_argument("--operator", required=True)
    parser.add_argument("--division", required=True, type=int)
    for field in ("job", "authority", "inventory", "raw", "owned", "auxiliary"):
        parser.add_argument("--" + field, required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    print(evidence.host.canonical(operate(args.action, args.operator, args.job, args.division, args.authority,
                                          args.inventory, args.raw, args.owned, args.auxiliary, args.out)))


if __name__ == "__main__":
    main()
