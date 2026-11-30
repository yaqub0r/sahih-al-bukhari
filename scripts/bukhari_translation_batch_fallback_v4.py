"""Prepare a reviewed alternative partition without changing v4 semantic stages."""

import argparse
import copy
from pathlib import Path
import sys

import bukhari_translation_batch_study_v4 as v4


v3, v1, run = v4.v3, v4.v1, v4.run
POLICY = Path(__file__).resolve().relative_to(v1.ROOT).as_posix()


def load_plan(path):
    path = run.private(path)
    run.need(path.parent == v1.STUDY_ROOT, "freeze the fallback at the private study root")
    plan = run.read(path)
    run.workflow.closed(plan, (
        "version", "predecessor", "feasibility", "diagnosis", "batches", "maxAttempts", "policySha256",
    ))
    run.need(type(plan["version"]) is int and plan["version"] == 1
             and type(plan["maxAttempts"]) is int and plan["maxAttempts"] == 1
             and plan["policySha256"] == run.workflow.file_hash(Path(__file__)), "fallback policy or attempts drift")
    old_path = run.pinned(plan["predecessor"])
    old = v4.handoff_plan(old_path)
    feasibility = run.read(run.pinned(plan["feasibility"]))
    diagnosis = run.read(run.pinned(plan["diagnosis"]))
    run.need(feasibility["protocolPlan"] == plan["predecessor"]
             and feasibility["sizing"] == old["evidence"]["sizing"]
             and feasibility["transport"] == old["evidence"]["transport"]
             and feasibility["policyFiles"] == old["policyFiles"]
             and feasibility["caps"] == {"inputBytes": v1.capacity.MAX_INPUT, "outputBytes": run.MAX_OUTPUT}
             and plan["batches"] == feasibility["proposedBatches"], "reviewed fallback feasibility drift")
    baseline = run.read(run.pinned(feasibility["singleBaseline"]))
    failure = run.read(run.pinned(feasibility["failedLarge"]))
    run.pinned(feasibility["baselineResume"])
    run.need(baseline["planSha256"] == plan["predecessor"]["sha256"]
             and baseline["arm"] == "single" and not baseline["holds"]
             and baseline["acceptedStageCount"] == len(run.workflow.STAGES) * len(old["arms"]["single"])
             and [row["unitIds"] for row in baseline["runs"]] == old["arms"]["single"]
             and all([stage["stage"] for stage in row["stages"]] == list(run.workflow.STAGES)
                     and all(stage["accepted"] is True and stage["attempt"] == 1 for stage in row["stages"])
                     for row in baseline["runs"]),
             "completed singleton baseline required")
    run.need(failure["plan"] == plan["predecessor"] and failure["arm"] == "large"
             and failure["status"] == "held" and diagnosis["verdict"] == "hold" and diagnosis["arm"] == "large",
             "held full-cohort attempt required")
    validate_partition(old["arms"]["single"], old["arms"]["large"][0], plan["batches"], feasibility["caps"])
    return plan, old_path, old


def validate_partition(singletons, full_scope, batches, caps):
    """Check coverage, order, exact governing context, and planned byte budgets."""
    by_owned = {scope[-1]: scope for scope in singletons}
    owned = [uid for batch in batches for uid in batch["ownedUnitIds"]]
    run.need(bool(batches) and owned == list(by_owned) and len(owned) == len(singletons),
             "partition must preserve distinct owned groups in source order")
    for batch in batches:
        owned_ids = batch["ownedUnitIds"]
        run.need(bool(owned_ids), "empty fallback batch")
        ids = {uid for own in owned_ids for uid in by_owned[own]}
        run.need(batch["unitIds"] == [uid for uid in full_scope if uid in ids]
                 and batch["contextUnitIds"] == [uid for uid in batch["unitIds"] if uid not in owned_ids],
                 "fallback changed complete governing context")
        for key in ("inputBytes", "outputBytes"):
            run.need(type(batch[key]) is int and 0 < batch[key] <= caps[key], "fallback exceeds reviewed byte limits")


def run_directory(plan_path, batch):
    return v1.STUDY_ROOT / f"fallback-{run.workflow.file_hash(plan_path)[:12]}-{batch:02d}"


def owner_path(plan_path):
    return v1.STUDY_ROOT / f"fallback-owner-{run.workflow.file_hash(plan_path)[:12]}.json"


def read_batch(plan, batch):
    run.need(type(batch) is int and 1 <= batch <= len(plan["batches"]), "unknown fallback batch selector")
    return plan["batches"][batch - 1]["unitIds"]


