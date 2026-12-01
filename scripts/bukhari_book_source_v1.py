"""Qualify a natural Bukhari division and its proposed production cuts."""

import argparse
from pathlib import Path
import re
import sys

import translation_book_evidence_v1 as evidence
import translation_run_v1 as run
sys.path.insert(0, str(run.ROOT))
from scripts import continued_context_v2 as carry


WORKFLOW = run.workflow
ROOT = run.ROOT
ADMISSION = ROOT / "release/collection-source-admission.json"
POLICIES = (
    "AGENTS.md", "docs/collection-continuation.md", "docs/translation/bukhari-adoption.md",
    "docs/translation/bukhari-source-decision.md", "docs/translation/quality-workflow.md",
    "docs/translation/hadith-structure-v2.md", "release/collection-source-admission.json",
    "scripts/translation_workflow.py", "scripts/translation_run_v1.py",
    "scripts/translation_run_host_v1.py", "scripts/translation_run_input_capacity_v1.py",
    "scripts/translation_book_evidence_v1.py", "scripts/bukhari_book_source_v1.py",
    "scripts/continued_context.py", "scripts/continued_context_v2.py",
    "scripts/hadith_structure.py", "scripts/hadith_structure_v2.py",
)
SOURCE_RULE = (
    "Review all supplied canonical Arabic against the exact raw source lines and scope edges. Judge "
    "whether it is underlying classical text. Preserve every authorial heading, report, repetition "
    "and comment. A layout mark may require an explicitly grounded source note. Do not omit retained "
    "Arabic or silently correct it. Find all devotional formulas and their correct referents, "
    "including in authorial comments. Formula offsets are Unicode code points starting at zero. "
    "Return complete nonoverlapping formulaSpans, including unchanged ones, for every unit. "
    "Each span has start, end and a precise referent. Give a concise Arabic-grounded basis "
    "per unit and separately identify any layout note. Each note has start, end, literal, "
    "classification, treatment. Verify whether each proposed chapter cohort owns a contiguous, "
    "semantically closed portion. Name additional earlier source unit IDs needed for real "
    "dependencies beyond each unit's contextIds. Assess narrative carry, liturgical context, "
    "authorial heading/comment continuation, named antecedents and repeated parallel reports. "
    "An unavailable required earlier context or substantive modern/Arabic authority defect means "
    "hold with a concrete reason. Never let a template or reference English decide Arabic. "
    "Return {verdict,scopeBasis,units:[{id,basis,formulaSpans,notes}],"
    "cuts:[{ownedUnitIds,additionalContextUnitIds,detail}]}. verdict is pass or hold. "
    "All units and cuts must be ordered exactly as supplied. Use notes: [] where appropriate."
)


def frozen(division, authority_path, inventory_path, raw_path):
    policy = WORKFLOW.read(ADMISSION)
    for path, label in ((authority_path, "authoritySha256"), (inventory_path, "inventorySha256"),
                        (raw_path, "sourceArtifactSha256")):
        run.need(WORKFLOW.file_hash(path) == policy[label], "frozen corpus input drift")
    authority = run.read(authority_path)
    inventory = run.read(inventory_path)
    run.need(inventory["sourceSha256"] == policy["sourceArtifactSha256"], "raw inventory drift")
    rows = [d for d in policy["sourceDivisions"] if d["number"] == division]
    run.need(type(division) is int and len(rows) == 1 and division >= 3, "new source division required")
    start, end = rows[0]["startOrdinal"], rows[0]["endOrdinal"]
    units = authority["units"][start - 1:end]
    run.need(bool(units), "source division has no units")
    ids = [u["id"] for u in units]
    id_set = set(ids)
    run.need(ids == [r["sourceUnitId"] for r in policy["sourceUnits"][start - 1:end]],
             "exact division identity drift")
    run.need(WORKFLOW.select_scope(authority, ids) == units, "division lacks mechanical context")
    labels = [row for row in inventory["printedReportNumbers"] if row["unitId"] in id_set]
    return {"units": units, "exclusions": authority["exclusions"]}, rows[0], labels


def source_payload(division, authority_path, inventory_path, raw_path, proposed):
    source, boundary, labels = frozen(division, authority_path, inventory_path, raw_path)
    units = source["units"]
    run.need(isinstance(proposed, list) and bool(proposed)
             and all(isinstance(group, list) and group for group in proposed),
             "nonempty ordered cohort partition required")
    run.need([uid for group in proposed for uid in group] == [u["id"] for u in units],
             "cohorts must own the exact division in authority order")
    intervals = [re.fullmatch(r"lines:([0-9]+)-([0-9]+)", u["location"]) for u in units]
    run.need(all(intervals), "frozen source locations must use raw lines")
    first = int(intervals[0][1])
    last = int(intervals[-1][2])
    raw_lines = Path(raw_path).read_bytes().decode("utf-8").splitlines()
    return {
        "division": boundary, "sourceUnits": units, "printedReportOccurrences": labels,
        "pinnedAuthoritySha256": WORKFLOW.file_hash(authority_path),
        "pinnedInventorySha256": WORKFLOW.file_hash(inventory_path),
        "pinnedRawSha256": WORKFLOW.file_hash(raw_path),
        "sourceRawLines": [[number, raw_lines[number - 1]]
                           for number in range(max(1, first - 1), min(len(raw_lines), last + 1) + 1)],
        "proposedOwnedCohorts": proposed, "instructions": SOURCE_RULE,
        "policyFiles": {locator: WORKFLOW.file_hash(ROOT / locator) for locator in POLICIES},
    }


