"""Bind a Fear Prayer packet with an authenticated compact independent name review."""

import argparse
from pathlib import Path

import bukhari_book_names_review_compact_v1 as compact
import bukhari_book_production_v1 as base

run, W, core = base.run, base.W, base.core
reference, scope, structure = base.reference, base.scope, base.structure
evidence, h2 = base.evidence, base.h2
KIND = "lossless-contextual-name-review-v1"


def prepare_bindings(configuration_path, out):
    config = base.configuration(configuration_path)
    run.need(config["division"] == 18 and config["version"] == 3, "qualified Fear Prayer context required")
    out = run.private(out)
    bound = base.prepare_scope(configuration_path, out)
    source_path = run.pinned(bound["source"])
    role = config["names"]
    name_proof = compact.operate("admit", source_path, Path(role["parentLedger"]), run.pinned(bound["nameCarry"]),
                                 Path(role["lookup"]), Path(role["preparation"]), Path(role["review"]),
                                 role["operator"], Path(role["out"]))
    name_binding = run.read(run.pinned(name_proof))
    ledger, coverage = (run.pinned(name_binding[key]) for key in ("ledger", "inventory"))
    cut_path = run.pinned(bound["cut"])
    cut = run.read(cut_path)
    companions = [run.private(item) for item in config["previousCompanions"]]
    context_source, context = base.CARRY.bind_context(run.pinned(bound["contextAuthority"]), cut["ownedUnitIds"],
                                                     cut_path, companions, ledger)
    run.need(context_source == run.read(source_path), "carried source and reviewed context differ")
    run.save(out / "continued-context.json", context)
    return {**bound, "names": name_proof, "ledger": run.pin(ledger), "coverage": run.pin(coverage),
            "context": run.pin(out / "continued-context.json")}


