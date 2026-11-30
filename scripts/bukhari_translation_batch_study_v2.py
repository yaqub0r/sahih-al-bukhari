"""Operate the matched study with explicit audit finding accounting."""

import argparse
from pathlib import Path
import sys

import bukhari_translation_batch_study_v1 as v1


run = v1.run
POLICY = Path(__file__).resolve().relative_to(v1.ROOT).as_posix()
AUDIT_RULE = (
    "Return translation.unresolved in exactly the order of expectedTranslationUnresolved, with the same "
    "finding and unit IDs. If the inventory is empty, return translation.unresolved: []. Report graph-only "
    "uncertainties in structure.findings. A newly discovered actionable translation defect requires "
    "translation.publicEligible:false; an actionable structure defect requires structure.verdict:hold."
)


def unresolved_inventory(previous):
    findings = {finding["id"]: finding["unitId"] for finding in run.workflow.all_findings(previous)}
    return [{"findingId": decision["findingId"], "unitId": findings[decision["findingId"]]}
            for decision in previous["adjudication"]["decisions"] if decision["disposition"] == "unresolved"]


def recovery_plan(path):
    plan = v1.read_plan(path)
    run.need(plan["policyFiles"].get(POLICY) == run.workflow.file_hash(Path(__file__)),
             "the plan must bind this audit clarification")
    evidence = run.read(run.pinned(plan["evidence"]["sizing"]))["auditRecovery"]
    run.workflow.closed(evidence, ("version", "previousPlan", "diagnosis", "additionalAuditBytes"))
    run.need(evidence["version"] == 2, "unsupported audit clarification revision")
    predecessor = run.read(run.pinned(evidence["previousPlan"]))
    run.pinned(evidence["diagnosis"])
    same = ("review", "sourceAnnotations", "arms", "armOrder", "maxAttempts")
    run.need(all(plan[key] == predecessor[key] for key in same)
             and plan["evidence"]["transport"] == predecessor["evidence"]["transport"],
             "audit clarification changed the frozen study controls")
    return plan


class Batch(v1.Batch):
    def __init__(self, directory, inputs, packet, profile):
        recovery_plan(run.pinned(run.read(inputs)["plan"]))
        super().__init__(directory, inputs, packet, profile)

    def inputs(self, stage, previous):
        value = super().inputs(stage, previous)
        if stage != "audit":
            return value
        return {**value, "expectedTranslationUnresolved": unresolved_inventory(previous),
                "rules": value["rules"] + " " + AUDIT_RULE}


def initialize(directory, plan_path, arm, batch, operator):
    recovery_plan(plan_path)
    if not (directory / "run.json").exists():
        # The v1 initializer seals an identical blind envelope. The frozen plan
        # pins this adapter for every later stage, including audit.
        return v1.initialize(directory, plan_path, arm, batch, operator)
    scope = v1.BatchRun(directory, adopter=Batch)
    expected = {"plan": run.pin(plan_path), "arm": arm, "batch": batch}
    run.need(run.read(directory / "adopter.json") == expected
             and scope.packet["coordinatorSessionId"] == operator, "frozen recovery run identity drift")
    return scope.next()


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
            scope = v1.BatchRun(directory, adopter=Batch)
            result = scope.admit() if args.command == "admit" else scope.next()
        print(v1.host.canonical(result))
    except (run.workflow.WorkflowError, ValueError, OSError, KeyError, TypeError) as error:
        print(v1.host.canonical({"action": "hold", "kind": "batch-study-audit-clarification", "reason": str(error)}), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
