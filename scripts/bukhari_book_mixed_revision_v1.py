"""Compose one medium correction with independently captured low follow-up checks."""

import argparse
from pathlib import Path

import bukhari_book_attribution_diagnosis_v1 as diagnosis
import bukhari_book_core_revision_v1 as names
import bukhari_book_core_v1 as core
import bukhari_book_output_v1 as wire
import translation_book_evidence_v1 as evidence
import translation_run_input_capacity_v1 as capacity
import translation_run_v1 as run

W = run.workflow
MEDIUM = {"provider": "openai", "model": "gpt-6.2-sol", "reasoning": "medium"}
STAGES = ("adjudication", "names", "audit")
POLICIES = {"adjudication": MEDIUM, "names": evidence.METHOD, "audit": evidence.METHOD}
KIND = "private-bukhari-mixed-method-revision-v1"
CORRECTION_RULES = (
    "Independently verify and repair the entire single affected unit against its exact Arabic. "
    "Preserve every printed transmission expression, including a printed source-attribution "
    "link adjacent to direct questions. Render who asks, who responds, who transmits and who "
    "participates accurately. Check every diagnostic finding, every attested edge and all "
    "narrative content. The ordered graph is held fixed and is evidence to test. Do not amend "
    "the Arabic or graph. Retain exact protected formula literals and each required case-sensitive "
    "name occurrence. Keep the independent English natural, literal where needed, and faithful to "
    "distinct transmission verbs, speech and narrative sequence. No comparator wording. "
    "Return {verdict,unit,transmissions,diagnosisDecisions}. verdict is pass or hold. "
    "unit is {id,english,formulaTargets:[{occurrence}]}. Return every graph edge in order as "
    "{id,englishPhrase,occurrence,basis}. For each printed/explicit edge, englishPhrase must "
    "be the exact full English transmission relation in that revised unit and occurrence "
    "is its positive one-based exact case-sensitive match. Give distinct explicit edges distinct "
    "exact target spans; do not cite one translated transmission as evidence for another. Use null phrase and occurrence for "
    "unprinted edges; explain retained meaning in basis. diagnosisDecisions covers every supplied "
    "finding in order as {id,disposition,basis}; disposition is corrected or retained with "
    "Arabic-grounded basis; an independently diagnosed omission must be corrected. "
    "Any unresolved actionable defect is hold."
)
AUDIT_RULES = (
    "Audit the exact revised English, Arabic, occurrence-level names, attribution, formulas "
    "and diagnostic findings independently. Check explicitly that the printed transmission "
    "and speech attribution are both preserved. Return {audit,actionable}. audit has the "
    "specified ordinary Core keys. actionable is [] on a pass. When publicEligible is false, "
    "actionable contains every actual obstacle as {id,unitId,category,detail,start,end}, "
    "with an exact positive Arabic span, allowed finding category, and specific nonempty detail. "
    "A false result must have at least one actionable explanation. Human-only uncertainties "
    "are separate from actionable corrections."
)


def authenticate_diagnosis(config):
    W.closed(config, ("version", "original", "diagnosticJob", "diagnosticProof", "operator"))
    run.need(type(config["version"]) is int and config["version"] == 1, "unsupported mixed-method source")
    original = diagnosis.bilingual.BilingualRevisionRun(run.private(config["original"]))
    admitted = diagnosis.operate("admit", original.path, run.private(config["diagnosticJob"]),
                                  config["operator"], run.pinned(config["diagnosticProof"]))
    run.need(admitted == config["diagnosticProof"] and config["operator"] == original.packet["coordinatorSessionId"],
             "actual diagnosis and original source operator drift")
    result = run.read(run.pinned(admitted))
    return original, result["diagnosis"]


def declared_inputs(config, old, reviewed):
    uid = reviewed["unitId"]
    source = next(u for u in old.packet["units"] if u["id"] == uid)
    current = next(u for u in old.previous["adjudication"]["units"] if u["id"] == uid)
    return {
        "method": MEDIUM, "scopeUnit": source, "currentEnglish": current["english"],
        "orderedGraph": old.held_graphs[uid], "independentArabicDiagnosis": reviewed,
        "sourceProfileSha256": old.packet["profileSha256"], "sourceSha256": old.packet["sourceSha256"],
        "diagnosisSha256": config["diagnosticProof"]["sha256"],
        "formulaLiterals": run.source_formulas(source),
        "requiredNameLiteralCounts": names.exact_counts([a for a in old.adopter.name_anchors if a["unitId"] == uid]),
        "instructions": CORRECTION_RULES,
    }


