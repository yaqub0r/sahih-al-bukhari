"""Adjudicate an exact verbatim composition without reusing a held whole draft."""

import argparse
from pathlib import Path

import bukhari_book_mixed_revision_v1 as mixed
import bukhari_book_names_v1 as jobs
import translation_run_v1 as run

W = run.workflow
KIND = "private-bukhari-adjudicated-verbatim-composition-v1"
POLICY = run.ROOT / "docs/decisions/bukhari-scoped-verbatim-revision-v1.md"
RULES = (
    "Independently adjudicate the exact sealed proposed English against the entire Arabic unit. "
    "Return accept or hold with independently grounded reasons. You cannot author replacement English. "
    "Preserve every printed transmission predicate, distinguish who asks and responds, and check every "
    "exact formula plus all narrative meaning. The unchanged graph and prior findings are evidence to "
    "test. The actual earlier medium draft was held; only the located insertion is in the proposed prose. "
    "The visible second English mention used to clarify a pronoun does not create a second printed narrator. "
    "Return exactly {verdict,unitId,englishSha256,coverage,edgeChecks,attribution,formulas,findings,basis}. "
    "Use verdict accept or hold. Match the supplied unit ID and exact proposedEnglishSha256. "
    "coverage is [{start,end,basis}] and partitions every Arabic code point in ascending order with positive "
    "spans. edgeChecks is [{id,status,basis}] for each exact graph edge in order. On an accept use "
    "status preserved for printed edges and implicit-retained for an unprinted edge. attribution and formulas "
    "are pass or hold. An accept requires both pass and findings: []. For a hold put each actual issue in "
    "findings [{id,start,end,detail}] with exact Arabic span. Basis fields are nonempty. "
    "Do not return or propose new English."
)


def sha(text):
    return run.host.digest(text.encode("utf-8"))


def prepared(config_path):
    config_path = run.private(config_path)
    config = run.read(config_path)
    W.closed(config, ("version", "mixedConfig", "mixedRun", "proposal", "reviewJob"))
    run.need(type(config["version"]) is int and config["version"] == 1, "unsupported composition")
    method_config = run.read(run.pinned(config["mixedConfig"]))
    original, diagnosed = mixed.authenticate_diagnosis(method_config)
    prior = {stage: original.previous[stage] for stage in mixed.names.PREFIX}
    medium_input = mixed.role_inputs("adjudication", method_config, original, diagnosed, prior, {})
    medium_role = mixed.Role(run.private(config["mixedRun"]), "adjudication", method_config["operator"], medium_input)
    medium_output, medium_proof = medium_role.actual()
    uid = diagnosed["unitId"]
    current = original.previous["adjudication"]
    source = next(u for u in original.packet["units"] if u["id"] == uid)
    old = next(u for u in current["units"] if u["id"] == uid)
    held = medium_output["unit"]
    run.need(held["id"] == uid and mixed.names.name_deficits(
        [held if u["id"] == uid else u for u in current["units"]], original.adopter.name_anchors),
        "the recorded whole medium result must remain held on exact names")
    proposal = run.read(run.pinned(config["proposal"]))
    run.need(proposal["status"] == "proposed-pending-independent-policy-and-semantic-review"
             and proposal["sourceUnitId"] == uid and proposal["sourceAuthority"] == original.config["source"]
             and proposal["unitArabicSha256"] == sha(source["arabic"])
             and proposal["oldEnglishSha256"] == sha(old["english"])
             and proposal["heldMediumEnglishSha256"] == sha(held["english"])
             and proposal["heldMediumInput"] == run.pin(medium_role.path / "input.json")
             and proposal["heldMediumOutput"] == run.pin(medium_role.path / "output.json")
             and proposal["heldMediumCapture"] == run.pin(medium_role.path / "capture.json")
             and proposal["frozenCaseCorrectAdjudication"] == run.pin(original.path / "adjudication.json"),
             "proposed composition differs from exact originally held source inputs")
    operation, = proposal["operations"]
    start, end = operation["oldEnglishCodePointSpan"]
    a, z = operation["heldMediumEnglishCodePointSpan"]
    graph = original.held_graphs[uid]
    edge = next(e for e in graph["edges"] if e["id"] == operation["sourceTransmissionEdgeId"])
    stated = next(row for row in medium_output["transmissions"] if row["id"] == edge["id"])
    literal = run.exact_span(held["english"], stated["englishPhrase"], stated["occurrence"])
    inserted = held["english"][a:z]
    run.need(operation["type"] == "insert-verbatim" and type(start) is int and start == end
             and 0 <= start <= len(old["english"]) and a == literal["start"] and z == literal["end"] + 2
             and inserted == operation["addedText"] == stated["englishPhrase"] + ", "
             and edge["mode"] == "explicit"
             and operation["sourceArabicCodePointSpan"] == [edge["start"], edge["end"]]
             and operation["sourceArabicLiteralSha256"] == sha(source["arabic"][edge["start"]:edge["end"]]),
             "only the located exact printed medium relation may be inserted")
    before, after = old["english"][:start], old["english"][start:]
    prefix, suffix = ({"bytes": len(s.encode("utf-8")), "sha256": sha(s)} for s in (before, after))
    run.need(operation["oldEnglishByteSpan"] == [prefix["bytes"]] * 2
             and operation["heldMediumEnglishByteSpan"] == [len(held["english"][:i].encode("utf-8")) for i in (a, z)]
             and proposal["identicalOldPrefix"] == prefix and proposal["identicalOldSuffix"] == suffix
             and not any(span["start"] < start < span["end"] for span in old["formulaTargets"]),
             "exact unchanged byte ranges or formula integrity changed")
    targets = [
        {"start": span["start"] + len(inserted) * (span["start"] >= start),
         "end": span["end"] + len(inserted) * (span["end"] > start)}
        for span in old["formulaTargets"]
    ]
    composed = {**old, "english": before + inserted + after, "formulaTargets": targets}
    rows = [composed if u["id"] == uid else u for u in current["units"]]
    run.need(rows == proposal["proposedUnits"] and sha(composed["english"]) == proposal["newEnglishSha256"]
             and proposal["adjudicationDecisionsUnchangedSha256"] == W.digest(current["decisions"])
             and not mixed.names.name_deficits(rows, original.adopter.name_anchors),
             "composition changed another unit or exact name/adjudication binding")
    W.translated_units(rows, original.packet)
    graph_pin = run.read(original.path / "bilingual-revision.json")["graph"]
    run.need(proposal["graph"] == graph_pin and proposal["independentDiagnosis"] == method_config["diagnosticProof"],
             "exact graph or independent diagnosis differs")
    relation_names = [row for row in original.adopter.name_anchors
                      if row["unitId"] == uid and row["start"] >= edge["end"]
                      and not source["arabic"][edge["end"]:row["start"]].strip()
                      and inserted.count(row["english"]) == 1]
    relation_name, = relation_names
    position = start + inserted.index(relation_name["english"])
    relation_role = {
        **{field: relation_name[field] for field in ("unitId", "nameId", "start", "end")},
        "targetStart": position, "targetEnd": position + len(relation_name["english"]),
    }
    inputs = {
        "source": source, "graph": graph, "independentArabicDiagnosis": diagnosed,
        "proposedEnglish": composed["english"], "proposedEnglishSha256": proposal["newEnglishSha256"],
        "formulaLiterals": run.source_formulas(source), "qualifiedNames": [
            row for row in original.adopter.name_anchors if row["unitId"] == uid],
        "verbatimOperation": operation, "printedRelationName": relation_role,
        "proposalSha256": config["proposal"]["sha256"],
        "policySha256": W.file_hash(POLICY), "adapterSha256": W.file_hash(Path(__file__)),
        "heldMediumOutputSha256": medium_proof["manifest"]["outputSha256"], "instructions": RULES,
    }
    prior["adjudication"] = {"units": rows, "decisions": current["decisions"]}
    return config, method_config["operator"], original, diagnosed, prior, inputs, medium_proof


