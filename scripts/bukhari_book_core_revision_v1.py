"""Preserve authenticated Core history while recovering an exact name-occurrence hold."""

import argparse
from collections import Counter
from pathlib import Path
import re
import sys

import bukhari_book_core_v1 as core
import translation_run_v1 as run

W = run.workflow
PREFIX = ("blind", "critique", "comparison", "witness")
ROLE = "private-book-adjudication-revision-v1"


def count_requirements(anchors):
    return Counter((row["unitId"], row["english"]) for row in anchors)


def name_deficits(translations, anchors):
    text = {row["id"]: row["english"] for row in translations}
    deficits = []
    for (uid, literal), required in sorted(count_requirements(anchors).items()):
        observed = 0
        for occurrence in range(1, required + 1):
            try:
                run.exact_span(text[uid], literal, occurrence)
            except run.InputError:
                break
            observed += 1
        if observed < required:
            deficits.append({"unitId": uid, "english": literal, "required": required, "observed": observed})
    return deficits


def exact_counts(anchors):
    return [{"unitId": uid, "english": literal, "count": count}
            for (uid, literal), count in sorted(count_requirements(anchors).items())]


def require_unique_targets(names):
    targets = [(row["unitId"], row["targetStart"], row["targetEnd"]) for row in names]
    run.need(len(set(targets)) == len(targets), "distinct source name occurrences need distinct exact target spans")


def exact_copy(source, target):
    raw = source.read_bytes()
    if target.exists():
        run.need(target.read_bytes() == raw, "copied authenticated prefix artifact changed")
        return
    with target.open("xb") as handle:
        handle.write(raw)


def sealed_inputs(original):
    run.need(tuple(original.previous) == (*PREFIX, "adjudication"), "exact independently authenticated five-stage hold required")
    hold = run.private(original.path / "attempts/names-01/hold.json")
    run.need(hold.is_file() and not (original.path / "submission.json").exists(), "names-stage hold required")
    adjudication = original.previous["adjudication"]
    deficits = name_deficits(adjudication["units"], original.adopter.name_anchors)
    run.need(bool(deficits), "no mechanical case-sensitive name deficit to recover")
    artifacts = [
        original.path / "run.json", original.path / "packet.json", original.path / "workflow-config.json",
        original.path / "reference.json", hold,
        *(original.path / f"{stage}{suffix}.json" for stage in (*PREFIX, "adjudication")
          for suffix in ("", "-capture")),
    ]
    return {"version": 1, "kind": ROLE, "oldRun": str(original.path), "qualifyingPrefixes": list(PREFIX),
            "supersedes": {"stage": "adjudication", "reason": "exact case-sensitive target name multiplicity",
                           "receiptSha256": W.file_hash(original.path / "adjudication.json")},
            "originalArtifacts": [run.pin(run.private(p)) for p in artifacts], "deficits": deficits,
            "revisionAdapterSha256": W.file_hash(Path(__file__))}


class RevisionAdopter(core.Adopter):
    # The frozen generic profile binds its original adapter. This additive
    # revision separately binds itself and reauthenticates the original run.
    def output(self, stage, value, previous):
        result = super().output(stage, value, previous)
        if stage == "adjudication":
            run.need(not name_deficits(result["units"], self.name_anchors),
                     "adjudication is missing distinct case-sensitive occurrences for the qualified names")
        if stage == "names":
            require_unique_targets(result["names"])
        return result


