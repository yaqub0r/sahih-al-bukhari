"""Qualify and operate matched whole-unit Bukhari translation batches privately."""

import argparse
import copy
from pathlib import Path
import re
import sys

import bukhari_translation_trial_v1 as trial
import translation_run_input_capacity_v1 as capacity


run = trial.run
host = trial.host
ROOT = trial.ROOT
STUDY_ROOT = ROOT / ".runtime/translation-batching-v1"
SOURCE_POLICY = (
    "The listed literal spans are preserved unchanged in Arabic. The bound source decision "
    "classifies them as nonlinguistic transcription residue. Distinguish them from substantive "
    "text and preserve the meaning and uncertainty of the surrounding Arabic."
)


def policy_path(ref):
    path = Path(ref["path"]).resolve()
    run.need(path.is_relative_to(ROOT / "docs/decisions") and run.pin(path) == ref,
             "source or witness decision pin drift")
    return path


def reviewed_source_policy(annotations, scope, decision):
    units = {unit["id"]: unit for unit in scope}
    exposed = []
    seen = set()
    for row in annotations:
        run.workflow.closed(row, ("unitId", "start", "end", "literal", "classification"))
        uid, a, z = row["unitId"], row["start"], row["end"]
        run.need(uid in units and type(a) is int and type(z) is int
                 and 0 <= a < z <= len(units[uid]["arabic"])
                 and units[uid]["arabic"][a:z] == row["literal"]
                 and row["classification"] == "nonlinguistic-transcription-residue"
                 and not any((uid, i) in seen for i in range(a, z)),
                 "source policy span, classification, or literal drift")
        seen.update((uid, i) for i in range(a, z))
        exposed.append(row)
    return {"decisionSha256": decision, "note": SOURCE_POLICY, "spans": exposed}


class Cohort:
    """Admit only reviewed full-packet projections and the exact located witness blocks."""

    def __init__(self, review_path, annotations):
        review = run.read(review_path)
        run.need(review.get("version") == 2 and review.get("kind") == "private-independent-arabic-cut-review"
                 and review.get("verdict") == "pass" and review.get("humanReview") == "unreviewed"
                 and review.get("productionCredit") is False, "independent private cut review required")
        self.review = review
        pins = review["pins"]
        self.paths = {key: run.pinned(pins[key]) for key in
                      ("source", "profile", "companion", "graph", "ledger", "gold", "audit", "auditProof",
                       "witness", "registry")}
        self.decision = policy_path(pins["decision"])
        self.residue_decision = policy_path(pins["releaseResiduePolicy"])
        self.profile = run.workflow.load_profile(self.paths["profile"])
        self.source = run.workflow.inventory(self.paths["source"], self.profile)
        run.need(run.workflow.digest(self.source) == review["sourceCanonicalSha256"], "reviewed source drift")
        companion = run.read(self.paths["companion"])
        run.need(companion["contractSha256"] == trial.hadith_structure_v2.contract_hash()
                 and all(companion["artifacts"][key] == pins[key] for key in
                         ("source", "graph", "ledger", "gold", "audit", "auditProof"))
                 and run.read(self.paths["auditProof"]).get("audit") == run.read(self.paths["audit"])
                 and self.profile["nameLedger"]["sha256"] == pins["ledger"]["sha256"],
                 "retained qualified source, structure or ledger binding drift")
        self.graph = run.read(self.paths["graph"])
        self.inventory = run.read(self.paths["gold"])
        self.ledger = run.read(self.paths["ledger"])
        trial.hadith_occurrence_checks.validate_bound(*(self.paths[k] for k in ("source", "graph", "gold", "ledger")))
        trial.hadith_structure_v2.validate_audit(self.graph, run.read(self.paths["audit"]))
        self.registry = trial.reference_comparison_v1.validate_registry(
            run.read(self.paths["registry"]), self.paths["witness"], self.decision)
        witness = self.paths["witness"].read_bytes().decode("utf-8")
        indexed = {row["id"]: row for row in trial.reference_comparison_indexed_v1.reference_blocks(witness)}
        scope = run.workflow.select_scope(self.source, review["cuts"]["uniqueOrderedUnitIds"])
        run.need([u["id"] for u in scope] == [u["id"] for u in review["units"]], "reviewed unit order drift")
        self.sections = {}
        for unit, reviewed in zip(scope, review["units"], strict=True):
            ref = reviewed["reference"]
            block = indexed[ref["id"]]
            excerpt = witness[block["start"]:block["end"]]
            run.need(dict(block, sha256=host.digest(excerpt.encode("utf-8"))) == ref
                     and host.digest(unit["arabic"].encode("utf-8")) == reviewed["arabicSha256"],
                     "reviewed Arabic or witness extent drift")
            self.sections[unit["id"]] = dict(block, text=excerpt)
        run.need(len({block["id"] for block in self.sections.values()}) == len(self.sections),
                 "each reviewed occurrence requires its own located witness block")
        run.need(annotations == review["sourceAnnotations"], "source annotations differ from independent review")
        self.source_policy = reviewed_source_policy(annotations, scope, pins["releaseResiduePolicy"]["sha256"])

    def projection(self, unit_ids):
        scope = run.workflow.select_scope(self.source, unit_ids)
        graph = {"version": self.graph["version"],
                 "units": [row for row in self.graph["units"] if row["id"] in unit_ids]}
        inventory = {"alignmentMentions": [row for row in self.inventory["alignmentMentions"] if row["unitId"] in unit_ids]}
        source = {"units": scope, "exclusions": self.source["exclusions"]}
        trial.check_occurrences(source, graph, self.ledger, inventory)
        return scope, graph, inventory, [self.sections[uid] for uid in unit_ids]


