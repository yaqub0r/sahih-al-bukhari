"""Bind reviewed Bukhari source, private witness, names, graph, and live-claim profile."""

import argparse
from pathlib import Path
import sys

import bukhari_book_core_v1 as core
import bukhari_book_names_context_v1 as context_names
import bukhari_book_names_v1 as names
import bukhari_book_reference_v1 as reference
import bukhari_book_scope_v1 as scope
import bukhari_book_structure_v1 as structure
import translation_book_evidence_v1 as evidence
import translation_run_v1 as run

sys.path.insert(0, str(run.ROOT))
from scripts import collection_release
from scripts import hadith_structure_v2 as h2

W = run.workflow
CARRY = scope.carry
ROLE_CONFIG = {
    "source": ("operator", "job", "authority", "inventory", "raw", "owned", "auxiliary", "out"),
    "names": ("operator", "parentLedger", "preparation", "review", "out"),
    "reference": ("operator", "job", "source", "witness", "terms", "witnessId", "out"),
    "structure": ("operator", "extraction", "audit", "out"),
}


def configuration(path):
    result = run.read(run.private(path))
    keys = ("version", "division", "source", "names", "reference", "structure",
            "previousCompanions", "previousCoverage")
    W.closed(result, (*keys, "previousReadiness", "intakeDirectory") if result.get("version") == 3 else keys)
    run.need(type(result["version"]) is int and result["version"] in (1, 2, 3) and type(result["division"]) is int,
             "unsupported book profile binding")
    for role, fields in ROLE_CONFIG.items():
        W.closed(result[role], (*fields, "lookup") if role == "names" and result["version"] >= 2 else fields)
    if result["version"] == 3:
        run.need(type(result["intakeDirectory"]) is str, "qualified immutable intake directory required")
        run.private(result["intakeDirectory"])
    prior = ("previousCompanions", "previousCoverage", "previousReadiness")
    result.setdefault("previousReadiness", [])
    for key in prior:
        run.need(type(result[key]) is list and all(type(item) is str for item in result[key])
                 and len(set(result[key])) == len(result[key]), "invalid prior scope list")
    run.need(len({len(result[key]) for key in prior}) == 1,
             "prior carry requires an exact admitted companion, name inventory and readiness")
    return result


def essential_notes(notes, auxiliary_path):
    required = {"source-antecedent": "textual-uncertainty", "book-boundary-layout": "boundary-formula"}
    found = {(note["unitId"], note["classification"]) for note in notes}
    for evidence_item in run.read(run.private(auxiliary_path))["items"]:
        key = evidence_item["category"]
        if key in required:
            run.need((evidence_item["unitId"], required[key]) in found,
                     "flagged source uncertainty has no exact independently required note")


def authenticate_names(config, source, carried):
    role = config["names"]
    adapter = context_names if "lookup" in role else names
    supplemental = [role["lookup"]] if "lookup" in role else []
    return adapter.operate("admit", source, role["parentLedger"], carried, *supplemental,
                           role["preparation"], role["review"], role["operator"], role["out"])


def prior_coverage(config):
    result = []
    for manifest_path, coverage_path, ready_path in zip(config["previousCompanions"], config["previousCoverage"],
                                                       config["previousReadiness"], strict=True):
        manifest_path, coverage_path, ready_path = map(run.private, (manifest_path, coverage_path, ready_path))
        companion = h2.validate_manifest(run.read(manifest_path))
        inventory = run.read(coverage_path)
        ready = run.read(ready_path)
        binding = run.read(ready_path.parent / "qualification-binding.json")
        prior_config = configuration(run.pinned(binding["configuration"]))
        run.need(ready["coverage"] == binding["coverage"] == run.pin(coverage_path)
                 and companion["artifacts"]["source"]["sha256"] == inventory["sourceSha256"]
                 and companion["artifacts"]["ledger"]["sha256"] == inventory["ledgerSha256"]
                 and binding["source"]["sha256"] == inventory["sourceSha256"]
                 and binding["ledger"]["sha256"] == inventory["ledgerSha256"],
                 "prior companion and qualified name coverage source/ledger binding differ")
        name_proof = authenticate_names(prior_config, run.pinned(binding["source"]), run.pinned(binding["nameCarry"]))
        run.need(name_proof == binding["names"]
                 and run.read(run.pinned(name_proof))["inventory"] == run.pin(coverage_path),
                 "prior carried name inventory failed actual immutable reauthentication")
        result.append(inventory)
    return result