def validate_correction(inputs, outcome, old):
    W.closed(outcome, ("verdict", "unit", "transmissions", "diagnosisDecisions"))
    run.need(outcome["verdict"] == "pass" and outcome["unit"]["id"] == inputs["scopeUnit"]["id"],
             "medium correction held or changed exact source scope")
    single = {"units": [inputs["scopeUnit"]]}
    translated = run.normalize_spans("adjudication", {"units": [outcome["unit"]]}, single, {})["units"][0]
    W.translated_units([translated], single)
    english = translated["english"]
    graph = inputs["orderedGraph"]
    run.need(type(outcome["transmissions"]) is list
             and [x["id"] for x in outcome["transmissions"]] == [x["id"] for x in graph["edges"]],
             "complete ordered transmission account required")
    targets = set()
    for edge, proof in zip(graph["edges"], outcome["transmissions"], strict=True):
        W.closed(proof, ("id", "englishPhrase", "occurrence", "basis"))
        W.text(proof["basis"])
        if edge["mode"] == "explicit":
            span = run.exact_span(english, proof["englishPhrase"], proof["occurrence"])
            coordinate = span["start"], span["end"]
            run.need(coordinate not in targets, "distinct explicit edges need distinct exact English target spans")
            targets.add(coordinate)
        else:
            run.need(proof["englishPhrase"] is None and proof["occurrence"] is None,
                     "unprinted link cannot be represented as an explicit translation predicate")
    findings = inputs["independentArabicDiagnosis"]["findings"]
    run.need(type(outcome["diagnosisDecisions"]) is list
             and [x["id"] for x in outcome["diagnosisDecisions"]] == [x["id"] for x in findings],
             "every independent Arabic diagnosis finding must be addressed in order")
    for finding, row in zip(findings, outcome["diagnosisDecisions"], strict=True):
        W.closed(row, ("id", "disposition", "basis"))
        if finding["category"] == "omission":
            run.need(row["disposition"] == "corrected", "independently diagnosed omission must be corrected")
        run.need(row["disposition"] in {"corrected", "retained"}, "unresolved actionable finding")
        W.text(row["basis"])
    frozen = old.previous["adjudication"]
    corrected = [translated if row["id"] == translated["id"] else row for row in frozen["units"]]
    run.need(english != inputs["currentEnglish"] and not names.name_deficits(corrected, old.adopter.name_anchors),
             "correction must restore fidelity and preserve exact name multiplicity in every unit")
    return old.adopter.output("adjudication", {"units": corrected, "decisions": frozen["decisions"]}, old.previous)