class RevisionRun(core.BookRun):
    def __init__(self, directory):
        directory = run.private(directory)
        revision = run.read(directory / "revision.json")
        self.original = core.BookRun(run.private(revision["oldRun"]), adopter=core.Adopter)
        self.original_adjudication = self.original.previous["adjudication"]
        run.need(directory != self.original.path and revision == sealed_inputs(self.original),
                 "immutable accepted prefix or reviewed revision adapter changed")
        self.deficits = revision["deficits"]
        self.namespace = run.host.digest(str(directory).encode("utf-8"))[:8]
        run.need(run.read(directory / "run.json") == self.original.config
                 and run.read(directory / "packet.json") == self.original.packet,
                 "revised working packet/profile must be exact unchanged prefix input")
        super().__init__(directory, adopter=RevisionAdopter)
        run.need(tuple(self.previous)[:len(PREFIX)] == PREFIX, "authenticated Core prefix missing")

    def verify(self, stage):
        if stage not in PREFIX:
            return super().verify(stage)
        # The original constructor authenticated this prefix at its actual,
        # absolute launch path against the existing trusted host.
        for suffix in ("", "-capture"):
            filename = f"{stage}{suffix}.json"
            run.need((self.path / filename).read_bytes() == (self.original.path / filename).read_bytes(),
                     "revised Core prefix artifact changed")
        return None

    def envelope(self, stage, previous):
        result = super().envelope(stage, previous)
        if stage == "adjudication":
            result["revision"] = {"frozenAdjudication": self.original_adjudication, "exactDeficits": self.deficits}
            result["requiredNameLiteralCounts"] = exact_counts(self.adopter.name_anchors)
            result["rules"] += (
                " This is a bounded correction to the supplied authenticated adjudication. Preserve the exact "
                "finding decisions and all unaffected source units verbatim. Fix only the deficit units. For every "
                "reviewed repeated literal, distinct exact case-sensitive occurrences must equal or exceed the "
                "required count. If a leading article's sentence case would change the registered literal, revise "
                "surrounding faithful sentence structure so it remains grammatical; do not omit attribution or "
                "change the substantive meaning. Keep every exact formula and its corresponding occurrence."
            )
        if stage == "names":
            result["rules"] += " Each distinct reviewed name occurrence needs its own distinct exact English target span."
        return result

    def planned(self, stage, attempt, previous):
        path, payload, message, launch, scripts = super().planned(stage, attempt, previous)
        fresh_name = re.sub(r"^tr_", f"tr_r{self.namespace}_", launch["task_name"], count=1)
        return path, payload, message, {**launch, "task_name": fresh_name}, scripts

    def authenticate(self, stage, attempt, operator_turn, previous, worker=None):
        output, receipt, binding = super().authenticate(stage, attempt, operator_turn, previous, worker)
        if stage == "adjudication":
            changed = {row["unitId"] for row in self.deficits}
            original = self.original_adjudication
            run.need(output["decisions"] == original["decisions"], "bounded revision changed a frozen finding decision")
            run.need(all(after == before for after, before in zip(output["units"], original["units"], strict=True)
                         if before["id"] not in changed), "bounded revision changed an unaffected English unit")
        return output, receipt, binding


def prepare(original_path, directory):
    original = core.BookRun(run.private(original_path), adopter=core.Adopter)
    input_binding = sealed_inputs(original)
    directory = run.private(directory)
    run.need(directory != original.path, "preserve the held Core run unchanged")
    directory.mkdir(exist_ok=True)
    claims = core.claim_snapshot(original.profile, directory, "prepare")
    packet = original.packet
    same = W.prepare(run.pinned(original.config["profile"]), run.pinned(original.config["source"]),
                     [row["id"] for row in packet["units"]], packet["issue"], claims, packet["coordinatorSessionId"])
    run.need(same == packet, "live revised attempt differs from the exact authenticated prefix packet")
    for filename in ("run.json", "packet.json", "reference.json", "workflow-config.json",
                     *(f"{stage}{suffix}.json" for stage in PREFIX for suffix in ("", "-capture"))):
        exact_copy(run.private(original.path / filename), run.private(directory / filename))
    run.save(directory / "revision.json", input_binding)
    return RevisionRun(directory).next()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "next", "admit", "submit"))
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--original", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        result = prepare(args.original, args.run)
    else:
        scope = RevisionRun(args.run)
        command = {"next": scope.next, "admit": scope.admit, "submit": lambda: core.submit(scope)}
        result = command[args.action]()
    print(run.host.canonical(result))


if __name__ == "__main__":
    main()
