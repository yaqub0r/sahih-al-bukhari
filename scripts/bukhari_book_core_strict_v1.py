"""Use the exact name multiplicity guard on first-attempt production cohorts."""

import argparse
from pathlib import Path

import bukhari_book_core_revision_v1 as names
import bukhari_book_core_v1 as core
import translation_run_v1 as run


def pinned_policy(ready):
    return {"version": 1, "kind": "exact-production-name-multiplicity-v1",
            "ready": run.pin(ready), "adapterSha256": run.workflow.file_hash(Path(__file__)),
            "nameGuardSha256": run.workflow.file_hash(Path(names.__file__))}


class StrictRun(core.BookRun):
    def __init__(self, directory):
        directory = run.private(directory)
        policy = run.read(directory / "exact-name-policy.json")
        ready = run.pinned(policy["ready"])
        run.need(policy == pinned_policy(ready), "exact-name production policy drift")
        run.need(run.read(ready)["profile"] == run.read(directory / "run.json")["profile"],
                 "corrected name guard is bound to another profile")
        super().__init__(directory, adopter=names.RevisionAdopter)

    def envelope(self, stage, previous):
        envelope = super().envelope(stage, previous)
        if stage == "adjudication":
            envelope["requiredNameLiteralCounts"] = names.exact_counts(self.adopter.name_anchors)
            envelope["rules"] += (
                " Every required literal must occur with exact case at least its supplied count in its "
                "own unit. A mixed-case substitute does not qualify. Recast the surrounding sentence "
                "when ordinary sentence capitalization would change a name literal, without changing "
                "meaning, attribution or formulas."
            )
        if stage == "names":
            envelope["rules"] += " Each distinct reviewed name occurrence needs its own distinct exact English target span."
        return envelope


def prepare(directory, ready_path, issue, operator):
    ready_path, directory = run.private(ready_path), run.private(directory)
    launch = core.prepare(directory, ready_path, issue, operator)
    run.need(launch["stage"] == "blind" and launch["attempt"] == 1, "apply the exact name guard before the first worker")
    run.save(directory / "exact-name-policy.json", pinned_policy(ready_path))
    checked = StrictRun(directory).next()
    run.need(checked == launch, "exact name guard changed the already prepared blind transport")
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "next", "admit", "submit"))
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--ready", type=Path)
    parser.add_argument("--issue", type=int)
    parser.add_argument("--operator")
    args = parser.parse_args()
    if args.action == "prepare":
        result = prepare(args.run, args.ready, args.issue, args.operator)
    else:
        scope = StrictRun(args.run)
        command = {"next": scope.next, "admit": scope.admit, "submit": lambda: core.submit(scope)}
        result = command[args.action]()
    print(run.host.canonical(result))


if __name__ == "__main__":
    main()
