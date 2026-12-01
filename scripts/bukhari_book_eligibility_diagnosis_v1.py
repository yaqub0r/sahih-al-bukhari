"""Diagnose an authentic opaque eligibility hold against an unchanged complete Arabic packet."""

import argparse
from pathlib import Path
import re

import bukhari_book_attribution_diagnosis_v1 as host_diagnosis
import bukhari_book_core_strict_v1 as strict
import bukhari_book_eligibility_evidence_v1 as eligibility
import bukhari_book_names_v1 as jobs
import bukhari_book_production_v1 as production
import translation_book_evidence_v1 as evidence
import translation_run_v1 as run

W = run.workflow
RULE = (
    "Independently diagnose the exact current English and entire adopted Arabic packet against "
    "its ordered graph. The prior eligibility result did not state an actionable reason. Diagnose "
    "the actual record; do not claim knowledge of the prior auditor's unstated reason. Compare "
    "every printed relation, speaker, first-person phrase, chief action, title, name, formula and "
    "sourceNote. Pay close attention to the relationship between a quoted speaker and the person "
    "said to have narrated to that speaker. A genuinely held source uncertainty is compatible "
    "with faithful English and needs independent disclosure, even after an actionable error is "
    "resolved. Check whether any proposed public summary talks about private comparison rather "
    "than just the independently established uncertainty. Do not quote outside sources or author "
    "corrected English. Treat supplied edges as evidence to test. Hold if a graph or frozen carried "
    "unit needs work, or if a required Arabic-grounded diagnosis is impossible. "
    "Return {verdict,units,reasons,actionable}. verdict is pass only for complete actionable diagnosis "
    "of the owned English and a sound graph; hold if no remedy can be grounded. units is an array in "
    "exact packet order. Each row is {unitId,coverage,edges}, with coverage [{start,end,basis}] "
    "partitioning the entire Arabic from zero to its code point length, and edges [{id,status,basis}] "
    "including all supplied edges in exact order. Edge status is exact, omitted, misattributed, "
    "ambiguous, or graph-hold. Use concise, nonempty bases. reasons and actionable have the exact "
    "fields below. Give one nonempty reason for each supplied check ID in exact order. "
    "Match every actionable check by checkId to one or more actionable finding rows. Give "
    "each finding a distinct stable ID of at least three lowercase letters, digits, dots, "
    "underscores or hyphens beginning with a letter or digit. Use a positive exact owned "
    "Arabic span and its literal with zero-based, half-open Unicode code point offsets. "
    "An actionable finding must overlap each non-exact edge's printed phrase in its own "
    "unit. If that edge has no printed phrase, overlap either of its attested named endpoint "
    "spans. Hold if neither exact anchor exists. At least one actionable finding is required for pass."
)
EDGE_STATUS = ("exact", "omitted", "misattributed", "ambiguous", "graph-hold")


def prepared(original_path, ready_path):
    current = strict.StrictRun(original_path)
    ready_path = run.private(ready_path)
    ready = run.read(ready_path)
    binding = run.read(ready_path.parent / "qualification-binding.json")
    config = run.pinned(binding["configuration"])
    run.need(ready["profile"] == current.config["profile"]
             and production.bind_profile(config, ready_path.parent) == run.pin(ready_path),
             "eligibility diagnosis must use the authentic ready snapshot")
    held, held_proof = host_diagnosis.capture_core_hold(current)
    graph = run.read(run.pinned(binding["graph"]))
    units = current.packet["units"]
    run.need([unit["id"] for unit in units] == [unit["id"] for unit in graph["units"]],
             "eligibility graph and prepared packet differ")
    body = {
        "units": units,
        "wordSpans": {unit["id"]: [[m.start(), m.end(), m[0]] for m in re.finditer(r"\S+", unit["arabic"])]
                      for unit in units},
        "translation": current.previous["adjudication"]["units"],
        "orderedGraph": graph,
        "sourceNotes": current.adopter.notes,
        "qualifiedNames": current.adopter.name_anchors,
        "nameAudit": current.previous["names"],
        "originalEligibilityHold": held,
        "originalEligibilityProofSha256": W.digest(held_proof),
        "originalAdjudication": run.pin(current.path / "adjudication.json"),
        "sourceSha256": current.packet["sourceSha256"],
        "profileSha256": current.packet["profileSha256"],
        "ownedUnitIds": current.adopter.context["ownedUnitIds"],
        "policyFiles": {core_file.relative_to(run.ROOT).as_posix(): W.file_hash(core_file) for core_file in (
            Path(__file__).resolve(), Path(host_diagnosis.__file__).resolve(), Path(eligibility.__file__).resolve(),
            Path(strict.__file__).resolve(), Path(production.__file__).resolve(), Path(evidence.__file__).resolve(),
        )},
        "outputContract": {
            "checkIds": list(W.AUDIT_CHECKS), "reasonKeys": ["checkId", "status", "reason"],
            "reasonStatuses": list(eligibility.STATUSES),
            "actionableKeys": ["id", "checkId", "unitId", "start", "end", "literal", "detail"],
            "edgeStatuses": list(EDGE_STATUS),
        },
        "instructions": RULE,
    }
    return current, body, held_proof