class Batch(trial.FridayTrial):
    policy_files = (*trial.FridayTrial.policy_files, Path(__file__))

    def __init__(self, directory, inputs, packet, profile):
        config = run.read(inputs)
        run.workflow.closed(config, ("plan", "arm", "batch"))
        config_plan = run.pinned(config["plan"])
        run.need(profile["policyFiles"].get(config_plan.relative_to(ROOT).as_posix()) == config["plan"]["sha256"],
                 "frozen study plan missing from profile")
        plan = read_plan(config_plan)
        cohort = Cohort(run.pinned(plan["review"]), plan["sourceAnnotations"])
        unit_ids = unit_ids_for(plan, config["arm"], config["batch"])
        run.need(directory == run_directory(config_plan, config["arm"], config["batch"])
                 and run.read(run.private(owner_path(config_plan, config["arm"])))["sessionId"] == packet["coordinatorSessionId"],
                 "frozen arm, batch directory or owner drift")
        scope, graph, inventory, sections = cohort.projection(unit_ids)
        run.need(packet["issue"] == 53 and packet["units"] == scope and profile["nameLedger"] == cohort.profile["nameLedger"]
                 and run.read(directory / "reference.json") == sections, "plan scope, profile, or witness excerpt drift")
        self.load_projection(cohort, scope, graph, inventory, sections)

    def load_projection(self, cohort, scope, graph, inventory, sections):
        self.graph = graph
        self.name_anchors = inventory["alignmentMentions"]
        self.registry = cohort.registry
        self.sections = sections
        self.unit_ids = [unit["id"] for unit in scope]
        self.locations = {uid: section["id"] for uid, section in zip(self.unit_ids, sections, strict=True)}
        self.source_policy = dict(cohort.source_policy, spans=[
            row for row in cohort.source_policy["spans"] if row["unitId"] in self.unit_ids
        ])

    def witness_blocks(self, previous):
        affected = {finding["unitId"] for finding in run.workflow.all_findings(previous)}
        return [{"unitId": uid, "location": f"{section['id']}:{section['start']}:{section['end']}",
                 "text": section["text"], "sha256": host.digest(section["text"].encode("utf-8"))}
                for uid, section in zip(self.unit_ids, self.sections, strict=True) if uid in affected]

    def inputs(self, stage, previous):
        value = super().inputs(stage, previous)
        if stage == "comparison":
            value["referenceLocations"] = list(self.locations.values())
        return value

    def output(self, stage, value, previous):
        if stage == "comparison":
            run.need(all(row.get("referenceLocation") in (None, self.locations[row["unitId"]]) for row in value["coverage"]),
                     "reference location outside the unit's qualified excerpt")
            return value
        if stage != "audit":
            return super().output(stage, value, previous)
        run.workflow.closed(value, ("translation", "structure", "judgments"))
        trial.hadith_structure_v2.validate_audit(self.graph, value["structure"])
        judgments = value["judgments"]
        run.need(type(judgments) is list and [row["unitId"] for row in judgments] == self.unit_ids,
                 "exact independent structure judgments required")
        for row in judgments:
            run.workflow.closed(row, ("unitId", "reasons"))
            reasons = row["reasons"]
            run.need(type(reasons) is list and len(reasons) == len(trial.hadith_structure_v2.CHECKS),
                     "all ordered structure reasons required")
            for reason in reasons:
                run.workflow.text(reason)
        for limit in self.inputs("audit", previous)["requiredLimits"]:
            run.need(limit in value["structure"]["limits"], "required trial limitation missing")
        return value["translation"]


