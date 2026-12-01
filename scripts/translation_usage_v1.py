"""Group a measured translation run by unique session ownership and retry status."""

import argparse
from collections import defaultdict
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import prepare_bukhari_translation_v1 as private
from scripts import release_distribution as d

PHASES = {
    "translation", "draft_alignment", "source_preparation", "reference_preparation",
    "arabic_review", "targeted_correction", "correction_verification", "engineering",
    "testing", "coordination", "packaging", "mixed",
}
FIELDS = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens", "responses")


def totals(rows):
    observed = [row["tokens"] for row in rows if row["tokens"] is not None]
    return {
        "sessions": len(rows),
        "knownSessions": len(observed),
        "completeSessions": sum(row["coverageComplete"] for row in rows),
        "knownTokens": {field: sum(item[field] for item in observed)
                        for field in (*FIELDS, "uncached_input_tokens")},
    }


def summarize(snapshot, ledger):
    d.closed(ledger, "version sessions", "usage ledger")
    d.require(type(ledger["version"]) is int and ledger["version"] == 1, "invalid usage ledger version")
    assignment = {}
    for entry in ledger["sessions"]:
        d.closed(entry, "sessionId phase attempt", "usage assignment")
        session, phase, attempt = entry["sessionId"], entry["phase"], entry["attempt"]
        d.text(session)
        d.require(session not in assignment, "session has multiple usage assignments")
        d.require(phase in PHASES or re.fullmatch(r"reference_review:[a-z]{2,3}", phase),
                  "unknown usage phase")
        d.require(attempt in ("initial", "retry", "mixed"), "unknown attempt designation")
        assignment[session] = entry

    rows = []
    seen = set()
    for task in snapshot["tasks"]:
        session = task["id"]
        d.require(session not in seen, "duplicate observed session usage")
        seen.add(session)
        models = task["models"]
        phase = "unclassified"
        attempt = "unknown"
        if models and all(model["model"] == "codex-auto-review" for model in models):
            d.require(session not in assignment, "automatic reviewer cannot be assigned a production phase")
            phase = "automatic_review"
        elif session in assignment:
            phase = assignment[session]["phase"]
            attempt = assignment[session]["attempt"]
        raw = task["tokens"]
        tokens = None
        if raw is not None:
            tokens = {field: raw[field] for field in FIELDS}
            d.require(all(type(value) is int and value >= 0 for value in tokens.values()),
                      "invalid observed token count")
            uncached = tokens["input_tokens"] - tokens["cached_input_tokens"]
            d.require(uncached >= 0 and tokens["reasoning_output_tokens"] <= tokens["output_tokens"],
                      "telemetry token subset exceeds reported total")
            tokens["uncached_input_tokens"] = uncached
        complete = task["coverage_complete"]
        d.require(type(complete) is bool and (not complete or tokens is not None), "invalid usage coverage")
        rows.append({"sessionId": session, "phase": phase, "attempt": attempt,
                     "tokens": tokens, "coverageComplete": complete})

    phases = defaultdict(list)
    attempts = defaultdict(list)
    families = defaultdict(list)
    for row in rows:
        phase = row["phase"]
        phases[phase].append(row)
        attempts[row["attempt"]].append(row)
        family = ("translation" if phase in ("translation", "targeted_correction")
                  else "unclassified" if phase in ("mixed", "unclassified")
                  else "automatic_review" if phase == "automatic_review"
                  else "overhead")
        families[family].append(row)
    return {
        "version": 1,
        "since": snapshot["since"],
        "asOf": snapshot["updated_at"],
        "total": totals(rows),
        "byPhase": {phase: totals(group) for phase, group in sorted(phases.items())},
        "byFunction": {family: totals(group) for family, group in sorted(families.items())},
        "byAttempt": {attempt: totals(group) for attempt, group in sorted(attempts.items())},
        "sessions": rows,
        "missingObservedSessions": sorted(assignment.keys() - seen),
        "warnings": snapshot.get("warnings", []),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    snapshot = d.read(private.private_path(args.snapshot))
    ledger = d.read(private.private_path(args.ledger))
    private.write_new(args.out, summarize(snapshot, ledger))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print("translation usage accounting failed: " + str(exc), file=sys.stderr)
        sys.exit(1)
