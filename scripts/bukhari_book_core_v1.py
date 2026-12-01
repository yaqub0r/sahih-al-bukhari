"""Run the bounded Arabic-first Bukhari core workflow on qualified production data."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

import bukhari_book_output_v1 as output_contract
import translation_run_input_capacity_v1 as capacity
import translation_run_v1 as run

sys.path.insert(0, str(run.ROOT))
from scripts import continued_context_v2 as carry

W = run.workflow
NAME_FIELDS = ("unitId", "nameId", "start", "end")
RISK_LIMIT = (
    "Private post-critique comparison under the owner's accepted uncertainty. "
    "Permission is unconfirmed and comparison English is excluded from publication."
)


def relative(path):
    return path.resolve().relative_to(run.ROOT).as_posix()


def anchors(source, inventory, ledger):
    units = {row["id"]: row["arabic"] for row in source}
    registered = {row["id"]: {pair["arabic"]: pair["english"] for pair in row["renderings"]}
                  for row in ledger["identities"]}
    result = []
    for row in inventory["alignmentMentions"]:
        W.closed(row, NAME_FIELDS)
        arabic = units[row["unitId"]][row["start"]:row["end"]]
        result.append({**row, "arabic": arabic, "english": registered[row["nameId"]][arabic]})
    return result


class Adopter:
    policy_files = (Path(__file__), Path(output_contract.__file__), Path(output_contract.generic.__file__), Path(carry.__file__))

    def __init__(self, directory, inputs, packet, profile):
        self.packet = packet
        config = run.read(inputs)
        W.closed(config, ("version", "coverage", "context", "sourceNotes", "reference", "witnessId"))
        run.need(type(config["version"]) is int and config["version"] == 1, "unsupported book core inputs")
        self.ledger = run.read(W.safe_path(run.ROOT, profile["nameLedger"]["path"]))
        coverage, context, notes, ref = (run.read(run.bound_adopter(profile, config[key])) for key in
                                         ("coverage", "context", "sourceNotes", "reference"))
        ids = [u["id"] for u in packet["units"]]
        run.need(coverage["sourceSha256"] == packet["sourceSha256"] and coverage["checkedUnitIds"] == ids
                 and coverage["ledgerSha256"] == profile["nameLedger"]["sha256"], "reviewed name binding drift")
        run.need(context["ledgerSha256"] == profile["nameLedger"]["sha256"]
                 and set(context["ownedUnitIds"] + context["contextUnitIds"]) == set(ids),
                 "reviewed context accounting drift")
        self.inventory = coverage
        self.context = context
        self.notes = notes
        self.name_anchors = anchors(packet["units"], coverage, self.ledger)
        self.witness_id = config["witnessId"]
        self.blocks = {b["id"]: b for b in ref["blocks"]}
        self.locations = ref["locationsByUnit"]
        run.need(ref["witnessId"] == self.witness_id == profile["englishComparison"]["witnessId"]
                 and ref["sourceSha256"] == packet["sourceSha256"], "production comparison binding drift")
        run.need(set(self.locations) == set(ids) and len(self.blocks) == len(ref["blocks"])
                 and all(set(values) <= self.blocks.keys() for values in self.locations.values()),
                 "reference coverage outside qualified packet")
        run.need(run.read(directory / "reference.json") == ref["blocks"], "sealed comparison excerpt changed")

    def witness_blocks(self, previous):
        affected = {f["unitId"] for f in W.all_findings(previous)}
        return [{"unitId": uid, "location": f"{block['id']}:{block['start']}:{block['end']}",
                 "text": block["text"], "sha256": block["sha256"]}
                for uid in self.locations if uid in affected for block in
                (self.blocks[bid] for bid in self.locations[uid])]

    def inputs(self, stage, previous):
        if stage == "comparison":
            return {"referenceLocationsByUnit": self.locations,
                    "rules": "Use only a block ID qualified for that exact unit as a non-null referenceLocation. "
                             "A verified omission has null referenceLocation. Distinguish omitted clauses or "
                             "chains from mistranslation. Use the exact outputContract categories."}
        if stage == "witness":
            return {"witnessId": self.witness_id, "blocks": self.witness_blocks(previous),
                    "rules": "Use at most one complete supplied block per finding and no outside source. "
                             "Cite the exact witnessId, location and sha256 with status retrieved. A resolved "
                             "reference omission with a corresponding complete supplied block requires its "
                             "exact citation. If no corresponding block exists, explain the qualified omission "
                             "without asserting a retrieval. Other findings can be resolved against Arabic alone."}
        if stage in ("adjudication", "names"):
            return {"reviewedNames": self.name_anchors,
                    "rules": "Preserve every exact English name literal case-sensitively in its unit. Recast "
                             "surrounding syntax when needed. The names stage must account for each exact "
                             "reviewed occurrence once, including distinct nested names."}
        if stage == "audit":
            return {"reviewedNameCount": len(self.name_anchors), "independentAuthorship": RISK_LIMIT}
        return None

    def validate_witness(self, value, previous):
        selected = {f["id"]: f["unitId"] for f in W.all_findings(previous)}
        omissions = {fid for row in previous["comparison"]["coverage"] if row["status"] == "reference-omits"
                     for fid in row["findingIds"]}
        blocks = {(block["unitId"], block["location"], block["sha256"])
                  for block in self.witness_blocks(previous)}
        for decision in value["decisions"]:
            fid = decision["findingId"]
            uid = selected[fid]
            citations = decision["evidence"]
            run.need(len(citations) <= 1, "each finding has at most one qualified witness block")
            for citation in citations:
                run.need(citation["witnessId"] == self.witness_id and citation["status"] == "retrieved"
                         and (uid, citation["location"], citation["sha256"]) in blocks,
                         "witness citation outside exact exposed passage")
            if fid in omissions and decision["status"] == "resolved" and self.locations[uid]:
                run.need(citations, "a resolved omission needs its exact supplied witness location")

    def source_uncertainty_findings(self, findings):
        cases = [note for note in self.notes if note["classification"] in {"textual-uncertainty", "boundary-formula"}]
        required = set()
        for note in cases:
            matching = [finding for finding in findings if finding["unitId"] == note["unitId"]
                        and finding["start"] == note["start"] and finding["end"] == note["end"]]
            run.need(len(matching) == 1, "each substantive source concern needs an exact Arabic critique finding")
            required.add(matching[0]["id"])
        return required

    def output(self, stage, value, previous):
        if stage in ("blind", "adjudication"):
            carry.validate_carried(self.context, value)
        if stage == "critique":
            self.source_uncertainty_findings(value["findings"])
        if stage == "comparison":
            for row in value["coverage"]:
                location = row["referenceLocation"]
                run.need(location is None or location in self.locations[row["unitId"]],
                         "comparison cites an unqualified unit block")
        elif stage == "witness":
            self.validate_witness(value, previous)
        elif stage == "adjudication":
            required = self.source_uncertainty_findings(previous["critique"]["findings"])
            unresolved = {decision["findingId"] for decision in value["decisions"]
                          if decision["disposition"] == "unresolved"}
            run.need(required <= unresolved, "authenticated source uncertainty must survive adjudication")
            run.name_choices(self.packet["units"], value["units"], self.ledger, self.name_anchors)
            english = {row["id"]: row for row in value["units"]}
            source = {row["id"]: row for row in self.packet["units"]}
            for note in self.notes:
                uid = note["unitId"]
                rendered = english[uid]
                if note["classification"] == "nonlinguistic-transcription-residue":
                    run.need(note["literal"] not in rendered["english"], "reviewed source residue in final English")
                if note["classification"] == "boundary-formula":
                    spans = source[uid]["formulaSpans"]
                    index = next(i for i, span in enumerate(spans)
                                 if (span["start"], span["end"]) == (note["start"], note["end"]))
                    target = rendered["formulaTargets"][index]
                    start = target["start"]
                    run.need(start == 0 or rendered["english"][:start].endswith("\n\n"),
                             "protected boundary invocation needs a separate English paragraph")
        elif stage == "names":
            actual = sorted(tuple(row[key] for key in NAME_FIELDS) for row in value["names"])
            expected = sorted(tuple(row[key] for key in NAME_FIELDS) for row in self.name_anchors)
            run.need(actual == expected, "names must reconcile every qualified occurrence exactly once")
        return value


def positive_issue(issue):
    run.need(type(issue) is int and issue > 0, "this production run requires one positive live assignment issue")


class BookRun(capacity.Run):
    def __init__(self, directory, adopter=None):
        super().__init__(directory, adopter)
        positive_issue(self.packet["issue"])

    def envelope(self, stage, previous):
        envelope = super().envelope(stage, previous)
        envelope["outputContract"] = output_contract.core_contract(stage, self.packet, previous)
        if stage == "comparison":
            envelope.pop("checks")
        if stage in ("blind", "adjudication") and self.adopter.context["inherited"]:
            envelope["frozenCarry"] = [
                {"unitId": row["unitId"], **row["record"]["translation"]}
                for row in self.adopter.context["inherited"]
            ]
            envelope["rules"] += (" Reproduce every frozenCarry unit's English exactly and select the "
                                  "same formula occurrences. Newly translate only owned source units.")
        if self.adopter.notes and stage in ("blind", "critique", "comparison", "adjudication", "audit"):
            envelope["sourcePolicy"] = self.adopter.notes
            envelope["rules"] += (" Follow each verified source note. Preserve all Arabic in coverage. "
                                  "A protected boundary-formula is copied exactly and set off in its "
                                  "own paragraph without attributing it to the reported speaker. At critique "
                                  "record one finding with the exact unchanged source note offsets for each "
                                  "textual-uncertainty and boundary-formula. At adjudication retain the Arabic "
                                  "meaning and leave those substantive findings unresolved for final public "
                                  "uncertainty disclosure, even when the independent English is accurate.")
        return envelope


def claim_snapshot(profile, directory, phase):
    route = "repos/" + profile["repository"] + "/issues?state=open&per_page=100"
    completed = subprocess.run(["gh", "api", "--paginate", "--slurp", route],
                               cwd=run.ROOT, text=True, encoding="utf-8", capture_output=True, check=True)
    issues = [issue for page in json.loads(completed.stdout) for issue in page]
    run.save(directory / f"live-issues-{phase}.json", issues)
    claims = []
    for issue in issues:
        body = issue.get("body") or ""
        if W.MARKER not in body:
            continue
        matches = re.findall(re.escape(W.MARKER) + r"(.*?) -->", body)
        run.need(len(matches) == 1 and body.count(W.MARKER) == 1 and "pull_request" not in issue,
                 "malformed live claim marker")
        claim = run.host.parse(matches[0])
        W.closed(claim, ("workId", "sourceSha256", "unitIds"))
        run.need(type(claim["unitIds"]) is list and claim["unitIds"]
                 and all(type(uid) is str for uid in claim["unitIds"]), "invalid live claim coverage")
        if claim["workId"] == profile["workId"]:
            claims.append({**claim, "issue": issue["number"], "assignees": [a["login"] for a in issue["assignees"]]})
    run.save(directory / f"claims-{phase}.json", claims)
    return claims


def prepare(directory, ready_path, issue, operator):
    from bukhari_book_production_v1 import bind_profile

    positive_issue(issue)
    directory, ready_path = run.private(directory), run.private(ready_path)
    binding = run.read(run.private(ready_path.parent / "qualification-binding.json"))
    configuration = run.pinned(binding["configuration"])
    run.need(bind_profile(configuration, ready_path.parent) == run.pin(ready_path),
             "ready binding must reproduce from authenticated source, names, reference and extraction")
    ready = run.read(ready_path)
    W.closed(ready, ("version", "profile", "source", "reference", "coverage", "context", "adopter"))
    run.need(type(ready["version"]) is int and ready["version"] == 1, "unsupported production readiness")
    profile_path, source_path = (run.pinned(ready[key]) for key in ("profile", "source"))
    profile = W.load_profile(profile_path)
    source = W.inventory(source_path, profile)
    run.verify_operator(operator, profile["coordinatorMethod"])
    directory.mkdir(exist_ok=True)
    claims = claim_snapshot(profile, directory, "prepare")
    ids = [u["id"] for u in source["units"]]
    packet = W.prepare(profile_path, source_path, ids, issue, claims, operator)
    run.save(directory / "packet.json", packet)
    run.save(directory / "reference.json", run.read(run.pinned(ready["reference"])))
    run.save(directory / "run.json", {key: ready[key] for key in ("version", "profile", "source", "reference", "adopter")})
    run.save(directory / "workflow-config.json", {key: relative(run.pinned(ready[label])) for key, label in
             (("profile", "profile"), ("source", "source"), ("coverage", "coverage"), ("continuedContext", "context"))})
    return BookRun(directory, adopter=Adopter).next()


def submit(scope):
    packet, profile, directory = scope.packet, scope.profile, scope.path
    positive_issue(packet["issue"])
    completed = W.completed(directory, packet, profile)
    html = directory / "review.html"
    expected = W.render(packet, completed, profile)
    if not html.exists():
        with html.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(expected)
    run.need(html.read_text(encoding="utf-8") == expected, "bilingual rendering drift")
    claims = claim_snapshot(profile, directory, "submit")
    candidate = W.submit(directory, packet, profile, claims)
    carry.validate_carried(scope.adopter.context, candidate)
    run.save(directory / "submission.json", candidate)
    return run.pin(directory / "submission.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "next", "retry", "admit", "submit"))
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--ready", type=Path)
    parser.add_argument("--issue", type=int)
    parser.add_argument("--operator")
    args = parser.parse_args()
    if args.action == "prepare":
        result = prepare(args.run, args.ready, args.issue, args.operator)
    else:
        scope = BookRun(args.run, adopter=Adopter)
        if args.action == "submit":
            result = submit(scope)
        elif args.action == "admit":
            result = scope.admit()
        else:
            result = scope.next(retry=args.action == "retry")
    print(run.host.canonical(result))


if __name__ == "__main__":
    main()
