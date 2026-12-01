"""Bind the checked Fear Prayer adjudication method without changing prior profiles."""

import argparse
from copy import deepcopy
from pathlib import Path

import bukhari_book_core_revision_v1 as recovery
import bukhari_book_core_strict_v1 as strict
import bukhari_book_core_v1 as core
import bukhari_book_eligibility_evidence_v1 as eligibility
import bukhari_book_production_v1 as production
import bukhari_book_production_compact_v1 as compact_production
import bukhari_book_textual_name_structure_v1 as textual
import translation_run_v1 as run

W = run.workflow
ADJUDICATION = {"id": "bukhari-adjudication-sol-medium", "provider": "openai",
                "model": "gpt-6.2-sol", "reasoning": "medium"}
BINDING = "method-activation.json"


def profile_for_future(base_profile):
    profile = deepcopy(base_profile)
    methods = profile["methods"]
    run.need(methods["adjudication"]["id"] == "bukhari-adjudication-sol-low",
             "expected independently qualified Sol-low baseline method")
    methods["adjudication"] = ADJUDICATION.copy()
    paths = (Path(__file__).resolve(), Path(eligibility.__file__).resolve(),
             Path(strict.__file__).resolve(), Path(recovery.__file__).resolve(), Path(textual.__file__).resolve())
    profile["policyFiles"].update({core.relative(p): W.file_hash(p) for p in paths})
    return profile


def derive(base_ready, out):
    base_ready, out = run.private(base_ready), run.private(out)
    run.need(out != base_ready.parent, "preserve original reviewed readiness")
    bound = run.read(base_ready.parent / "qualification-binding.json")
    configuration = run.pinned(bound["configuration"])
    protocol = bound.get("reviewProtocol")
    run.need(protocol in (None, compact_production.KIND), "unregistered qualified name review protocol")
    binder = compact_production if protocol == compact_production.KIND else production
    run.need(binder.bind_profile(configuration, base_ready.parent) == run.pin(base_ready),
             "the actual source, names, reference and extraction must reproduce")
    config = production.configuration(configuration)
    textual.validate(run.read(run.private(config["source"]["auxiliary"])),
                     run.read(run.pinned(bound["annotations"])), run.read(run.pinned(bound["coverage"])),
                     run.read(run.pinned(bound["graph"])))
    ready = run.read(base_ready)
    context = run.read(run.pinned(ready["context"]))
    owned = set(context["ownedUnitIds"])
    permitted = {"bukhari-l005679", "bukhari-l005680", "bukhari-l005688",
                 "bukhari-l005693", "bukhari-l005694", "bukhari-l005698",
                 "bukhari-l005703", "bukhari-l005704"}
    run.need(config["division"] == 18 and owned and owned <= permitted,
             "medium adjudication is authorized for the remaining Fear Prayer scopes only")
    out.mkdir(exist_ok=True)
    profile = profile_for_future(W.load_profile(run.pinned(ready["profile"])))
    profile_path = out / "profile.json"
    run.save(profile_path, profile)
    W.load_profile(profile_path)
    run.save(out / BINDING, {"version": 1, "kind": "fear-prayer-adjudication-method-only-v1",
                            "baseReadiness": run.pin(base_ready), "profile": run.pin(profile_path),
                            "method": ADJUDICATION})
    derived = out / "ready.json"
    run.save(derived, {**ready, "profile": run.pin(profile_path)})
    return run.pin(derived)


def verified(ready):
    ready = run.private(ready)
    binding = run.read(ready.parent / BINDING)
    base = run.pinned(binding["baseReadiness"])
    run.need(derive(base, ready.parent) == run.pin(ready), "reviewed method activation drift")
    return base


def prepare(directory, ready_path, issue, operator):
    core.positive_issue(issue)
    directory, ready_path = run.private(directory), run.private(ready_path)
    verified(ready_path)
    ready = run.read(ready_path)
    profile_path, source_path = (run.pinned(ready[k]) for k in ("profile", "source"))
    profile = W.load_profile(profile_path)
    source = W.inventory(source_path, profile)
    run.verify_operator(operator, profile["coordinatorMethod"])
    directory.mkdir(exist_ok=True)
    claims = core.claim_snapshot(profile, directory, "prepare")
    ids = [u["id"] for u in source["units"]]
    packet = W.prepare(profile_path, source_path, ids, issue, claims, operator)
    run.save(directory / "packet.json", packet)
    run.save(directory / "reference.json", run.read(run.pinned(ready["reference"])))
    run.save(directory / "run.json", {key: ready[key] for key in ("version", "profile", "source", "reference", "adopter")})
    run.save(directory / "workflow-config.json", {key: core.relative(run.pinned(ready[label])) for key, label in
             (("profile", "profile"), ("source", "source"), ("coverage", "coverage"), ("continuedContext", "context"))})
    run.save(directory / "exact-name-policy.json", strict.pinned_policy(ready_path))
    run.save(directory / eligibility.MARKER, eligibility.pinned_policy(ready_path))
    return EligibilityRun(directory).next()


class EligibilityRun(eligibility.EligibilityRun):
    def __init__(self, directory):
        directory = run.private(directory)
        policy = run.read(directory / eligibility.MARKER)
        verified(run.pinned(policy["ready"]))
        super().__init__(directory)

    def envelope(self, stage, previous):
        envelope = super().envelope(stage, previous)
        if stage == "adjudication":
            envelope["rules"] += (
                " Trace every printed transmission relation and each narrative or quoted speaker from the Arabic, "
                "including relations omitted by earlier review. Preserve the exact direction of first-person "
                "receipt, distinct source clauses, parallel links, and explicit connectors. Keep uncertainties "
                "visible and do not infer extra narrators or sequence from English syntax."
            )
        return envelope


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("derive", "prepare", "next", "admit", "submit"))
    for arg in ("run", "base", "out", "ready"):
        parser.add_argument("--" + arg, type=Path)
    parser.add_argument("--issue", type=int)
    parser.add_argument("--operator")
    args = parser.parse_args()
    if args.action == "derive":
        result = derive(args.base, args.out)
    elif args.action == "prepare":
        result = prepare(args.run, args.ready, args.issue, args.operator)
    else:
        scope = EligibilityRun(args.run)
        command = {"next": scope.next, "admit": scope.admit, "submit": lambda: core.submit(scope)}
        result = command[args.action]()
    print(run.host.canonical(result))


if __name__ == "__main__":
    main()