def apply_review(source, proposed, reviewed):
    WORKFLOW.closed(reviewed, ("verdict", "scopeBasis", "units", "cuts"))
    run.need(reviewed["verdict"] == "pass", "source qualification is held")
    WORKFLOW.text(reviewed["scopeBasis"])
    run.need(type(reviewed["units"]) is list
             and all(type(row) is dict for row in reviewed["units"])
             and [row.get("id") for row in reviewed["units"]] == [u["id"] for u in source["units"]],
             "source review must cover every occurrence exactly once")
    annotations = []
    units = []
    for before, row in zip(source["units"], reviewed["units"], strict=True):
        WORKFLOW.closed(row, ("id", "basis", "formulaSpans", "notes"))
        WORKFLOW.text(row["basis"])
        arabic = before["arabic"]
        run.need(type(row["formulaSpans"]) is list and type(row["notes"]) is list,
                 "formula and source-note inventories must be lists")
        finish = 0
        for span in row["formulaSpans"]:
            WORKFLOW.closed(span, ("start", "end", "referent"))
            run.need(type(span["start"]) is int and type(span["end"]) is int
                     and finish <= span["start"] < span["end"] <= len(arabic), "invalid formula span")
            WORKFLOW.text(span["referent"])
            finish = span["end"]
        finish = 0
        for note in row["notes"]:
            WORKFLOW.closed(note, ("start", "end", "literal", "classification", "treatment"))
            start, end = note["start"], note["end"]
            run.need(type(start) is int and type(end) is int and finish <= start < end <= len(arabic)
                     and note["literal"] == arabic[start:end], "scope note must bind an exact available span")
            run.need(not any(start < span["end"] and span["start"] < end for span in row["formulaSpans"]),
                     "a source note cannot overlap a protected formula")
            for key in ("classification", "treatment"):
                WORKFLOW.text(note[key])
            annotations.append({"unitId": row["id"], **note})
            finish = end
        units.append({**before, "formulaSpans": row["formulaSpans"]})
    qualified = {"units": units, "exclusions": source["exclusions"]}
    run.need(type(reviewed["cuts"]) is list
             and all(type(row) is dict for row in reviewed["cuts"])
             and [row.get("ownedUnitIds") for row in reviewed["cuts"]] == proposed,
             "semantic review must bind each exact proposed ownership interval")
    cuts = []
    for row in reviewed["cuts"]:
        WORKFLOW.closed(row, ("ownedUnitIds", "additionalContextUnitIds", "detail"))
        cut = {"version": 1, "verdict": "pass", "sourceCanonicalSha256": carry.digest(qualified), **row}
        carry.plan(qualified, row["ownedUnitIds"], cut)
        cuts.append(cut)
    return qualified, cuts, annotations


def source_job(operator, payload):
    return {"version": 1, "role": "source-review", "operatorSession": operator, "inputs": payload}


def prepare(job_path, operator, payload):
    parent = run.private(job_path)
    parent.mkdir(exist_ok=True)
    document = source_job(operator, payload)
    raw = run.encoded(document)
    evidence.capacity.check_input(raw)
    run.save(parent / "input.json", document)
    return evidence.host.digest(raw)


def admit(job_path, operator, division, authority, inventory, raw, proposed, output_directory):
    source, _, _ = frozen(division, authority, inventory, raw)
    payload = source_payload(division, authority, inventory, raw, proposed)
    job = source_job(operator, payload)
    digest = evidence.host.digest(run.encoded(job))
    reviewed, proof = evidence.authenticate(job_path, digest)
    qualified, cuts, annotations = apply_review(source, payload["proposedOwnedCohorts"], reviewed)
    out = run.private(output_directory)
    out.mkdir(exist_ok=True)
    run.save(out / "source.json", qualified)
    run.save(out / "annotations.json", annotations)
    for index, cut in enumerate(cuts, 1):
        run.save(out / f"cut-{index:02}.json", cut)
    receipt = {"version": 1, "kind": "private-bukhari-source-qualification-v1", "qualification": proof,
               "source": run.pin(out / "source.json"), "annotations": run.pin(out / "annotations.json"),
               "cuts": [run.pin(out / f"cut-{index:02}.json") for index in range(1, len(cuts) + 1)]}
    run.save(out / "source-qualification.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "plan", "admit"))
    parser.add_argument("--division", required=True, type=int)
    for field in ("authority", "inventory", "raw", "proposed", "job"):
        parser.add_argument("--" + field, required=True, type=Path)
    parser.add_argument("--operator", required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    proposed = run.read(run.private(args.proposed))
    if args.action in ("prepare", "plan"):
        payload = source_payload(args.division, args.authority, args.inventory, args.raw, proposed)
        if args.action == "prepare":
            print(prepare(args.job, args.operator, payload))
        else:
            digest = evidence.host.digest(run.encoded(source_job(args.operator, payload)))
            print(evidence.host.canonical(evidence.plan(args.job, digest)))
    else:
        run.need(args.out is not None, "private qualified output directory required")
        record = admit(args.job, args.operator, args.division, args.authority,
                       args.inventory, args.raw, proposed, args.out)
        print(evidence.host.canonical(record))


if __name__ == "__main__":
    main()
