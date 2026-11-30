"""Operate the matched study with complete worker-visible output constraints."""

import argparse
import copy
from pathlib import Path

import bukhari_translation_batch_study_v2 as v2
import translation_output_contract_v1 as output_contract


v1, run = v2.v1, v2.run
POLICIES = (Path(__file__).resolve(), Path(output_contract.__file__).resolve())
ADOPTER_RULES = {
    "comparison": (
        "For equivalent and difference rows, use that exact unit's block ID from referenceLocationByUnit. "
        "The finding category describes the issue. Reference-omits is a coverage status."
    ),
    "witness": (
        "This adopter permits zero or one citation, using only the supplied block for the finding's unit. "
        "When citing it, copy its location, sha256 and registered witnessId exactly and use status retrieved. "
        "A resolved reference omission requires that citation. Other findings may be resolved from sufficient "
        "Arabic evidence alone with witnessIds: [] and evidence: []. When a finding genuinely needs corroboration "
        "and the supplied witness cannot establish it, preserve an unresolved or unavailable decision with both "
        "arrays empty. Omit non-retrieved citations."
    ),
    "names": (
        "Return exactly one name row for each reviewedNames (unitId,start,end,nameId) occurrence, "
        "with the reviewed English rendering. Use names: [] if there are no anchors."
    ),
    "audit": (
        "Return translation, structure, and judgments only. Both checkedUnitIds lists and judgment rows "
        "follow exact source unit order. Each judgment supplies one nonempty reason per structureChecks "
        "entry in order. Use structure.verdict pass or hold. Any pass uses only resolved or human-only "
        "structure finding statuses, unique nonempty finding IDs, and matching unitId and reportId. "
        "Use null reportId for unit-level findings. Include a human-only row for each uncertain report "
        "and a unit-level human-only row for every uncertain unit without an uncertain report. "
        "Include both requiredLimits strings verbatim in structure.limits."
    ),
}


def contract_plan(path):
    plan = v2.recovery_plan(path)
    for policy in POLICIES:
        run.need(plan["policyFiles"].get(policy.relative_to(v1.ROOT).as_posix()) == run.workflow.file_hash(policy),
                 "the plan must bind this output contract exposure")
    evidence = run.read(run.pinned(plan["evidence"]["sizing"]))["contractExposure"]
    run.workflow.closed(evidence, ("version", "previousPlan", "diagnosis", "stageOverheadBytes"))
    run.need(evidence["version"] == 3, "unsupported output contract revision")
    previous_plan = run.read(run.pinned(evidence["previousPlan"]))
    run.pinned(evidence["diagnosis"])
    controls = ("review", "sourceAnnotations", "arms", "armOrder", "maxAttempts")
    run.need(all(plan[key] == previous_plan[key] for key in controls)
             and plan["evidence"]["transport"] == previous_plan["evidence"]["transport"],
             "output contract exposure changed the frozen study controls")
    return plan


class Batch(v2.Batch):
    policy_files = (*v2.Batch.policy_files, Path(v2.__file__), *POLICIES)

    def __init__(self, directory, inputs, packet, profile):
        contract_plan(run.pinned(run.read(inputs)["plan"]))
        super().__init__(directory, inputs, packet, profile)

    def inputs(self, stage, previous):
        value = super().inputs(stage, previous)
        if stage in ADOPTER_RULES:
            value = {**value, "rules": value["rules"] + " " + ADOPTER_RULES[stage]}
        if stage == "comparison":
            value["referenceLocationByUnit"] = self.locations
        return value


class BatchRun(v1.BatchRun):
    def envelope(self, stage, previous):
        payload = super().envelope(stage, previous)
        payload["outputContract"] = output_contract.contract(stage)
        if stage == "comparison":
            # Comparison findings use CHECKS. The legacy wire also included
            # AUDIT_CHECKS here, even though comparison has no checks output.
            payload.pop("checks")
        return payload


