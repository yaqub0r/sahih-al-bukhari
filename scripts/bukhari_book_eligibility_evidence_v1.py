"""Keep structured eligibility evidence in the captured audit and adopt the v1 result."""

import argparse
from pathlib import Path

import bukhari_book_core_revision_v1 as recovery
import bukhari_book_core_strict_v1 as strict
import bukhari_book_core_v1 as core
import translation_run_v1 as run

W = run.workflow
MARKER = "eligibility-evidence-policy.json"
STATUSES = ("pass", "human-only", "actionable")
REASONS = (
    "The prior audit output rule describes the contents of core. Return a closed outer object with "
    "keys core, reasons, actionable and the exact legacy audit fields inside core. For each check return "
    "one ordered reasons row {checkId,status,reason}; status is pass, human-only, or actionable. "
    "A faithful translation can pass eligibility when a genuine source uncertainty is retained "
    "and disclosed. An actionable error concerns the translation or evidence it needs. "
    "Set core.publicEligible to false only with at least one actionable finding. Return one or "
    "more actionable rows {id,checkId,unitId,start,end,literal,detail} for every actionable check. "
    "Identify the exact Arabic span with zero-based code point offsets, the matching literal and "
    "a source-grounded explanation of the change or missing evidence. Use the affected source "
    "span even when the defect is in a public field; do not invent a source span. No comparison "
    "wording or private process belongs in a public uncertainty summary. A passing audit has "
    "actionable: []. All reasons and details are nonempty. Never claim a pass to avoid recording "
    "an actionable finding."
)


def validate_findings(reasons, findings, units):
    run.need(type(reasons) is list and type(findings) is list, "ordered eligibility evidence lists required")
    actionable_checks = set()
    for reason in reasons:
        W.closed(reason, ("checkId", "status", "reason"))
        run.need(reason["status"] in STATUSES, "invalid eligibility check status")
        W.text(reason["reason"])
        if reason["status"] == "actionable":
            actionable_checks.add(reason["checkId"])
    run.need([row["checkId"] for row in reasons] == list(W.AUDIT_CHECKS),
             "each eligibility check needs one reason in exact order")
    source = {row["id"]: row["arabic"] for row in units}
    seen = set()
    covered = set()
    for finding in findings:
        W.closed(finding, ("id", "checkId", "unitId", "start", "end", "literal", "detail"))
        W.identifier(finding["id"])
        W.text(finding["detail"])
        text = source.get(finding["unitId"])
        start, end = finding["start"], finding["end"]
        run.need(finding["id"] not in seen and finding["checkId"] in actionable_checks
                 and text is not None and type(start) is int and type(end) is int
                 and 0 <= start < end <= len(text) and finding["literal"] == text[start:end],
                 "eligibility finding needs distinct exact source and actionable check")
        seen.add(finding["id"])
        covered.add(finding["checkId"])
    run.need(covered == actionable_checks, "each actionable eligibility check needs a finding")
    return findings


def legacy_audit(value, units):
    W.closed(value, ("core", "reasons", "actionable"))
    result = value["core"]
    W.closed(result, ("checkedUnitIds", "checks", "publicEligible", "unresolved"))
    run.need(result["checkedUnitIds"] == [row["id"] for row in units]
             and result["checks"] == list(W.AUDIT_CHECKS)
             and type(result["publicEligible"]) is bool and type(result["unresolved"]) is list,
             "exact legacy audit inventory required")
    findings = validate_findings(value["reasons"], value["actionable"], units)
    run.need(result["publicEligible"] is (not findings), "eligibility decision contradicts actionable evidence")
    return result


def audit_envelope(envelope):
    prior = envelope["outputContract"]
    return {
        **envelope,
        "outputContract": {
            "rootKeys": ["core", "reasons", "actionable"],
            "core": prior,
            "reasonKeys": ["checkId", "status", "reason"],
            "orderedReasonIds": list(W.AUDIT_CHECKS),
            "reasonStatuses": list(STATUSES),
            "actionableKeys": ["id", "checkId", "unitId", "start", "end", "literal", "detail"],
        },
        "rules": envelope["rules"] + " " + REASONS,
    }


class EligibilityAdopter(recovery.RevisionAdopter):
    def output(self, stage, value, previous):
        if stage == "audit":
            value = legacy_audit(value, self.packet["units"])
        return super().output(stage, value, previous)


def pinned_policy(ready):
    return {
        "version": 1,
        "kind": "private-core-eligibility-evidence-v1",
        "ready": run.pin(ready),
        "adapterSha256": W.file_hash(Path(__file__)),
        "strictPolicy": strict.pinned_policy(ready),
    }


class EligibilityRun(strict.StrictRun):
    def __init__(self, directory):
        directory = run.private(directory)
        policy = run.read(directory / MARKER)
        ready = run.pinned(policy["ready"])
        run.need(policy == pinned_policy(ready)
                 and run.read(directory / "exact-name-policy.json") == policy["strictPolicy"]
                 and run.read(ready)["profile"] == run.read(directory / "run.json")["profile"],
                 "reviewed eligibility evidence policy drift")
        core.BookRun.__init__(self, directory, adopter=EligibilityAdopter)

    def envelope(self, stage, previous):
        envelope = super().envelope(stage, previous)
        return audit_envelope(envelope) if stage == "audit" else envelope


def prepare(directory, ready, issue, operator):
    ready, directory = run.private(ready), run.private(directory)
    unchanged_blind = strict.prepare(directory, ready, issue, operator)
    run.save(directory / MARKER, pinned_policy(ready))
    dispatched = EligibilityRun(directory).next()
    run.need(dispatched == unchanged_blind, "eligibility evidence changed the blind launch")
    return dispatched


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "next", "admit", "submit"))
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--ready", type=Path)
    parser.add_argument("--issue", type=int)
    parser.add_argument("--operator")
    args = parser.parse_args()
    if args.action == "prepare":
        result = prepare(args.run, args.ready, args.issue, args.operator)
    else:
        scope = EligibilityRun(args.run)
        command = {"next": scope.next, "admit": scope.admit, "submit": lambda: core.submit(scope)}
        result = command[args.action]()
    print(run.host.canonical(result))


if __name__ == "__main__":
    main()