class BatchRun(capacity.Run):
    def envelope(self, stage, previous):
        payload = super().envelope(stage, previous)
        if self.adopter.source_policy["spans"]:
            payload["sourcePolicy"] = self.adopter.source_policy
        return payload

    def next(self, retry=False):
        run.need(not retry, "the frozen primary study permits one attempt per stage")
        return super().next()


def read_plan(path):
    path = run.private(path)
    run.need(path.parent == STUDY_ROOT, "freeze the study plan at the private study root")
    plan = run.read(path)
    run.workflow.closed(plan, ("version", "review", "sourceAnnotations", "arms", "armOrder", "maxAttempts", "policyFiles", "evidence"))
    run.need(type(plan["version"]) is int and plan["version"] == 1 and type(plan["maxAttempts"]) is int and plan["maxAttempts"] == 1
             and plan["armOrder"] == ["single", "large"] and len(plan["arms"]) == 2,
             "unsupported frozen matched strategy plan")
    review = run.read(run.pinned(plan["review"]))
    run.need(plan["arms"] == {"large": [review["cuts"]["largePacket"]], "single": review["cuts"]["oneReportPackets"]},
             "primary plan differs from the independently reviewed packet cuts")
    required = {Path(p).resolve().relative_to(ROOT).as_posix()
                for p in (*Batch.policy_files, capacity.__file__, run.__file__, host.__file__)}
    run.need(required <= plan["policyFiles"].keys(), "frozen operating policy pins missing")
    for filename, sha in plan["policyFiles"].items():
        run.need(run.workflow.file_hash(run.workflow.safe_path(ROOT, filename)) == sha,
                 "frozen operating policy drift: " + filename)
    run.workflow.closed(plan["evidence"], ("sizing", "transport"))
    sizing = run.read(run.pinned(plan["evidence"]["sizing"]))
    transport = run.read(run.pinned(plan["evidence"]["transport"]))
    run.need(sizing["caps"] == {"inputBytes": capacity.MAX_INPUT, "outputBytes": run.MAX_OUTPUT}
             and transport["inputBytes"] == capacity.MAX_INPUT and transport["outputBytes"] == run.MAX_OUTPUT
             and transport["exactInput"] is True, "frozen transport byte qualification drift")
    run.need({arm: [row["unitIds"] for row in batches] for arm, batches in sizing["planned"].items()} == plan["arms"],
             "frozen batch cuts differ from measured plan")
    return plan


def run_directory(plan_path, arm, batch):
    return STUDY_ROOT / f"matched-{run.workflow.file_hash(plan_path)[:12]}-{arm}-{batch:02d}"