def review_only(inputs, value):
    W.closed(value, ("verdict", "unitId", "englishSha256", "coverage", "edgeChecks",
                     "attribution", "formulas", "findings", "basis"))
    run.need(value["verdict"] == "accept" and value["unitId"] == inputs["source"]["id"]
             and value["englishSha256"] == inputs["proposedEnglishSha256"] and value["attribution"] == "pass"
             and value["formulas"] == "pass" and value["findings"] == [],
             "fresh independent review-only Arabic adjudication held")
    W.text(value["basis"])
    cursor, size = 0, len(inputs["source"]["arabic"])
    run.need(type(value["coverage"]) is list and type(value["edgeChecks"]) is list,
             "complete independent Arabic and graph inventories required")
    for item in value["coverage"]:
        W.closed(item, ("start", "end", "basis"))
        run.need(type(item["start"]) is int and type(item["end"]) is int and item["start"] == cursor < item["end"] <= size,
                 "fresh Arabic adjudication coverage gap or overlap")
        W.text(item["basis"])
        cursor = item["end"]
    run.need(cursor == size, "fresh Arabic adjudication must cover the entire unit")
    for edge, row in zip(inputs["graph"]["edges"], value["edgeChecks"], strict=True):
        W.closed(row, ("id", "status", "basis"))
        status = "preserved" if edge["mode"] == "explicit" else "implicit-retained"
        run.need(row["id"] == edge["id"] and row["status"] == status, "whole source transmission review changed")
        W.text(row["basis"])
    return value