def qualify(body, value):
    W.closed(value, ("verdict", "units", "reasons", "actionable"))
    run.need(value["verdict"] == "pass", "independent Arabic eligibility diagnosis held")
    run.need(type(value["units"]) is list, "independent diagnosis requires ordered whole source")
    units = body["units"]
    for source, graph, row in zip(units, body["orderedGraph"]["units"], value["units"], strict=True):
        W.closed(row, ("unitId", "coverage", "edges"))
        run.need(row["unitId"] == source["id"] and type(row["coverage"]) is list and type(row["edges"]) is list,
                 "diagnosis must account for every source and graph unit")
        cursor = 0
        for span in row["coverage"]:
            W.closed(span, ("start", "end", "basis"))
            start, end = span["start"], span["end"]
            run.need(type(start) is int and type(end) is int and start == cursor < end <= len(source["arabic"]),
                     "diagnosis has a source coverage gap or overlap")
            W.text(span["basis"])
            cursor = end
        run.need(cursor == len(source["arabic"]), "diagnosis needs complete source coverage")
        for edge in row["edges"]:
            W.closed(edge, ("id", "status", "basis"))
            run.need(edge["status"] in EDGE_STATUS[:-1], "graph defect requires review before English correction")
            W.text(edge["basis"])
        run.need([edge["id"] for edge in row["edges"]] == [edge["id"] for edge in graph["edges"]],
                 "diagnosis must assess every graph edge in order")
    findings = eligibility.validate_findings(value["reasons"], value["actionable"], units)
    run.need(bool(findings) and all(row["unitId"] in body["ownedUnitIds"] for row in findings),
             "diagnosis needs actionable findings on owned source only")
    for row, graph in zip(value["units"], body["orderedGraph"]["units"], strict=True):
        unit_findings = [item for item in findings if item["unitId"] == row["unitId"]]
        nodes = {node["id"]: node for node in graph["nodes"]}
        for observed, edge in zip(row["edges"], graph["edges"], strict=True):
            if observed["status"] == "exact":
                continue
            anchors = [edge] if edge["start"] is not None else [nodes[edge[key]] for key in ("from", "to")]
            run.need(any(span["start"] is not None and span["start"] < item["end"] and item["start"] < span["end"]
                         for span in anchors for item in unit_findings),
                     "defective printed relation needs an overlapping actionable source finding")
    return value


def authenticate(original, ready, job_path, operator):
    current, body, prior_hold = prepared(original, ready)
    job = jobs.job("source-review", operator, body)
    value, proof = jobs.operate_job("authenticate", job_path, job)
    diagnosed = qualify(body, value)
    binding = run.read(run.private(ready).parent / "qualification-binding.json")
    known_actors = {*current.sessions, *binding["semanticSessions"], prior_hold["worker"]["sessionId"], operator}
    run.need(proof["worker"]["sessionId"] not in known_actors, "diagnosis must be an independent fresh semantic actor")
    return current, diagnosed, prior_hold, proof


def operate(action, original, ready, job_path, operator, out=None):
    if action in ("prepare", "plan"):
        _, body, _ = prepared(original, ready)
        return jobs.operate_job(action, job_path, jobs.job("source-review", operator, body))
    _, value, earlier, proof = authenticate(original, ready, job_path, operator)
    out = run.private(out)
    run.save(out, {"version": 1, "kind": "private-core-eligibility-diagnosis-v1",
                   "original": str(run.private(original)), "ready": run.pin(run.private(ready)),
                   "heldAudit": run.pin(run.private(original) / "attempts/audit-01/output.json"),
                   "heldAuditProofSha256": W.digest(earlier), "diagnosis": value, "proof": proof})
    return run.pin(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "plan", "admit"))
    for arg in ("original", "ready", "job"):
        parser.add_argument("--" + arg, type=Path, required=True)
    parser.add_argument("--operator", required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = operate(args.action, args.original, args.ready, args.job, args.operator, args.out)
    print(run.host.canonical(result))


if __name__ == "__main__":
    main()
