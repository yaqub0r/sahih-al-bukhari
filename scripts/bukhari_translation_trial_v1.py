"""Prepare and operate a bounded, private Friday translation rehearsal."""

import argparse
import copy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import translation_run_host_v1 as host
import translation_run_v1 as run

sys.path.insert(0, str(run.ROOT))
from scripts import hadith_occurrence_checks, hadith_structure_v2
from scripts import reference_comparison_indexed_v1, reference_comparison_v1


ROOT = run.ROOT
BASE = ROOT / ".runtime/friday-workflow-repair-v1"
TRIAL_ROOT = ROOT / ".runtime/translation-efficiency-v1"
TRIAL = TRIAL_ROOT / "friday-trial"
PROFILE = ROOT / ".runtime/friday-continuation-v1/production-v3/profile.json"
COMPANION = BASE / "plan-release-preparation-002/projection/companion.json"
REFERENCE = BASE / "reference/friday-only.txt"
REGISTRY = BASE / "reference/registry.json"
DECISION = ROOT / "docs/decisions/private-english-comparison-risk-acceptance.md"
UNITS = ["bukhari-l005282", "bukhari-l005351", "bukhari-l005352"]
BLOCKS = ["title", "heading-VII", "report-847"]
METHOD = {"provider": "openai", "model": "gpt-6.1-sol", "reasoning": "low"}


def excerpt():
    registry = reference_comparison_v1.validate_registry(run.read(REGISTRY), REFERENCE, DECISION)
    source = REFERENCE.read_bytes().decode("utf-8")
    blocks = {row["id"]: row for row in reference_comparison_indexed_v1.reference_blocks(source)}
    sections = [dict(**blocks[key], text=source[blocks[key]["start"]:blocks[key]["end"]]) for key in BLOCKS]
    return registry, sections


def check_occurrences(source, graph, ledger, inventory):
    hadith_structure_v2.validate(source, graph, ledger)
    run.need(not hadith_occurrence_checks.diagnostics(source, graph, inventory), "reviewed narrator occurrence conflict")


MENTION_KEYS = ("unitId", "start", "end", "nameId")
GRAPH_COLUMNS = {
    "nodes": ("id", "kind", "start", "end", "nameId", "status", "note"),
    "edges": ("id", "from", "to", "start", "end", "mode", "note"),
}


def compact_graph(graph):
    units = []
    for unit in graph["units"]:
        packed = unit.copy()
        for kind, fields in GRAPH_COLUMNS.items():
            for row in unit[kind]:
                run.workflow.closed(row, fields)
            packed[kind] = [[row[field] for field in fields] for row in unit[kind]]
        units.append(packed)
    return {**graph, "units": units}


def require_name_coverage(names, reviewed):
    actual = sorted(tuple(mention[key] for key in MENTION_KEYS) for mention in names)
    expected = sorted(tuple(mention[key] for key in MENTION_KEYS) for mention in reviewed)
    run.need(actual == expected, "names must cover every exact reviewed occurrence once")