class Role:
    def __init__(self, directory, stage, operator_id, payload):
        self.directory, self.stage, self.payload = run.private(directory), stage, payload
        self.operator, self.operator_proof = run.verify_operator(operator_id, evidence.METHOD)
        self.raw = run.encoded(payload)
        self.exposure = capacity.check_input(self.raw)
        self.sha = run.host.digest(self.raw)
        self.path = self.directory / "attempts" / f"{stage}-01"
        self.scripts = capacity.task_scripts(self.directory, stage, 1, self.sha)
        prefix, suffix = self.scripts[1]
        self.task = "\n".join((
            f"Perform the separately qualified bounded revision role {stage}; input SHA-256 {self.sha}.",
            "Run the following exact functions.exec JavaScript (no fences).",
            self.scripts[0],
            "Use only the sealed supplied role input. Follow its instructions and closed output shape.",
            "Do not read other files or chats, browse, delegate, or accept steering.",
            "Run the following exact functions.exec JavaScript, replacing only RESULT_JSON with your compact strict JSON object.",
            prefix + "RESULT_JSON" + suffix,
            "Return only the one tool JSON manifest line verbatim. Report a hold with the required exact fields.",
        ))
        method = POLICIES[stage]
        self.launch = {"task_name": f"book_mixed_{stage}_{self.sha[:12]}", "model": method["model"],
                       "reasoning_effort": method["reasoning"], "fork_turns": "none"}

    def prepare(self):
        self.path.mkdir(parents=True, exist_ok=True)
        run.save(self.path / "input.json", self.payload)
        run.save(self.path / "task.json", {"message": self.task, **self.launch})
        return {"stage": self.stage, "inputSha256": self.sha, "taskPath": str(self.path / "task.json"),
                "markedBytes": len(self.exposure.encode("utf-8")), **self.launch}

    def actual(self):
        run.need(self.path.joinpath("input.json").read_bytes() == self.raw and
                 run.read(self.path / "task.json") == {"message": self.task, **self.launch},
                 "immutable stage transport or input drift")
        actor = run.host.find_child(self.operator, self.launch["task_name"])
        run.need(actor is not None and actor.complete, "actual independent mixed-method role required")
        manifest, value = run.output_manifest(self.path, self.stage, self.raw)
        expected = {**POLICIES[self.stage], "forkTurns": "none"}
        coordinator, observed, records = run.host.capture_stage(
            self.operator, actor, run.host.launch_turn(self.operator, actor),
            {**evidence.METHOD, "forkTurns": "none"}, expected, self.task, self.exposure,
            run.host.canonical(manifest), self.scripts, value,
        )
        proof = {"version": 1, "stage": self.stage, "operatorLaunch": self.operator_proof,
                 "coordinator": coordinator, "worker": observed, "launch": expected,
                 "manifest": manifest, "records": records}
        run.save(self.path / "capture.json", proof)
        return value, proof


def role_inputs(stage, config, old, diagnosed, latest, anchor_data):
    if stage == "adjudication":
        inputs = declared_inputs(config, old, diagnosed)
    else:
        inputs = {
            "method": POLICIES[stage], "units": old.packet["units"], "adjudication": latest["adjudication"],
            "qualifiedNames": old.adopter.name_anchors, "independentArabicDiagnosis": diagnosed,
            "graphByAffectedUnit": old.held_graphs, "stageProofs": anchor_data,
            "outputContract": wire.core_contract(stage, old.packet, latest),
            "instructions": run.STAGE_RULES[stage],
        }
        if stage == "names":
            inputs["instructions"] += (
                " qualifiedNames is the exact approved source/English anchor inventory. Reconcile every anchor "
                "with its own distinct exact target span and use targetOccurrence in the output."
            )
        if stage == "audit":
            inputs.update(names=latest["names"], checks=list(W.AUDIT_CHECKS),
                          allowedFindingCategories=list(W.CHECKS), instructions=AUDIT_RULES)
    return inputs | {"version": 1, "kind": KIND, "stage": stage,
                     "configurationSha256": W.digest(config), "adapterSha256": W.file_hash(Path(__file__))}


def validate_followup(stage, value, old, latest):
    if stage == "names":
        result = run.normalize_spans("names", value, old.packet, latest)
        old.adopter.output("names", result, latest)
        names.require_unique_targets(result["names"])
        W.validate_output("names", result, old.packet, old.profile, latest)
        return result
    W.closed(value, ("audit", "actionable"))
    run.need(type(value["actionable"]) is list, "actual actionable audit inventory required")
    if value["audit"].get("publicEligible") is not True:
        W.findings(value["actionable"], old.packet)
        run.need(value["actionable"], "audit hold lacks an exact source-based reason")
        raise run.InputError("independent composite eligibility audit is held")
    run.need(value["actionable"] == [], "eligible audit cannot leave actionable defects")
    W.validate_output("audit", value["audit"], old.packet, old.profile, latest)
    return value["audit"]