def initialize(directory, plan_path, arm, batch, operator):
    plan = contract_plan(plan_path)
    cohort = v1.Cohort(run.pinned(plan["review"]), plan["sourceAnnotations"])
    scope, _, _, sections = cohort.projection(v1.unit_ids_for(plan, arm, batch))
    run.need(directory == v1.run_directory(plan_path, arm, batch), "run directory differs from frozen arm/batch locator")
    observed, _ = run.verify_operator(operator, v1.trial.METHOD)
    other_arm = "single" if arm == "large" else "large"
    other_owner = v1.owner_path(plan_path, other_arm)
    if other_owner.exists():
        run.need(run.read(run.private(other_owner))["sessionId"] != operator, "each arm needs its own fresh operator")
    run.save(run.private(v1.owner_path(plan_path, arm)), {"sessionId": operator, "route": observed.route})
    directory.mkdir(exist_ok=True)
    run.save(directory / "reference.json", sections)
    run.save(directory / "adopter.json", {"plan": run.pin(plan_path), "arm": arm, "batch": batch})
    profile = copy.deepcopy(cohort.profile)
    profile["limitations"].append("Private matched batching study with zero production coverage credit. Publication is outside this rehearsal.")
    profile["coordinatorMethod"] = dict(id="trial-operator-sol-low", **v1.trial.METHOD)
    profile["methods"] = {s: dict(id="trial-" + s + "-sol-low", **v1.trial.METHOD) for s in run.workflow.STAGES}
    registry = cohort.registry
    reference = run.pin(directory / "reference.json")
    profile["witnesses"] = [{
        "id": registry["witnessId"], "edition": registry["edition"], "attribution": registry["translator"],
        "sha256": reference["sha256"], "bytes": reference["bytes"], "rightsBasis": cohort.decision.relative_to(v1.ROOT).as_posix(),
        "publicationAllowed": False, "translationAllowed": False, "processingAllowed": True, "commercialAllowed": True,
    }]
    profile["englishComparison"] = {"enabled": True, "witnessId": registry["witnessId"],
                                    "reason": "Owner-approved private post-critique comparison in matched rehearsal."}
    files = (*Batch.policy_files, Path(run.__file__), Path(v1.host.__file__), Path(v1.capacity.__file__),
             Path(v1.trial.hadith_structure_v2.__file__), Path(v1.trial.hadith_occurrence_checks.__file__),
             Path(v1.trial.reference_comparison_v1.__file__), Path(v1.trial.reference_comparison_indexed_v1.__file__),
             cohort.decision, cohort.residue_decision, plan_path, directory / "adopter.json")
    for file in files:
        profile["policyFiles"][file.resolve().relative_to(v1.ROOT).as_posix()] = run.workflow.file_hash(file)
    run.save(directory / "profile.json", profile)
    verified = run.workflow.load_profile(directory / "profile.json")
    packet = dict(version=1, profileSha256=run.workflow.digest(verified), sourceSha256=profile["source"]["sha256"],
                  coordinatorSessionId=operator, issue=53, units=scope, context=[], exclusions=cohort.source["exclusions"],
                  humanReview="unreviewed")
    packet["runId"] = run.workflow.digest(packet)
    run.save(directory / "packet.json", packet)
    run.save(directory / "run.json", {"version": 1, "profile": run.pin(directory / "profile.json"),
                                    "source": run.pin(cohort.paths["source"]), "reference": reference,
                                    "adopter": run.pin(directory / "adopter.json")})
    return BatchRun(directory, adopter=Batch).next()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("initialize", "next", "admit"))
    parser.add_argument("--run", required=True)
    parser.add_argument("--plan")
    parser.add_argument("--arm", choices=("single", "large"))
    parser.add_argument("--batch", type=int)
    parser.add_argument("--operator")
    args = parser.parse_args(argv)
    try:
        directory = v1.study_directory(args.run)
        if args.command == "initialize":
            run.need(all((args.plan, args.arm, args.batch, args.operator)), "initialization requires reviewed plan, arm, batch and operator")
            result = initialize(directory, run.private(args.plan), args.arm, args.batch, args.operator)
        else:
            scope = BatchRun(directory, adopter=Batch)
            result = scope.admit() if args.command == "admit" else scope.next()
        print(v1.host.canonical(result))
    except (run.workflow.WorkflowError, ValueError, OSError, KeyError, TypeError) as error:
        print(v1.host.canonical({"action": "hold", "kind": "batch-study-output-contract", "reason": str(error)}), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
