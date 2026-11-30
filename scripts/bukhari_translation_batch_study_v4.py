"""Enforce the reviewed adjudication handoff before accepting the stage."""

import argparse
from pathlib import Path
import sys

import bukhari_translation_batch_study_v3 as v3


v1, run = v3.v1, v3.run
POLICY = Path(__file__).resolve().relative_to(v1.ROOT).as_posix()
NAME_RULE = (
    "Each reviewedNames entry's English rendering must appear case-sensitively as an exact literal "
    "in that same unit's final English. Preserve spelling and case. Where natural sentence capitalization "
    "would change the registered literal, recast the surrounding syntax without changing the Arabic meaning "
    "or attribution. Check every reviewed occurrence before submitting."
)
RESIDUE_RULE = (
    "Retain each listed sourcePolicy span unchanged in Arabic and keep it in complete comparison "
    "character coverage and source disclosure. Omit that exact nonlinguistic transcription residue "
    "from the corresponding final adjudicated English text field. Preserve surrounding substantive meaning and uncertainty."
)


COMPARISON_RESIDUE_RULE = "Assess any draft treatment of the residue separately from substantive witness variance."


def handoff_plan(path):
    plan = v3.contract_plan(path)
    run.need(plan["policyFiles"].get(POLICY) == run.workflow.file_hash(Path(__file__)),
             "the plan must bind this adjudication handoff")
    evidence = run.read(run.pinned(plan["evidence"]["sizing"]))["adjudicationHandoff"]
    run.workflow.closed(evidence, ("version", "previousPlan", "diagnosis", "stageOverheadBytes"))
    run.need(evidence["version"] == 4, "unsupported adjudication handoff revision")
    predecessor = run.read(run.pinned(evidence["previousPlan"]))
    run.pinned(evidence["diagnosis"])
    controls = ("review", "sourceAnnotations", "arms", "armOrder", "maxAttempts")
    run.need(all(plan[key] == predecessor[key] for key in controls)
             and plan["evidence"]["transport"] == predecessor["evidence"]["transport"],
             "adjudication handoff changed the frozen study controls")
    return plan


def require_handoff(source, translations, ledger, anchors, annotations):
    # Reuse the downstream names preparation check on the adjudicated data.
    # Exact target-occurrence selection remains the independent names stage.
    run.name_choices(source, translations, ledger, anchors)
    english = {unit["id"]: unit["english"] for unit in translations}
    for annotation in annotations:
        run.need(annotation["literal"] not in english[annotation["unitId"]],
                 "adjudicated English contains reviewed nonlinguistic source residue in " + annotation["unitId"])


class Batch(v3.Batch):
    def __init__(self, directory, inputs, packet, profile):
        handoff_plan(run.pinned(run.read(inputs)["plan"]))
        super().__init__(directory, inputs, packet, profile)
        self.source_units = packet["units"]
        self.name_ledger = run.read(run.workflow.safe_path(v1.ROOT, profile["nameLedger"]["path"]))

    def inputs(self, stage, previous):
        value = super().inputs(stage, previous)
        instructions = []
        if stage == "adjudication":
            instructions.append(NAME_RULE)
        if stage in ("comparison", "adjudication", "audit") and self.source_policy["spans"]:
            instructions.append(RESIDUE_RULE)
            if stage == "comparison":
                instructions.append(COMPARISON_RESIDUE_RULE)
        if instructions:
            return {**value, "rules": " ".join((value["rules"], *instructions))}
        return value

    def output(self, stage, value, previous):
        output = super().output(stage, value, previous)
        if stage == "adjudication":
            require_handoff(self.source_units, output["units"], self.name_ledger,
                            self.name_anchors, self.source_policy["spans"])
        return output


def initialize(directory, plan_path, arm, batch, operator):
    handoff_plan(plan_path)
    if not (directory / "run.json").exists():
        # Initial blind input is identical under v3 and v4. The sealed plan
        # binds this adapter, and subsequent work uses the v4 entry point.
        return v3.initialize(directory, plan_path, arm, batch, operator)
    scope = v3.BatchRun(directory, adopter=Batch)
    expected = {"plan": run.pin(plan_path), "arm": arm, "batch": batch}
    run.need(run.read(directory / "adopter.json") == expected
             and scope.packet["coordinatorSessionId"] == operator, "frozen handoff run identity drift")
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
            scope = v3.BatchRun(directory, adopter=Batch)
            result = scope.admit() if args.command == "admit" else scope.next()
        print(v1.host.canonical(result))
    except (run.workflow.WorkflowError, ValueError, OSError, KeyError, TypeError) as error:
        print(v1.host.canonical({"action": "hold", "kind": "batch-study-adjudication-handoff", "reason": str(error)}), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