def operate(action, configuration, directory, stage):
    config = run.read(run.private(configuration))
    directory = run.private(directory)
    old, diagnosed = authenticate_diagnosis(config)
    if action == "prepare" and stage == "adjudication":
        directory.mkdir(exist_ok=True)
        claims = core.claim_snapshot(old.profile, directory, "prepare")
        W.check_claim(old.profile, [u["id"] for u in old.packet["units"]], claims, old.packet["issue"])
    previous = {key: old.previous[key] for key in names.PREFIX}
    proofs = {}
    for name in STAGES:
        payload = role_inputs(name, config, old, diagnosed, previous, proofs)
        job = Role(directory, name, config["operator"], payload)
        if name == stage and action == "prepare":
            return job.prepare()
        value, proof = job.actual()
        previous[name] = validate_correction(payload, value, old) if name == "adjudication" else validate_followup(name, value, old, previous)
        proofs[name] = {"sessionId": proof["worker"]["sessionId"], "capture": run.pin(job.path / "capture.json")}
        if name == stage and action == "admit":
            return {"stage": name, "result": run.pin(job.path / "output.json"), "proof": proofs[name]}
    run.need(action == "qualify", "unknown mixed-method operation")
    run.need(len({r["sessionId"] for r in proofs.values()}) == len(STAGES), "fresh distinct mixed-method reviewers required")
    return old, previous, proofs


def candidate(configuration, directory, *, live):
    old, previous, proofs = operate("qualify", configuration, directory, None)
    directory = run.private(directory)
    profile, packet = old.profile, old.packet
    ids = [u["id"] for u in packet["units"]]
    claims = (core.claim_snapshot(profile, directory, "submit") if live
              else run.read(directory / "claims-submit.json"))
    W.check_claim(profile, ids, claims, packet["issue"])
    original_run = old.original.original
    run.need(all(old.previous[stage] == original_run.previous[stage] for stage in names.PREFIX),
             "unchanged prefix differs from its originally authenticated results")
    original_workers = [run.read(original_run.path / f"{stage}.json")["host"]["sessionId"] for stage in names.PREFIX]
    diagnostic = run.read(run.pinned(run.read(run.private(configuration))["diagnosticProof"]))
    latest_workers = [item["sessionId"] for item in proofs.values()]
    all_actors = [*original_workers, diagnostic["proof"]["worker"]["sessionId"], *latest_workers]
    run.need(len(all_actors) == len(set(all_actors)), "semantic roles must have distinct real worker identities")
    preview = W.render(packet, previous, profile)
    report = directory / "review.html"
    if live and not report.exists():
        with report.open("x", encoding="utf-8", newline="\n") as output:
            output.write(preview)
    run.need(report.read_text(encoding="utf-8") == preview, "exact revised bilingual preview changed")
    revised = previous["adjudication"]
    final = {
        "version": 2, "kind": KIND, "workId": profile["workId"], "issue": packet["issue"],
        "sourceSha256": packet["sourceSha256"], "status": "agent_complete", "humanReview": "unreviewed",
        "comparisonPerformed": profile["englishComparison"]["enabled"], "limitations": profile["limitations"],
        "units": [{**{k: unit[k] for k in ("id", "kind", "location", "arabic")},
                   "english": translated["english"], "formulaTargets": translated["formulaTargets"]}
                  for unit, translated in zip(packet["units"], revised["units"], strict=True)],
        "names": previous["names"]["names"], "unresolved": previous["audit"]["unresolved"],
        "qualification": {
            "frozenCoreProfileSha256": packet["profileSha256"], "frozenRunId": packet["runId"],
            "unchangedPrefixStages": {name: {"receipt": run.pin(original_run.path / f"{name}.json"),
                                              "capture": run.pin(original_run.path / f"{name}-capture.json")}
                                       for name in names.PREFIX},
            "arabicDiagnosisOutputSha256": diagnostic["proof"]["manifest"]["outputSha256"],
            "subsequentProofs": proofs,
            "actualApprovedMethods": POLICIES, "configuration": run.pin(run.private(configuration)),
            "liveClaimSnapshotSha256": W.file_hash(directory / "claims-submit.json"),
            "presentationSha256": run.host.digest(preview.encode("utf-8")),
            "semanticSessions": all_actors,
        },
    }
    if live:
        run.save(directory / "submission.json", final)
    else:
        run.need(run.read(directory / "submission.json") == final, "compound revision did not reproduce")
    return run.pin(directory / "submission.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "admit", "submit", "verify"))
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--stage", choices=STAGES)
    args = parser.parse_args()
    if args.action in ("prepare", "admit"):
        run.need(args.stage in STAGES, "exact mixed method stage required")
        result = operate(args.action, args.config, args.run, args.stage)
    else:
        result = candidate(args.config, args.run, live=args.action == "submit")
    print(run.host.canonical(result))


if __name__ == "__main__":
    main()