def owner_path(plan_path, arm):
    return STUDY_ROOT / f"owner-{run.workflow.file_hash(plan_path)[:12]}-{arm}.json"


def unit_ids_for(plan, arm, batch):
    packets = plan["arms"][arm]
    run.need(type(batch) is int and 1 <= batch <= len(packets), "batch selector outside the frozen study arm")
    return packets[batch - 1]


def study_directory(value):
    directory = run.private(value)
    run.need(directory.parent == STUDY_ROOT and re.fullmatch(r"[a-z][a-z0-9-]*", directory.name),
             "study run must be an immediate named child of its private study root")
    return directory


def initialize(directory, plan_path, arm, batch, operator):
    plan = read_plan(plan_path)
    cohort = Cohort(run.pinned(plan["review"]), plan["sourceAnnotations"])
    scope, _, _, sections = cohort.projection(unit_ids_for(plan, arm, batch))
    run.need(directory == run_directory(plan_path, arm, batch), "run directory differs from frozen arm/batch locator")
    observed, _ = run.verify_operator(operator, trial.METHOD)
    other_arm = "single" if arm == "large" else "large"
    other_owner = owner_path(plan_path, other_arm)
    if other_owner.exists():
        run.need(run.read(run.private(other_owner))["sessionId"] != operator, "each arm needs its own fresh operator")
    run.save(run.private(owner_path(plan_path, arm)), {"sessionId": operator, "route": observed.route})
    directory.mkdir(exist_ok=True)
    run.save(directory / "reference.json", sections)
    run.save(directory / "adopter.json", {"plan": run.pin(plan_path), "arm": arm, "batch": batch})
    profile = copy.deepcopy(cohort.profile)
    profile["limitations"].append("Private matched batching study; no production coverage credit or publication.")
    profile["coordinatorMethod"] = dict(id="trial-operator-sol-low", **trial.METHOD)
    profile["methods"] = {s: dict(id="trial-" + s + "-sol-low", **trial.METHOD) for s in run.workflow.STAGES}
    registry = cohort.registry
    reference = run.pin(directory / "reference.json")
    profile["witnesses"] = [{
        "id": registry["witnessId"], "edition": registry["edition"], "attribution": registry["translator"],
        "sha256": reference["sha256"], "bytes": reference["bytes"], "rightsBasis": cohort.decision.relative_to(ROOT).as_posix(),
        "publicationAllowed": False, "translationAllowed": False, "processingAllowed": True, "commercialAllowed": True,
    }]
    profile["englishComparison"] = {"enabled": True, "witnessId": registry["witnessId"],
                                    "reason": "Owner-approved private post-critique comparison in matched rehearsal."}
    files = (*Batch.policy_files, Path(run.__file__), Path(host.__file__), Path(capacity.__file__),
             Path(trial.hadith_structure_v2.__file__), Path(trial.hadith_occurrence_checks.__file__),
             Path(trial.reference_comparison_v1.__file__), Path(trial.reference_comparison_indexed_v1.__file__),
             cohort.decision, cohort.residue_decision, plan_path, directory / "adopter.json")
    for file in files:
        profile["policyFiles"][file.resolve().relative_to(ROOT).as_posix()] = run.workflow.file_hash(file)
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
        directory = study_directory(args.run)
        if args.command == "initialize":
            run.need(all((args.plan, args.arm, args.batch, args.operator)), "initialization requires reviewed plan, arm, batch and operator")
            result = initialize(directory, run.private(args.plan), args.arm, args.batch, args.operator)
        else:
            scope = BatchRun(directory, adopter=Batch)
            result = scope.admit() if args.command == "admit" else scope.next()
        print(host.canonical(result))
    except (run.workflow.WorkflowError, ValueError, OSError, KeyError, TypeError) as error:
        print(host.canonical({"action": "hold", "kind": "batch-study", "reason": str(error)}), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