def prepare_scope(configuration_path, out):
    config = configuration(configuration_path)
    s = config["source"]
    frozen, _ = scope.pinned_inputs(config["division"], s["authority"], s["inventory"], s["raw"],
                                    s["owned"], s["auxiliary"])
    receipt_path = run.pinned(scope.operate("admit", s["operator"], s["job"], config["division"],
                                            s["authority"], s["inventory"], s["raw"], s["owned"], s["auxiliary"], s["out"]))
    receipt = run.read(receipt_path)
    selected = run.read(run.pinned(receipt["source"]))
    annotations = run.read(run.pinned(receipt["sourceNotes"]))
    essential_notes(annotations, s["auxiliary"])
    cut_path = run.pinned(receipt["cut"])
    cut = run.read(cut_path)
    owned = {u["id"]: u for u in selected["units"]}
    combined = {**frozen, "units": [owned.get(u["id"], u) for u in frozen["units"]]}
    planned = CARRY.plan(combined, receipt["ownedUnitIds"], cut)
    run.need(planned["contextUnitIds"] == receipt["contextUnitIds"], "continued context must match the authenticated source cut")
    out = run.private(out)
    out.mkdir(exist_ok=True)
    inventory = {}
    for previous in prior_coverage(config):
        for uid in previous["checkedUnitIds"]:
            if uid in planned["contextUnitIds"]:
                rows = [r for r in previous["mentions"] if r["unitId"] == uid]
                run.need(uid not in inventory or inventory[uid] == rows, "conflicting prior name inventory")
                inventory[uid] = rows
    run.need(set(inventory) == set(planned["contextUnitIds"]), "earlier context has no corresponding prior name inventory")
    run.save(out / "name-carry.json", {
        "carriedUnitIds": planned["contextUnitIds"],
        "inheritedMentions": [row for uid in planned["contextUnitIds"] for row in inventory[uid]],
    })
    run.save(out / "scope-source.json", planned["source"])
    run.save(out / "context-authority.json", combined)
    return {"source": run.pin(out / "scope-source.json"), "approvedSource": run.pin(receipt_path),
            "cut": run.pin(cut_path), "annotations": run.pin(run.pinned(receipt["sourceNotes"])),
            "contextAuthority": run.pin(out / "context-authority.json"),
            "nameCarry": run.pin(out / "name-carry.json")}


def prepare_bindings(configuration_path, out):
    config = configuration(configuration_path)
    out = run.private(out)
    bound = prepare_scope(configuration_path, out)
    source_path = run.pinned(bound["source"])
    name_proof = authenticate_names(config, source_path, run.pinned(bound["nameCarry"]))
    name_binding = run.read(run.pinned(name_proof))
    ledger = run.pinned(name_binding["ledger"])
    coverage = run.pinned(name_binding["inventory"])
    cut = run.read(run.pinned(bound["cut"]))
    companions = [run.private(p) for p in config["previousCompanions"]]
    context_source, context = CARRY.bind_context(run.pinned(bound["contextAuthority"]), cut["ownedUnitIds"],
                                                run.pinned(bound["cut"]), companions, ledger)
    run.need(context_source == run.read(source_path), "carried companion source differs from authenticated source cut")
    run.save(out / "continued-context.json", context)
    return bound | {"names": name_proof, "ledger": run.pin(ledger), "coverage": run.pin(coverage),
                    "context": run.pin(out / "continued-context.json")}


def bind_profile(configuration_path, out):
    out = run.private(out)
    config = configuration(configuration_path)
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
    operators = {config[key]["operator"] for key in ROLE_CONFIG}
    run.need(len(set(sessions)) == len(sessions) and set(sessions).isdisjoint(operators),
             "fresh independent production qualification workers required")
    qualifications = {
        **bound, "reference": reference_proof, "graph": graph_proof,
        "configuration": run.pin(run.private(configuration_path)), "semanticSessions": sessions,
    }
    run.save(out / "qualification-binding.json", qualifications)
    executable = (Path(__file__), Path(core.__file__), Path(names.__file__), Path(context_names.__file__), Path(reference.__file__),
                  Path(scope.__file__), Path(structure.__file__), Path(evidence.__file__), Path(run.__file__),
                  Path(evidence.host.__file__), Path(evidence.capacity.__file__), Path(core.output_contract.__file__),
                  Path(core.output_contract.generic.__file__),
                  Path(collection_release.__file__), Path(h2.__file__))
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
    parser.add_argument("action", choices=("prepare-scope", "prepare-bindings", "bind-profile"))
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    command = {"prepare-scope": prepare_scope, "prepare-bindings": prepare_bindings, "bind-profile": bind_profile}
    print(run.host.canonical(command[args.action](args.config, args.out)))


if __name__ == "__main__":
    main()