class FridayTrial:
    policy_files = (Path(__file__),)

    def __init__(self, directory, inputs, packet, profile):
        data = run.read(inputs)
        run.workflow.closed(data, ("graph", "inventory", "registry", "authorizedReference", "decision"))
        self.graph = run.read(run.pinned(data["graph"]))
        inventory = run.read(run.pinned(data["inventory"]))
        self.name_anchors = inventory["alignmentMentions"]
        registry_path = run.pinned(data["registry"])
        reference_path = run.pinned(data["authorizedReference"])
        run.need(data["decision"] == run.pin(DECISION) and registry_path == REGISTRY and reference_path == REFERENCE,
                 "trial witness policy binding mismatch")
        self.registry, self.sections = excerpt()
        self.source = {"units": packet["units"], "exclusions": packet["exclusions"]}
        self.ledger = run.read(run.workflow.safe_path(ROOT, profile["nameLedger"]["path"]))
        check_occurrences(self.source, self.graph, self.ledger, inventory)
        run.need(self.graph["version"] == 2 and [u["id"] for u in packet["units"]] == UNITS,
                 "expected fixed trial scope")
        run.need(run.read(directory / "reference.json") == self.sections, "exact witness excerpt drift")

    def witness_blocks(self, previous):
        affected = {finding["unitId"] for finding in run.workflow.all_findings(previous)}
        return [{"unitId": uid, "location": f"{section['id']}:{section['start']}:{section['end']}",
                 "text": section["text"], "sha256": run.host.digest(section["text"].encode("utf-8"))}
                for uid, section in zip(UNITS, self.sections, strict=True) if uid in affected]

    def validate_witness(self, value, previous):
        findings = {item["id"]: item["unitId"] for item in run.workflow.all_findings(previous)}
        omissions = {finding_id for row in previous["comparison"]["coverage"] if row["status"] == "reference-omits"
                     for finding_id in row["findingIds"]}
        supplied = {block["unitId"]: block for block in self.witness_blocks(previous)}
        for decision in value["decisions"]:
            finding = decision["findingId"]
            block = supplied[findings[finding]]
            citations = decision["evidence"]
            run.need(len(citations) <= 1, "each trial finding may cite its supplied witness block once")
            for citation in citations:
                run.need(citation["witnessId"] == self.registry["witnessId"]
                         and citation["status"] == "retrieved"
                         and citation.get("location") == block["location"]
                         and citation.get("sha256") == block["sha256"],
                         "witness citation must match the exact supplied block for the finding")
            if finding in omissions and decision["status"] == "resolved":
                run.need(citations, "a resolved reference omission requires its exact supplied witness citation")

    def inputs(self, stage, previous):
        if stage == "comparison":
            return {"referenceLocations": BLOCKS, "rules": (
                "Reference text is a JSON list of exact registered witness blocks with original Unicode offsets. "
                "Use only the matching block ID as referenceLocation. Identify reference omissions without treating them as draft defects.")}
        if stage == "witness":
            return {"witnessId": self.registry["witnessId"], "blocks": self.witness_blocks(previous),
                    "rules": ("Use the smallest applicable complete supplied block. When citing an examined block, "
                              "use retrieved with its exact location and SHA-256. A confirmed comparison omission "
                              "can coexist with accurate English grounded in Arabic. Use a concise, specific basis "
                              "for each decision and preserve holds when evidence is insufficient. "
                              "No external witness retrieval is authorized.")}
        if stage in ("adjudication", "names"):
            return {"reviewedNames": self.name_anchors, "rules": (
                "Use these exact registered name occurrences and renderings in the final English. "
                "Do not assign a name identity to an ambiguous attribution. "
                "The names stage must account for every reviewed occurrence exactly once.")}
        if stage == "audit":
            return {"graph": compact_graph(self.graph), "graphColumns": GRAPH_COLUMNS,
                    "reviewedNameOccurrences": [[mention[key] for key in MENTION_KEYS] for mention in self.name_anchors],
                    "structureChecks": hadith_structure_v2.CHECKS,
                    "requiredLimits": ["Textual transmission does not establish historical contact.",
                                       "Machine rehearsal; human scholarly review remains unreviewed."],
                    "rules": (
                        "Return {translation: GENERIC_AUDIT, structure: {verdict,checkedUnitIds,checks,findings,limits}, "
                        "judgments:[{unitId,reasons:[SPECIFIC_REASON for every ordered structure check]}]}. "
                        "Keep every reason short and specific to that unit and check. "
                        "Read node and edge rows using graphColumns. Reviewed name rows use [unitId,start,end,nameId]. "
                        "Independently review every graph segment, ordered narrator occurrence, exact transmission edge, "
                        "branch/path, implicit or uncertain link and final Arabic/English attribution against the Arabic. "
                        "Graph evidence is supplied for review. It gives no dictated judgment. "
                        "Use the supplied ordered structure checks and both required limits. "
                        "Structure findings are {id,unitId,reportId,status,detail}; use reportId:null for unit-only findings. "
                        "Status is resolved or human-only on a pass; each uncertain report needs a separate human-only "
                        "finding and a unit-level uncertainty without an uncertain report needs its own disclosure. "
                        "Report actionable problems with verdict:hold, otherwise verdict:pass. Preserve exact formulas "
                        "and unresolved attributions in the translation and distinguish textual order from historical fact.")}
        return None

    def output(self, stage, value, previous):
        if stage == "comparison":
            locations = dict(zip(UNITS, BLOCKS, strict=True))
            run.need(all(row.get("referenceLocation") in (None, locations[row["unitId"]]) for row in value["coverage"]),
                     "reference location outside the unit's qualified excerpt")
        elif stage == "witness":
            self.validate_witness(value, previous)
        elif stage == "names":
            require_name_coverage(value["names"], self.name_anchors)
        elif stage == "audit":
            run.workflow.closed(value, ("translation", "structure", "judgments"))
            hadith_structure_v2.validate_audit(self.graph, value["structure"])
            judgments = value["judgments"]
            run.need(type(judgments) is list and [row["unitId"] for row in judgments] == UNITS,
                     "exact independent structure judgments required")
            for row in judgments:
                run.workflow.closed(row, ("unitId", "reasons"))
                reasons = row["reasons"]
                run.need(type(reasons) is list and len(reasons) == len(hadith_structure_v2.CHECKS),
                         "all ordered structure reasons required")
                for reason in reasons:
                    run.workflow.text(reason)
            for limit in self.inputs("audit", previous)["requiredLimits"]:
                run.need(limit in value["structure"]["limits"], "required trial limitation missing")
            return value["translation"]
        return value


def trial_directory(value):
    directory = run.private(value)
    run.need(directory.parent == TRIAL_ROOT, "trial run must be an immediate child of its private trial root")
    return directory