class Batch(v4.Batch):
    policy_files = (*v4.Batch.policy_files, Path(v4.__file__), Path(__file__))

    def __init__(self, directory, inputs, packet, profile):
        config = run.read(inputs)
        run.workflow.closed(config, ("fallback", "batch"))
        plan_path = run.pinned(config["fallback"])
        plan, old_path, previous = load_plan(plan_path)
        run.need(profile["policyFiles"].get(plan_path.relative_to(v1.ROOT).as_posix()) == config["fallback"]["sha256"],
                 "missing fallback plan binding")
        units = read_batch(plan, config["batch"])
        run.need(directory == run_directory(plan_path, config["batch"])
                 and run.read(run.private(owner_path(plan_path)))["sessionId"] == packet["coordinatorSessionId"],
                 "fallback directory or owner drift")
        cohort = v1.Cohort(run.pinned(previous["review"]), previous["sourceAnnotations"])
        scope, graph, inventory, sections = cohort.projection(units)
        run.need(packet["issue"] == 53 and packet["units"] == scope and profile["nameLedger"] == cohort.profile["nameLedger"]
                 and run.read(directory / "reference.json") == sections, "fallback source, ledger or witness drift")
        expected = prepared_profile(v1.run_directory(old_path, "single", 1),
                                    run.pin(directory / "reference.json"),
                                    (Path(v4.__file__), Path(__file__), plan_path, inputs))
        run.need(profile == expected, "fallback execution profile or witness pin differs from the frozen controls")
        self.load_projection(cohort, scope, graph, inventory, sections)
        self.source_units = packet["units"]
        self.name_ledger = cohort.ledger


def prepared_profile(baseline_directory, reference, new_policy_files):
    """Carry only reviewed profile metadata. No old semantic artifacts are read."""
    baseline_config = run.read(run.private(baseline_directory / "run.json"))
    baseline_adopter = run.pinned(baseline_config["adopter"])
    profile = copy.deepcopy(run.workflow.load_profile(run.pinned(baseline_config["profile"])))
    for witness in profile["witnesses"]:
        if witness["id"] == profile["englishComparison"]["witnessId"]:
            witness.update(sha256=reference["sha256"], bytes=reference["bytes"])
    del profile["policyFiles"][baseline_adopter.relative_to(v1.ROOT).as_posix()]
    for file in new_policy_files:
        profile["policyFiles"][file.resolve().relative_to(v1.ROOT).as_posix()] = run.workflow.file_hash(file)
    return profile


def initialize(directory, plan_path, batch, operator):
    plan, old_path, old = load_plan(plan_path)
    cut = read_batch(plan, batch)
    run.need(directory == run_directory(plan_path, batch), "run directory differs from frozen fallback locator")
    cohort = v1.Cohort(run.pinned(old["review"]), old["sourceAnnotations"])
    scope, _, _, sections = cohort.projection(cut)
    observed, _ = run.verify_operator(operator, v1.trial.METHOD)
    prior_owners = [run.read(run.private(v1.owner_path(old_path, arm)))["sessionId"] for arm in old["armOrder"]]
    run.need(operator not in prior_owners, "fallback requires a fresh operator for both batches")
    run.save(run.private(owner_path(plan_path)), {"sessionId": operator, "route": observed.route})
    directory.mkdir(exist_ok=True)
    run.save(directory / "reference.json", sections)
    run.save(directory / "adopter.json", {"fallback": run.pin(plan_path), "batch": batch})
    reference = run.pin(directory / "reference.json")
    profile_path = directory / "profile.json"
    profile = prepared_profile(v1.run_directory(old_path, "single", 1), reference,
                               (Path(v4.__file__), Path(__file__), plan_path, directory / "adopter.json"))
    run.save(profile_path, profile)
    profile = run.workflow.load_profile(profile_path)
    packet = dict(version=1, profileSha256=run.workflow.digest(profile), sourceSha256=profile["source"]["sha256"],
                  coordinatorSessionId=operator, issue=53, units=scope, context=[], exclusions=cohort.source["exclusions"],
                  humanReview="unreviewed")
    packet["runId"] = run.workflow.digest(packet)
    run.save(directory / "packet.json", packet)
    run.save(directory / "run.json", {"version": 1, "profile": run.pin(profile_path),
                                    "source": run.pin(cohort.paths["source"]), "reference": reference,
                                    "adopter": run.pin(directory / "adopter.json")})
    return v3.BatchRun(directory, adopter=Batch).next()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("initialize", "next", "admit"))
    parser.add_argument("--run", required=True)
    parser.add_argument("--plan")
    parser.add_argument("--batch", type=int)
    parser.add_argument("--operator")
    args = parser.parse_args(argv)
    try:
        directory = v1.study_directory(args.run)
        if args.command == "initialize":
            run.need(all((args.plan, args.batch, args.operator)), "initialization requires plan, batch and operator")
            result = initialize(directory, run.private(args.plan), args.batch, args.operator)
        else:
            scope = v3.BatchRun(directory, adopter=Batch)
            result = scope.admit() if args.command == "admit" else scope.next()
        print(v1.host.canonical(result))
    except (run.workflow.WorkflowError, ValueError, OSError, KeyError, TypeError) as error:
        print(v1.host.canonical({"action": "hold", "kind": "batch-study-fallback", "reason": str(error)}), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
