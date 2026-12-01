"""Recover an authentic eligibility hold using narrowly bounded English edits."""

import argparse
from pathlib import Path

import bukhari_book_core_revision_v1 as recovery
import bukhari_book_core_v1 as core
import bukhari_book_eligibility_diagnosis_v1 as diagnose
import bukhari_book_eligibility_evidence_v1 as eligibility
import bukhari_book_mixed_revision_v1 as mixed
import bukhari_book_output_v1 as wire
import translation_run_v1 as run

W = run.workflow
KIND = "private-bukhari-mixed-eligibility-recovery-v1"
BINDING = "eligibility-recovery.json"


def checked_patches(configuration, diagnosis, original_rows):
    W.closed(configuration, ("version", "original", "ready", "diagnosticJob", "operator", "targets", "summaryFindings"))
    run.need(type(configuration["version"]) is int and configuration["version"] == 1
             and type(configuration["targets"]) is list and configuration["targets"]
             and type(configuration["summaryFindings"]) is list, "closed eligibility recovery scope required")
    findings = {row["id"]: row for row in diagnosis["actionable"]}
    seen = set()
    for item in configuration["summaryFindings"]:
        run.need(item in findings and item not in seen and findings[item]["checkId"] == "public_eligibility",
                 "only actual public-summary findings may defer to the new audit")
        seen.add(item)
    earlier = {row["id"]: row["english"] for row in original_rows}
    selected = {}
    for target in configuration["targets"]:
        W.closed(target, ("unitId", "start", "end", "literal", "findingIds"))
        uid, start, end = target["unitId"], target["start"], target["end"]
        text = earlier.get(uid)
        run.need(uid not in selected and text is not None and type(start) is int and type(end) is int
                 and 0 <= start < end <= len(text) and target["literal"] == text[start:end]
                 and type(target["findingIds"]) is list and target["findingIds"], "invalid exact English edit boundary")
        for item in target["findingIds"]:
            run.need(item in findings and item not in seen and findings[item]["unitId"] == uid,
                     "English patch must bind distinct actual findings for the same unit")
            seen.add(item)
        selected[uid] = target
    run.need(seen == set(findings), "a genuine eligibility finding is missing from the recovery")
    return selected


def review(configuration_path):
    configuration_path = run.private(configuration_path)
    configuration = run.read(configuration_path)
    original, diagnosis, hold, evidence = diagnose.authenticate(
        run.private(configuration["original"]), run.pinned(configuration["ready"]),
        run.private(configuration["diagnosticJob"]), configuration["operator"],
    )
    selected = checked_patches(configuration, diagnosis, original.previous["adjudication"]["units"])
    expected = {
        "version": 1, "kind": "private-bukhari-eligibility-recovery-v1",
        "configuration": run.pin(configuration_path), "adapterSha256": W.file_hash(Path(__file__)),
        "policies": {core.relative(Path(module.__file__)): W.file_hash(Path(module.__file__))
                     for module in (diagnose, recovery, core, eligibility, mixed, wire, run, run.host)},
        "originalAuditProofSha256": W.digest(hold), "diagnosisProofSha256": W.digest(evidence),
        "diagnosisSha256": W.digest(diagnosis),
    }
    earlier_actors = {*original.sessions, hold["worker"]["sessionId"], evidence["worker"]["sessionId"]}
    return original, diagnosis, selected, expected, earlier_actors


def verify_english(before, after, targets):
    run.need(after["decisions"] == before["decisions"], "recovery changed a frozen finding decision")
    for old, revised in zip(before["units"], after["units"], strict=True):
        target = targets.get(old["id"])
        if target is None:
            run.need(revised == old, "recovery changed a frozen unaffected unit")
            continue
        start, end = target["start"], target["end"]
        old_english, changed = old["english"], revised["english"]
        prefix, suffix = old_english[:start], old_english[end:]
        run.need(changed != old_english and changed.startswith(prefix) and changed.endswith(suffix)
                 and len(changed) >= len(prefix) + len(suffix),
                 "English changed beyond the exact independently reviewed edit range")