def initialize(operator, directory=None):
    directory = trial_directory(directory if directory is not None else TRIAL)
    run.verify_operator(operator, METHOD)
    directory.mkdir(exist_ok=True)
    companion = run.read(COMPANION)
    a = companion["artifacts"]
    source_path = run.pinned(a["source"])
    graph_path = run.pinned(a["graph"])
    ledger_path = run.pinned(a["ledger"])
    proof = run.read(run.pinned(a["auditProof"]))
    original_profile = run.workflow.load_profile(PROFILE)
    run.need(companion["contractSha256"] == hadith_structure_v2.contract_hash(), "Friday structure contract drift")
    run.need(run.workflow.file_hash(ledger_path) == original_profile["nameLedger"]["sha256"], "Friday name ledger drift")
    source = run.workflow.inventory(source_path, original_profile)
    scope = run.workflow.select_scope(source, UNITS)
    graph = run.read(graph_path)
    chosen = {"version": graph["version"], "units": [u for u in graph["units"] if u["id"] in UNITS]}
    # This is a graph candidate projected from retained records, with fresh
    # independent Arabic scrutiny still required for the rehearsal.
    gold_path = run.pinned(a["gold"])
    inventory = run.read(gold_path)
    hadith_occurrence_checks.validate_bound(source_path, graph_path, gold_path, ledger_path)
    run.need(proof.get("audit") == run.read(run.pinned(a["audit"])), "Friday retained audit artifact drift")
    mentions = [m for m in inventory["alignmentMentions"] if m["unitId"] in UNITS]
    registry, sections = excerpt()
    run.save(directory / "graph.json", chosen)
    run.save(directory / "occurrences.json", {"alignmentMentions": mentions})
    run.save(directory / "reference.json", sections)
    run.save(directory / "adopter.json", {
        "graph": run.pin(directory / "graph.json"), "inventory": run.pin(directory / "occurrences.json"),
        "registry": run.pin(REGISTRY), "authorizedReference": run.pin(REFERENCE), "decision": run.pin(DECISION),
    })
    profile = copy.deepcopy(original_profile)
    profile["limitations"].append("Private fixed-scope trial; no production coverage credit or publication.")
    profile["coordinatorMethod"] = dict(id="trial-operator-sol-low", **METHOD)
    profile["methods"] = {s: dict(id="trial-" + s + "-sol-low", **METHOD) for s in run.workflow.STAGES}
    ref = run.pin(directory / "reference.json")
    profile["witnesses"] = [{
        "id": registry["witnessId"], "edition": registry["edition"], "attribution": registry["translator"],
        "sha256": ref["sha256"], "bytes": ref["bytes"], "rightsBasis": DECISION.relative_to(ROOT).as_posix(),
        "publicationAllowed": False, "translationAllowed": False, "processingAllowed": True, "commercialAllowed": True,
    }]
    profile["englishComparison"] = {"enabled": True, "witnessId": registry["witnessId"],
                                    "reason": "Owner-approved private post-critique comparison in fixed trial."}
    for file in (Path(__file__).resolve(), Path(run.__file__), Path(host.__file__), DECISION,
                 Path(hadith_structure_v2.__file__), Path(hadith_occurrence_checks.__file__),
                 Path(reference_comparison_v1.__file__), Path(reference_comparison_indexed_v1.__file__)):
        profile["policyFiles"][file.relative_to(ROOT).as_posix()] = run.workflow.file_hash(file)
    adopter_pin = run.pin(directory / "adopter.json")
    profile["policyFiles"][(directory / "adopter.json").relative_to(ROOT).as_posix()] = adopter_pin["sha256"]
    run.save(directory / "profile.json", profile)
    verified = run.workflow.load_profile(directory / "profile.json")
    # Issue 51 tracks the rehearsal. It is independent of production claims and
    # never calls the production prepare/submit entry points.
    packet = dict(version=1, profileSha256=run.workflow.digest(verified), sourceSha256=profile["source"]["sha256"],
                  coordinatorSessionId=operator, issue=51, units=scope, context=[], exclusions=source["exclusions"],
                  humanReview="unreviewed")
    packet["runId"] = run.workflow.digest(packet)
    run.save(directory / "packet.json", packet)
    run.save(directory / "run.json", {"version": 1, "profile": run.pin(directory / "profile.json"),
                                    "source": run.pin(source_path), "reference": ref,
                                    "adopter": adopter_pin})
    print(host.canonical(run.Run(directory, adopter=FridayTrial).next()))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, add_help=False, allow_abbrev=False)
    parser.add_argument("--run", default=TRIAL)
    opts, args = parser.parse_known_args(sys.argv[1:] if argv is None else argv)
    try:
        directory = trial_directory(opts.run)
        if args and args[0] == "initialize":
            init = argparse.ArgumentParser(description=__doc__)
            init.add_argument("--operator", required=True)
            return initialize(init.parse_args(args[1:]).operator, directory)
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(host.canonical({"action": "hold", "kind": "trial-setup", "reason": str(error)}), file=sys.stderr)
        return 2
    return run.main([*args, "--run", str(directory)], adopter=FridayTrial)


if __name__ == "__main__":
    raise SystemExit(main())