def bind_profile(configuration_path, out):
    out = run.private(out)
    config = base.configuration(configuration_path)
    bound = prepare_bindings(configuration_path, config.get("intakeDirectory", out))
    s, r, g = config["source"], config["reference"], config["structure"]
    source_path, ledger, coverage, context = (run.pinned(bound[key]) for key in ("source", "ledger", "coverage", "context"))
    frozen, _, _ = scope.base.frozen(config["division"], s["authority"], s["inventory"], s["raw"])
    run.need(run.read(run.private(r["source"])) == frozen,
             "English comparison qualification must align the exact complete frozen division")
    reference_proof = reference.operate("admit", r["job"], r["operator"], r["source"], r["witness"], r["terms"],
                                        r["witnessId"], r["out"])
    compared = run.read(run.pinned(reference_proof))
    graph_proof = structure.operate("admit-extraction", source_path, ledger, coverage, context,
                                    run.pinned(bound["annotations"]), g["extraction"], g["audit"], g["operator"], g["out"])
    ids = [u["id"] for u in run.read(source_path)["units"]]
    mapped = {uid: compared["locationsByUnit"][uid] for uid in ids}
    required_ids = {bid for locations in mapped.values() for bid in locations}
    blocks = [block for block in compared["blocks"] if block["id"] in required_ids]
    run.save(out / "reference-bound.json", {
        "version": 1, "witnessId": r["witnessId"], "sourceSha256": bound["source"]["sha256"],
        "locationsByUnit": mapped, "blocks": blocks,
    })
    run.save(out / "reference.json", blocks)
    config_adopter = {
        "version": 1, "coverage": bound["coverage"], "context": bound["context"],
        "sourceNotes": bound["annotations"], "reference": run.pin(out / "reference-bound.json"),
        "witnessId": r["witnessId"],
    }
    run.save(out / "adopter.json", config_adopter)
    source_evidence = run.read(run.pinned(bound["approvedSource"]))
    name_evidence = run.read(run.pinned(bound["names"]))
    extraction_evidence = run.read(run.private(Path(g["out"]) / "extraction-opaque-proof.json"))
    semantic = [source_evidence["qualification"], name_evidence["preparation"], name_evidence["review"],
                compared["qualification"], extraction_evidence]
    sessions = [item["worker"]["sessionId"] for item in semantic]
    operators = {config[key]["operator"] for key in base.ROLE_CONFIG}
    run.need(len(set(sessions)) == len(sessions) and set(sessions).isdisjoint(operators),
             "fresh independent production qualification workers required")
    qualifications = {
        **bound, "reviewProtocol": KIND, "reference": reference_proof, "graph": graph_proof,
        "configuration": run.pin(run.private(configuration_path)), "semanticSessions": sessions,
    }
    run.save(out / "qualification-binding.json", qualifications)
    modules = (base, compact, core, base.names, base.context_names, reference, scope, structure, evidence, run,
               evidence.host, evidence.capacity, core.output_contract, core.output_contract.generic,
               base.collection_release, h2)
    executable = (Path(__file__), *(Path(module.__file__) for module in modules))
    policies = {p: W.file_hash(run.ROOT / p) for p in {*W.REQUIRED_POLICIES, *scope.base.POLICIES}}
    policies.update({core.relative(p): W.file_hash(p) for p in executable})
    extra = [reference.DECISION, run.pinned(bound["coverage"]), run.pinned(bound["context"]),
             run.pinned(bound["annotations"]), out / "reference-bound.json", out / "adopter.json",
             out / "qualification-binding.json", run.pinned(graph_proof)]
    policies.update({core.relative(p): W.file_hash(p) for p in extra})
    witness = run.pin(out / "reference.json")
    registry = run.read(run.pinned(compared["registry"]))
    profile = {
        "version": 1, "workId": "sahih-al-bukhari", "repository": "yaqub0r/sahih-al-bukhari",
        "intendedUse": "commercial",
        "source": {
            "id": f"bukhari-division-{config['division']:03}-jk000110",
            "edition": f"Pinned OpenITI JK000110; scoped authority in source division {config['division']}",
            "sha256": bound["source"]["sha256"], "bytes": bound["source"]["bytes"],
            "rightsBasis": "Owner-authorized scoped classical source under accepted disclosed editorial and database risks.",
            "attribution": "Classical Arabic by Muhammad ibn Ismail al-Bukhari, pinned OpenITI JK000110 transcript.",
            "publicationAllowed": True, "translationAllowed": True, "processingAllowed": True, "commercialAllowed": True,
        },
        "witnesses": [{
            "id": registry["witnessId"], "edition": registry["edition"], "attribution": registry["translator"],
            "sha256": witness["sha256"], "bytes": witness["bytes"],
            "rightsBasis": core.relative(reference.DECISION) + "; permission unconfirmed; owner accepts risk",
            "publicationAllowed": False, "translationAllowed": False, "processingAllowed": True,
            "commercialAllowed": True,
        }],
        "englishComparison": {"enabled": True, "witnessId": registry["witnessId"], "reason": core.RISK_LIMIT},
        "methods": {stage: {"id": "bukhari-" + stage + "-sol-low", **evidence.METHOD} for stage in W.STAGES},
        "coordinatorMethod": {"id": "bukhari-operator-sol-low", **evidence.METHOD},
        "policyFiles": policies,
        "limitations": [core.RISK_LIMIT, "Text-only authority. Human scholarly review remains unreviewed.",
                        "Textual ordered paths do not authenticate historical contact."],
        "nameLedger": {"path": core.relative(ledger), "sha256": bound["ledger"]["sha256"]},
    }
    profile_path = out / "profile.json"
    run.save(profile_path, profile)
    profile = W.load_profile(profile_path)
    run.need(W.inventory(source_path, profile) == run.read(source_path), "qualified packet verification failed")
    ready = {"version": 1, "profile": run.pin(profile_path), "source": bound["source"], "reference": witness,
             "coverage": config_adopter["coverage"], "context": config_adopter["context"],
             "adopter": run.pin(out / "adopter.json")}
    run.save(out / "ready.json", ready)
    claim = {"workId": profile["workId"], "sourceSha256": profile["source"]["sha256"], "unitIds": ids}
    run.save(out / "claim.json", claim)
    return run.pin(out / "ready.json")




def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare-bindings", "bind-profile"))
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    command = {"prepare-bindings": prepare_bindings, "bind-profile": bind_profile}
    print(run.host.canonical(command[args.action](args.config, args.out)))


if __name__ == "__main__":
    main()