def correction_input(original, diagnosis, selected, graph):
    source_by_id = {row["id"]: row for row in original.packet["units"]}
    english_by_id = {row["id"]: row for row in original.previous["adjudication"]["units"]}
    graph_by_id = {row["id"]: row for row in graph["units"]}
    english_ids = {value for row in selected.values() for value in row["findingIds"]}
    return {
        "affected": [{"source": source_by_id[uid], "english": english_by_id[uid], "graph": graph_by_id[uid],
                      "approvedEdit": target}
                     for uid, target in selected.items()],
        "sourceNotes": [note for note in original.adopter.notes if note["unitId"] in selected],
        "actionable": [item for item in diagnosis["actionable"] if item["id"] in english_ids],
        "requiredNameLiteralCounts": recovery.exact_counts(
            [row for row in original.adopter.name_anchors if row["unitId"] in selected]
        ),
        "instructions": (
            "Independently check the two supplied units and their exact graph before authoring. "
            "Repair only the explicit old-English edit ranges. Use the exactly printed Arabic "
            "subjects, recipients and transmission phrases, and preserve ordinary narrative sequence "
            "without adding a temporal connective. The Arabic source note remains human-only. "
            "Do not write a new unit or discuss the external comparator. Return the closed object "
            "{verdict,patches,transmissions,findings}. verdict is pass or hold. patches are one "
            "{unitId,start,end,replacement} per supplied affected unit in order. Copy the exact "
            "approved zero-based start/end code point positions; replacement is only the new "
            "English text inside that range. Keep its necessary spaces and punctuation. "
            "Reconstruct complete English mentally with all other characters and protected formulas "
            "fixed. Retain every case-sensitive English name count in the reconstructed unit. "
            "For every supplied graph edge, in affected unit order then edge order, return "
            "{unitId,edgeId,englishPhrase,occurrence,basis}. When the edge has a printed Arabic "
            "span, including a suspended or uncertain connection with a printed cue, cite the exact "
            "matching English cue or transmission relation in the complete reconstructed text. Use a "
            "distinct exact target span for each printed edge and a positive one-based case-sensitive "
            "occurrence. Explain suspended or uncertain underlying links as such without implying "
            "continuity. Only when the Arabic edge has no printed span are phrase and occurrence "
            "both null; explain the unprinted relation in basis. "
            "For every supplied finding in exact order return {id,basis}, explaining how the exact "
            "repair addresses the independently diagnosed issue. Treat any uncorrected actionable defect "
            "as hold. Bases must be specific nonempty Arabic-grounded text."
        ),
    }


def patched_unit(unit, patch, target):
    W.closed(patch, ("unitId", "start", "end", "replacement"))
    start, end = target["start"], target["end"]
    run.need(patch["unitId"] == target["unitId"] and type(patch["start"]) is int and type(patch["end"]) is int
             and (patch["start"], patch["end"]) == (start, end) and type(patch["replacement"]) is str,
             "correction exceeded the exact reviewed English edit range")
    length_change = len(patch["replacement"]) - (end - start)
    offsets = []
    for anchor in unit["formulaTargets"]:
        run.need(anchor["end"] <= start or anchor["start"] >= end, "English edit overlaps a protected formula")
        shift = length_change if anchor["start"] >= end else 0
        offsets.append({"start": anchor["start"] + shift, "end": anchor["end"] + shift})
    return {**unit, "english": unit["english"][:start] + patch["replacement"] + unit["english"][end:],
            "formulaTargets": offsets}