def operate(action, config_path, directory, stage):
    config, operator, original, diagnosis, previous, inputs, medium_proof = prepared(config_path)
    directory = run.private(directory)
    role = jobs.job("source-review", operator, inputs)
    if stage == "review" and action in ("prepare", "plan"):
        if action == "prepare":
            directory.mkdir(exist_ok=True)
            claims = mixed.core.claim_snapshot(original.profile, directory, "prepare")
            W.check_claim(original.profile, [u["id"] for u in original.packet["units"]], claims, original.packet["issue"])
        return jobs.operate_job(action, config["reviewJob"], role)
    output, proof = jobs.operate_job("authenticate", config["reviewJob"], role)
    review_only(inputs, output)
    proof_file = directory / "review-only-capture.json"
    run.save(proof_file, proof)
    proofs = {"review": {"sessionId": proof["worker"]["sessionId"], "capture": run.pin(proof_file)}}
    if stage == "review" and action == "admit":
        return proofs["review"]
    for name in ("names", "audit"):
        payload = mixed.role_inputs(name, config, original, diagnosis, previous, proofs)
        payload.update(compositionKind=KIND, exactProposalSha256=config["proposal"]["sha256"],
                       independentReviewOutputSha256=proof["manifest"]["outputSha256"],
                       compositionPolicySha256=W.file_hash(POLICY))
        if name == "names":
            payload["printedRelationName"] = inputs["printedRelationName"]
            payload["instructions"] += (
                " Bind the printed source name immediately following the restored relation to its "
                "own occurrence inside that exact inserted English relation. The second English "
                "mention clarifies an Arabic pronoun and is not a second printed name."
            )
        job = mixed.Role(directory, name, operator, payload)
        if name == stage and action == "prepare":
            return job.prepare()
        value, actual = job.actual()
        previous[name] = mixed.validate_followup(name, value, original, previous)
        if name == "names":
            exact = inputs["printedRelationName"]
            run.need(any(all(row[field] == expected for field, expected in exact.items())
                         for row in previous["names"]["names"]),
                     "printed source name must bind the exact restored relation occurrence")
        proofs[name] = {"sessionId": actual["worker"]["sessionId"], "capture": run.pin(job.path / "capture.json")}
        if name == stage and action == "admit":
            return proofs[name]
    run.need(action == "qualify", "unknown private composition state")
    return original, previous, proofs, config, medium_proof


def candidate(config_path, directory, *, live):
    directory = run.private(directory)
    original, completed, proofs, config, medium_proof = operate("qualify", config_path, directory, None)
    packet, profile = original.packet, original.profile
    claims = mixed.core.claim_snapshot(profile, directory, "submit") if live else run.read(directory / "claims-submit.json")
    W.check_claim(profile, [u["id"] for u in packet["units"]], claims, packet["issue"])
    first = original.original.original
    prefix = {name: {"receipt": run.pin(first.path / f"{name}.json"),
                     "capture": run.pin(first.path / f"{name}-capture.json")} for name in mixed.names.PREFIX}
    sessions = [run.read(run.pinned(record["receipt"]))["host"]["sessionId"] for record in prefix.values()]
    sessions.extend(proof["sessionId"] for proof in proofs.values())
    run.need(len(sessions) == len(set(sessions)) and medium_proof["worker"]["sessionId"] not in sessions,
             "held author and actual independent semantic stages must remain distinct")
    html = W.render(packet, completed, profile)
    rendering = directory / "review.html"
    if live and not rendering.exists():
        with rendering.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(html)
    run.need(rendering.read_text(encoding="utf-8") == html, "exact independent review presentation changed")
    final = {
        "version": 2, "kind": KIND, "workId": profile["workId"], "issue": packet["issue"],
        "sourceSha256": packet["sourceSha256"], "status": "agent_complete", "humanReview": "unreviewed",
        "comparisonPerformed": profile["englishComparison"]["enabled"], "limitations": profile["limitations"],
        "units": [{**{name: unit[name] for name in ("id", "kind", "location", "arabic")},
                   "english": target["english"], "formulaTargets": target["formulaTargets"]}
                  for unit, target in zip(packet["units"], completed["adjudication"]["units"], strict=True)],
        "names": completed["names"]["names"], "unresolved": completed["audit"]["unresolved"],
        "qualification": {
            "frozenCoreProfileSha256": packet["profileSha256"], "frozenRunId": packet["runId"],
            "unchangedOriginalPrefix": prefix, "proposal": config["proposal"], "freshApprovedReviewStages": proofs,
            "heldMediumUse": {"wholeDraftAdmitted": False, "purpose": "one exact verbatim source relation",
                              "resultSha256": medium_proof["manifest"]["outputSha256"], "method": medium_proof["launch"]},
            "configuration": run.pin(run.private(config_path)), "presentationSha256": sha(html),
            "liveClaimSnapshotSha256": W.file_hash(directory / "claims-submit.json"), "semanticSessions": sessions,
        },
    }
    out = directory / "submission.json"
    if live:
        run.save(out, final)
    else:
        run.need(run.read(out) == final, "exact independently adjudicated composition changed")
    return run.pin(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "plan", "admit", "submit", "verify"))
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--stage", choices=("review", "names", "audit"))
    args = parser.parse_args()
    if args.action in ("submit", "verify"):
        result = candidate(args.config, args.run, live=args.action == "submit")
    else:
        run.need(args.stage is not None and (args.action, args.stage) not in {("plan", "names"), ("plan", "audit")},
                 "exact supported operation and stage required")
        result = operate(args.action, args.config, args.run, args.stage)
    print(run.host.canonical(result))


if __name__ == "__main__":
    main()
