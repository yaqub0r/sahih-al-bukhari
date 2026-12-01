"""Recover an authenticated bilingual audit hold without redoing unrelated Core stages."""

import argparse
from pathlib import Path

import bukhari_book_core_revision_v1 as recovery
import bukhari_book_core_v1 as core
import bukhari_book_production_v1 as production
import bukhari_book_structure_v1 as structure
import translation_book_evidence_v1 as evidence
import translation_run_v1 as run

W = run.workflow
KIND = "private-bukhari-bilingual-arabic-attribution-revision-v1"


def qualified_hold(prior_path, ready_path):
    prior = recovery.RevisionRun(prior_path)
    ready_path = run.private(ready_path)
    setup = run.read(ready_path)
    binding = run.read(ready_path.parent / "qualification-binding.json")
    config_path = run.pinned(binding["configuration"])
    run.need(production.bind_profile(config_path, ready_path.parent) == run.pin(ready_path)
             and setup["profile"] == prior.config["profile"], "source and current authentic Core profile must agree")
    source, ledger, inventory, context, notes = (run.pinned(binding[key]) for key in
                                                  ("source", "ledger", "coverage", "context", "annotations"))
    g = production.configuration(config_path)["structure"]
    submission = run.private(prior.path / "submission.json")
    original = run.read(submission)
    run.need(original == W.submit(prior.path, prior.packet, prior.profile,
                                  run.read(prior.path / "claims-submit.json")), "exact prior submission did not requalify")
    sha = structure.operate("prepare-audit", source, ledger, inventory, context, notes,
                            g["extraction"], g["audit"], g["operator"], g["out"], submission)
    audit = run.private(g["audit"])
    held, proof = evidence.authenticate(audit, sha)
    graph = run.pinned(binding["graph"])
    graph_data = run.read(graph)
    units = {row["id"]: row for row in graph_data["units"]}
    W.closed(held, ("verdict", "checkedUnitIds", "checks", "findings", "limits"))
    run.need(held["verdict"] == "hold" and held["checkedUnitIds"] == list(units)
             and held["checks"] == structure.h2.CHECKS
             and type(held["findings"]) is list and type(held["limits"]) is list,
             "actual full bilingual audit hold required")
    findings = []
    for item in held["findings"]:
        W.closed(item, ("id", "unitId", "reportId", "status", "detail"))
        W.text(item["id"])
        W.text(item["detail"])
        run.need(item["unitId"] in units and (item["reportId"] is None or
                 item["reportId"] in {r["id"] for r in units[item["unitId"]]["reports"]}), "held finding scope drift")
        if item["status"] == "actionable":
            findings.append(item)
    run.need(findings and len({f["id"] for f in findings}) == len(findings), "specific distinct actionable findings required")
    policy = {
        "version": 1, "kind": KIND, "ready": run.pin(ready_path), "priorRun": str(prior.path),
        "priorSubmission": run.pin(submission), "priorAdjudication": run.pin(prior.path / "adjudication.json"),
        "heldAuditInput": run.pin(audit / "input.json"), "heldAudit": run.pin(audit / "output.json"),
        "heldAuditProofSha256": W.digest(proof), "graph": run.pin(graph),
        "adapterSha256": W.file_hash(Path(__file__)), "recoveryBaseSha256": W.file_hash(Path(recovery.__file__)),
        "findings": findings,
    }
    return prior, policy, {uid: units[uid] for uid in units if uid in {f["unitId"] for f in findings}}


class BilingualRevisionRun(recovery.RevisionRun):
    def __init__(self, directory):
        directory = run.private(directory)
        revision = run.read(directory / "bilingual-revision.json")
        self.original, expected, self.held_graphs = qualified_hold(run.private(revision["priorRun"]),
                                                                  run.pinned(revision["ready"]))
        self.original_adjudication = self.original.previous["adjudication"]
        self.deficits = expected["findings"]
        self.namespace = run.host.digest(str(directory).encode("utf-8"))[:8]
        run.need(directory != self.original.path and revision == expected
                 and run.read(directory / "run.json") == self.original.config
                 and run.read(directory / "packet.json") == self.original.packet, "bounded bilingual revision binding drift")
        core.BookRun.__init__(self, directory, adopter=recovery.RevisionAdopter)
        run.need(tuple(self.previous)[:len(recovery.PREFIX)] == recovery.PREFIX, "authenticated unchanged prefix required")

    def envelope(self, stage, previous):
        result = core.BookRun.envelope(self, stage, previous)
        if stage == "adjudication":
            result.update(
                boundedBilingualRevision={"frozenAdjudication": self.original_adjudication,
                                           "actualArabicAttributionFindings": self.deficits,
                                           "exactAdmittedGraphByAffectedUnit": self.held_graphs},
                requiredNameLiteralCounts=recovery.exact_counts(self.adopter.name_anchors),
            )
            result["rules"] += (
                " Reconsider only the held bilingual attribution findings against Arabic and the exact graph. "
                "Make the smallest fresh English correction that explicitly distinguishes the attested speakers. "
                "Preserve all other unit rows and finding decisions verbatim, all qualified names at their exact "
                "case-sensitive multiplicity, all protected formula occurrences, and source-supported uncertainty. "
                "The finding and graph guide independent Arabic verification; do not introduce unsupported speech."
            )
        if stage == "names":
            result["rules"] += " Each distinct reviewed name occurrence needs its own distinct exact English target span."
        return result


def prepare(prior_path, ready_path, directory):
    prior, policy, _ = qualified_hold(prior_path, ready_path)
    directory = run.private(directory)
    run.need(directory != prior.path, "preserve the prior complete Core unchanged")
    directory.mkdir(exist_ok=True)
    claims = core.claim_snapshot(prior.profile, directory, "prepare")
    packet = prior.packet
    fresh = W.prepare(run.pinned(prior.config["profile"]), run.pinned(prior.config["source"]),
                      [row["id"] for row in packet["units"]], packet["issue"], claims, packet["coordinatorSessionId"])
    run.need(fresh == packet, "live revised attempt differs from exact original source packet")
    for filename in ("run.json", "packet.json", "reference.json", "workflow-config.json",
                     *(f"{stage}{suffix}.json" for stage in recovery.PREFIX for suffix in ("", "-capture"))):
        recovery.exact_copy(run.private(prior.path / filename), run.private(directory / filename))
    run.save(directory / "bilingual-revision.json", policy)
    return BilingualRevisionRun(directory).next()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "next", "admit", "submit"))
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--prior", type=Path)
    parser.add_argument("--ready", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        result = prepare(args.prior, args.ready, args.run)
    else:
        scope = BilingualRevisionRun(args.run)
        command = {"next": scope.next, "admit": scope.admit, "submit": lambda: core.submit(scope)}
        result = command[args.action]()
    print(run.host.canonical(result))


if __name__ == "__main__":
    main()