def validate_correction(body, value, original, selected):
    W.closed(value, ("verdict", "patches", "transmissions", "findings"))
    run.need(value["verdict"] == "pass" and all(type(value[key]) is list for key in ("patches", "transmissions", "findings")),
             "scoped medium correction held or malformed")
    affected = body["affected"]
    changed = {item["source"]["id"]: patched_unit(item["english"], patch, item["approvedEdit"])
               for item, patch in zip(affected, value["patches"], strict=True)}
    ordered = [(item["source"]["id"], edge) for item in affected for edge in item["graph"]["edges"]]
    spans = set()
    for (uid, edge), proof in zip(ordered, value["transmissions"], strict=True):
        W.closed(proof, ("unitId", "edgeId", "englishPhrase", "occurrence", "basis"))
        W.text(proof["basis"])
        run.need((proof["unitId"], proof["edgeId"]) == (uid, edge["id"]), "require every affected edge in exact order")
        if edge["start"] is not None:
            span = run.exact_span(changed[uid]["english"], proof["englishPhrase"], proof["occurrence"])
            key = (uid, span["start"], span["end"])
            run.need(key not in spans, "each printed edge needs a distinct exact English target span")
            spans.add(key)
        else:
            run.need(proof["englishPhrase"] is None and proof["occurrence"] is None,
                     "an unprinted relation cannot assert an explicit English anchor")
    for item, addressed in zip(body["actionable"], value["findings"], strict=True):
        W.closed(addressed, ("id", "basis"))
        W.text(addressed["basis"])
        run.need(addressed["id"] == item["id"], "each diagnosed English finding must be addressed")
    old = original.previous["adjudication"]
    revised = {"units": [changed.get(row["id"], row) for row in old["units"]], "decisions": old["decisions"]}
    W.translated_units(revised["units"], original.packet)
    verify_english(old, revised, selected)
    run.need(not recovery.name_deficits(revised["units"], original.adopter.name_anchors),
             "correction must retain the exact case-sensitive name inventory")
    original.adopter.output("adjudication", revised, original.previous)
    W.validate_output("adjudication", revised, original.packet, original.profile, original.previous)
    return revised


def role_input(stage, config, binding, original, diagnosis, selected, graph, previous, proofs):
    if stage == "adjudication":
        body = correction_input(original, diagnosis, selected, graph)
    else:
        body = {"units": original.packet["units"], "adjudication": previous["adjudication"],
                "qualifiedNames": original.adopter.name_anchors, "sourceNotes": original.adopter.notes,
                "correctionProofs": proofs, "outputContract": wire.core_contract(stage, original.packet, previous)}
        if stage == "names":
            body["instructions"] = run.STAGE_RULES["names"] + (
                " Use the supplied qualifiedNames inventory. Return a distinct exact target span for every "
                "required actual occurrence, using its case-sensitive targetOccurrence selector."
            )
        else:
            body = eligibility.audit_envelope({**body, "rules": run.STAGE_RULES["audit"]})
            body["instructions"] = body.pop("rules") + (
                " Independently verify the diagnosed father-to-Said hearing relation and the opening narrative "
                "sequence. Review each deferred public-summary finding independently. Describe the disputed "
                "source wording and absent full antecedent in independently written public summaries. "
                "No private comparator or evaluation procedure belongs in those summaries."
            )
            body.update(names=previous["names"], checks=list(W.AUDIT_CHECKS), orderedGraph=graph,
                        deferredPublicSummary=[row for row in diagnosis["actionable"]
                                               if row["id"] in config["summaryFindings"]])
    return {**body, "version": 1, "kind": KIND, "stage": stage, "method": mixed.POLICIES[stage],
            "configurationSha256": binding["configuration"]["sha256"], "bindingSha256": W.digest(binding)}


def verify_followup(stage, value, original, previous):
    if stage == "names":
        result = run.normalize_spans("names", value, original.packet, previous)
        original.adopter.output("names", result, previous)
        recovery.require_unique_targets(result["names"])
    else:
        result = eligibility.legacy_audit(value, original.packet["units"])
    W.validate_output(stage, result, original.packet, original.profile, previous)
    return result


