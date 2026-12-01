"""Authenticate exact source-first diagnosis of a bounded bilingual correction hold."""

import argparse
from pathlib import Path
import re

import bukhari_book_bilingual_revision_v1 as bilingual
import bukhari_book_names_v1 as jobs
import bukhari_book_output_v1 as wire
import translation_book_evidence_v1 as evidence
import translation_run_v1 as run

W = run.workflow
RULE = (
    "Diagnose the entire supplied Arabic unit independently. Do not write corrected English. "
    "Examine the current English, the actual earlier held attribution issue, all exact Arabic "
    "transmission expressions, the ordered graph and every narrative or dialogue speaker. "
    "The latest Core audit reports an ineligible result without a reason. Test independently "
    "whether the current correction retained every printed link, especially any link immediately "
    "before a question. A missing link and attribution ambiguity are separate findings. Treat the "
    "graph as testable evidence, and hold if it has an actionable defect. "
    "Return exactly {verdict,unitId,coverage,edgeAssessments,findings,scopeBasis}. Use pass "
    "for a complete diagnosis, hold for missing evidence or needed graph work. coverage is "
    "[{start,end,basis}] in order and partitions the entire Arabic in positive contiguous spans. "
    "edgeAssessments is [{id,status,basis}] for every actual supplied graph edge in supplied order; "
    "status is exact, omitted, ambiguous, misattributed or graph-hold. A finding is "
    "{id,start,end,category,detail}; category is omission, attribution, other-fidelity or graph. "
    "Use exact Unicode code point offsets, zero-based inclusive start and exclusive end. "
    "Text explanations are nonempty, source-grounded, and identify explicit roles. A passing "
    "diagnosis includes at least one actionable source span. Preserve all protected formulas and "
    "meaning of every actor when describing remedies. No outside source or comparator English."
)


def capture_core_hold(current):
    previous = current.previous
    run.need(tuple(previous) == (*bilingual.recovery.PREFIX, "adjudication", "names"),
             "exact candidate through names and independent audit hold required")
    path, payload, task, launch, scripts = current.planned("audit", 1, previous)
    raw = run.encoded(payload)
    run.need(path.read_bytes() == raw and run.read(path.with_name("task.json")) == {"message": task, **launch},
             "original held audit task drift")
    worker = run.host.find_child(current.operator, launch["task_name"])
    run.need(worker is not None and worker.complete and (path.parent / "hold.json").is_file(),
             "actual independently captured audit hold required")
    manifest, observed = run.output_manifest(path.parent, "audit", raw)
    method = run.launch(current.profile["methods"]["audit"])
    coordinator, actor, receipt = run.host.capture_stage(
        current.operator, worker, run.host.launch_turn(current.operator, worker),
        run.launch(current.profile["coordinatorMethod"]), method, task,
        run.marker(raw), run.host.canonical(manifest), scripts, observed,
    )
    W.closed(observed, ("checkedUnitIds", "checks", "publicEligible", "unresolved"))
    run.need(observed["publicEligible"] is False and observed["checkedUnitIds"] == [u["id"] for u in current.packet["units"]]
             and observed["checks"] == list(W.AUDIT_CHECKS), "expected exact independent audit hold")
    return observed, {"coordinator": coordinator, "worker": actor, "records": receipt, "manifest": manifest}


def prepared(run_path):
    current = bilingual.BilingualRevisionRun(run_path)
    held, proof = capture_core_hold(current)
    prior = run.read(current.path / "bilingual-revision.json")
    earlier_h2 = run.read(run.pinned(prior["heldAudit"]))
    run.need(len(current.held_graphs) == 1, "this method qualifies one affected unit only")
    uid, graph = next(iter(current.held_graphs.items()))
    source = next(u for u in current.packet["units"] if u["id"] == uid)
    translations = [next(u["english"] for u in rows if u["id"] == uid) for rows in (
        current.original_adjudication["units"], current.previous["adjudication"]["units"]
    )]
    words = [[m.start(), m.end(), m[0]] for m in re.finditer(r"\S+", source["arabic"])]
    inputs = {
        "unit": source, "wordSpans": words, "orderedGraph": graph,
        "priorEnglish": translations[0], "currentEnglish": translations[1],
        "earlierBilingualHold": earlier_h2, "latestCoreAuditHold": held,
        "latestCoreAuditProofSha256": W.digest(proof),
        "frozenProfileSha256": current.packet["profileSha256"],
        "frozenSourceSha256": current.packet["sourceSha256"],
        "knownPolicies": {p.relative_to(run.ROOT).as_posix(): W.file_hash(p) for p in (
            Path(__file__).resolve(), Path(bilingual.__file__).resolve(), Path(wire.__file__).resolve(),
            Path(evidence.__file__).resolve(), Path(run.__file__).resolve(), Path(run.host.__file__).resolve(),
        )},
        "instructions": RULE,
    }
    return inputs


def qualify(inputs, output):
    W.closed(output, ("verdict", "unitId", "coverage", "edgeAssessments", "findings", "scopeBasis"))
    run.need(output["verdict"] == "pass" and output["unitId"] == inputs["unit"]["id"],
             "independent Arabic diagnosis held or changed unit")
    W.text(output["scopeBasis"])
    size = len(inputs["unit"]["arabic"])
    run.need(type(output["coverage"]) is list and type(output["edgeAssessments"]) is list
             and type(output["findings"]) is list and output["findings"], "exact diagnosis inventories required")
    cursor = 0
    for row in output["coverage"]:
        W.closed(row, ("start", "end", "basis"))
        run.need(type(row["start"]) is int and type(row["end"]) is int
                 and row["start"] == cursor < row["end"] <= size, "diagnosis coverage gap/overlap")
        W.text(row["basis"])
        cursor = row["end"]
    run.need(cursor == size, "entire Arabic unit must be diagnosed")
    for row in output["edgeAssessments"]:
        W.closed(row, ("id", "status", "basis"))
        run.need(row["status"] in {"exact", "omitted", "ambiguous", "misattributed"}, "graph facet requires hold")
        W.text(row["basis"])
    run.need([x["id"] for x in output["edgeAssessments"]] == [x["id"] for x in inputs["orderedGraph"]["edges"]],
             "every ordered graph edge requires an actual assessment")
    for row in output["findings"]:
        W.closed(row, ("id", "start", "end", "category", "detail"))
        W.identifier(row["id"])
        W.text(row["detail"])
        run.need(type(row["start"]) is int and type(row["end"]) is int and 0 <= row["start"] < row["end"] <= size
                 and row["category"] in {"omission", "attribution", "other-fidelity"}, "invalid/actionable graph finding")
    run.need(len({r["id"] for r in output["findings"]}) == len(output["findings"]), "duplicate diagnostic finding")
    return output


def operate(action, run_path, diagnostic_job, operator, out=None):
    inputs = prepared(run_path)
    job = jobs.job("source-review", operator, inputs)
    if action in ("prepare", "plan"):
        return jobs.operate_job(action, diagnostic_job, job)
    observed, proof = jobs.operate_job("authenticate", diagnostic_job, job)
    diagnosed = qualify(inputs, observed)
    out = run.private(out)
    run.save(out, {"version": 1, "kind": "private-authenticated-attribution-diagnosis-v1",
                   "sourceUnitId": diagnosed["unitId"], "diagnosis": diagnosed, "proof": proof,
                   "priorRun": str(run.private(run_path))})
    return run.pin(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "plan", "admit"))
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--job", required=True, type=Path)
    parser.add_argument("--operator", required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    print(run.host.canonical(operate(args.action, args.run, args.job, args.operator, args.out)))


if __name__ == "__main__":
    main()