def operate(action, configuration, directory, stage=None):
    configuration, directory = run.private(configuration), run.private(directory)
    config = run.read(configuration)
    original, diagnosis, selected, binding, earlier_actors = review(configuration)
    run.need(directory != original.path and config["operator"] == original.packet["coordinatorSessionId"],
             "mixed correction must preserve its actual original operator and run")
    ready = run.pinned(config["ready"])
    original_binding = run.read(ready.parent / "qualification-binding.json")
    graph = run.read(run.pinned(original_binding["graph"]))
    if action == "prepare" and stage == "adjudication":
        directory.mkdir(exist_ok=True)
        claims = core.claim_snapshot(original.profile, directory, "prepare")
        W.check_claim(original.profile, [u["id"] for u in original.packet["units"]], claims, original.packet["issue"])
        run.save(directory / BINDING, binding)
    run.need(run.read(directory / BINDING) == binding, "reviewed mixed correction binding changed")
    previous = {name: original.previous[name] for name in recovery.PREFIX}
    proofs = {}
    reserved = earlier_actors | set(original_binding["semanticSessions"])
    for name in mixed.STAGES:
        body = role_input(name, config, binding, original, diagnosis, selected, graph, previous, proofs.copy())
        job = mixed.Role(directory, name, config["operator"], body)
        if name == stage and action == "prepare":
            return job.prepare()
        value, proof = job.actual()
        worker = proof["worker"]["sessionId"]
        run.need(worker not in reserved, "mixed correction requires distinct actual workers")
        reserved.add(worker)
        try:
            previous[name] = (validate_correction(body, value, original, selected) if name == "adjudication"
                              else verify_followup(name, value, original, previous))
        except (ValueError, TypeError, KeyError) as error:
            if action == "admit" and name == stage:
                run.save(job.path / "hold.json", {"kind": "semantic-or-artifact", "reason": str(error)})
            raise
        proofs[name] = {"sessionId": worker, "capture": run.pin(job.path / "capture.json")}
        if name == stage and action == "admit":
            return {"stage": name, "result": run.pin(job.path / "output.json"), "proof": proofs[name]}
    run.need(action == "qualify", "unknown exact mixed correction operation")
    return original, previous, proofs, binding


def candidate(configuration, directory, *, live):
    original, previous, proofs, binding = operate("qualify", configuration, directory)
    directory = run.private(directory)
    packet, profile = original.packet, original.profile
    claims = (core.claim_snapshot(profile, directory, "submit") if live
              else run.read(directory / "claims-submit.json"))
    W.check_claim(profile, [row["id"] for row in packet["units"]], claims, packet["issue"])
    preview = W.render(packet, previous, profile)
    report = directory / "review.html"
    if live and not report.exists():
        with report.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(preview)
    run.need(report.read_text(encoding="utf-8") == preview, "sealed bilingual presentation differs")
    final = {
        "version": 2, "kind": KIND, "workId": profile["workId"], "issue": packet["issue"],
        "sourceSha256": packet["sourceSha256"], "status": "agent_complete", "humanReview": "unreviewed",
        "comparisonPerformed": profile["englishComparison"]["enabled"], "limitations": profile["limitations"],
        "units": [{**{key: source[key] for key in ("id", "kind", "location", "arabic")},
                   "english": target["english"], "formulaTargets": target["formulaTargets"]}
                  for source, target in zip(packet["units"], previous["adjudication"]["units"], strict=True)],
        "names": previous["names"]["names"], "unresolved": previous["audit"]["unresolved"],
        "qualification": {
            "frozenCoreProfileSha256": packet["profileSha256"], "frozenRunId": packet["runId"],
            "diagnosisProofSha256": binding["diagnosisProofSha256"], "originalHoldSha256": binding["originalAuditProofSha256"],
            "unchangedPrefixStages": {
                name: {key: run.pin(original.path / (name + suffix + ".json"))
                       for key, suffix in (("receipt", ""), ("capture", "-capture"))}
                for name in recovery.PREFIX},
            "subsequentProofs": proofs, "actualApprovedMethods": mixed.POLICIES,
            "configuration": binding["configuration"],
            "liveClaimSnapshotSha256": W.file_hash(directory / "claims-submit.json"),
            "semanticSessions": [run.read(original.path / f"{name}.json")["host"]["sessionId"] for name in recovery.PREFIX]
                                + [proofs[name]["sessionId"] for name in mixed.STAGES],
        },
    }
    run.need(len(set(final["qualification"]["semanticSessions"])) == 7, "mixed Core actors must remain independent")
    core.carry.validate_carried(original.adopter.context, final)
    path = directory / "submission.json"
    if live:
        run.save(path, final)
    else:
        run.need(run.read(path) == final, "verified mixed submission differs from original")
    return run.pin(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "admit", "submit", "verify"))
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--stage", choices=mixed.STAGES)
    args = parser.parse_args()
    if args.action in ("prepare", "admit"):
        run.need(args.stage in mixed.STAGES, "exact mixed revision stage required")
        result = operate(args.action, args.config, args.run, args.stage)
    else:
        result = candidate(args.config, args.run, live=args.action == "submit")
    print(run.host.canonical(result))


if __name__ == "__main__":
    main()
