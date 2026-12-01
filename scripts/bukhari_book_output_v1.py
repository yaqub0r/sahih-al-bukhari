"""Expose the closed core and H2 wire shapes before workers spend a turn."""

import translation_output_contract_v1 as generic
import translation_run_v1 as run

UNIT_ROW = ("id", "english", "formulaTargets")
FINDING_ROW = ("id", "unitId", "category", "detail", "start", "end")
CORE = {
    "blind": {
        "rootKeys": ("units",), "rowKeys": {"units": UNIT_ROW, "formulaTargets": ("occurrence",)},
        "exact": "Return one row per source unit and one exact literal selector per formula. English is nonempty.",
    },
    "critique": {
        "rootKeys": ("checkedUnitIds", "checks", "findings"), "rowKeys": {"findings": FINDING_ROW},
        "exact": "Copy the check order. Use one row per exact independently grounded issue or findings: [].",
    },
    "comparison": {
        "rootKeys": ("coverage", "findings"),
        "rowKeys": {"coverage": ("unitId", "start", "end", "referenceLocation", "status", "findingIds"),
                    "findings": FINDING_ROW},
        "enums": {"coverage.status": ("equivalent", "difference", "reference-omits")},
        "exact": ("Coverage partitions every source range. Use null location only for omission. Other locations are exact "
                  "block IDs from the unit's qualified list. findingIds is a JSON array, empty only where applicable."),
    },
    "witness": {
        "rootKeys": ("decisions", "notRequiredReason"),
        "rowKeys": {"decisions": ("findingId", "status", "basis", "witnessIds", "evidence"),
                    "evidence": ("witnessId", "status", "query", "location", "sha256")},
        "enums": {"decision.status": ("resolved", "unresolved", "unavailable"), "citation.status": ("retrieved",)},
        "exact": ("Use no more than one supplied exact location and hash per decision. witnessIds and evidence are "
                  "parallel arrays. Use both [] when independent Arabic suffices or no qualifying block exists. A resolved "
                  "reference omission with supplied block requires its exact citation. Use a nonempty notRequiredReason "
                  "if decisions is [], otherwise null."),
    },
    "adjudication": {
        "rootKeys": ("units", "decisions"),
        "rowKeys": {"units": UNIT_ROW, "formulaTargets": ("occurrence",),
                    "decisions": ("findingId", "disposition", "basis")},
        "enums": {"decision.disposition": ("corrected", "retained", "unresolved")},
        "exact": ("Repeat reviewed English name literals case-sensitively within each corresponding unit, preserve "
                  "frozen carry and all formula selectors, and leave authentic designated source uncertainty unresolved."),
    },
    "names": {
        "rootKeys": ("checkedUnitIds", "names"),
        "rowKeys": {"names": ("nameId", "unitId", "start", "end", "targetOccurrence", "english")},
        "exact": ("Return each reviewed name anchor once with exact Arabic offsets, exact stable ID and exact English. "
                  "Select a positive one-based literal targetOccurrence. Do not return targetStart/targetEnd with it. "
                  "Use names: [] only when there are no reviewed alignments."),
    },
    "audit": {
        "rootKeys": ("checkedUnitIds", "checks", "publicEligible", "unresolved"),
        "rowKeys": {"unresolved": ("findingId", "unitId", "publicSummary", "humanOnly")},
        "enums": {"publicEligible": (True, False), "unresolved.humanOnly": (True,)},
        "exact": ("Copy checked unit and check orders exactly. Each unresolved row matches an unresolved adjudication "
                  "decision and its source unit in exact decision order. Use unresolved: [] when none. The publicSummary "
                  "is independently written and nonempty. An agent-actionable or unsafe finding requires publicEligible:false."),
    },
}
EXTRACTION = {
    "rootKeys": ("verdict", "basis", "units"),
    "unitKeys": ("id", "segments", "nodes", "edges", "paths", "reports", "status", "note"),
    "optionalUnitKeys": ("reciprocalCommunications",),
    "enums": {
        "verdict": ("pass", "hold"), "unit.status": ("complete", "uncertain"),
        "report.status": ("complete", "uncertain"), "path.status": ("complete", "uncertain"),
        "segment.kind": ("isnad", "matn", "comment", "heading", "uncertain"),
        "node.kind": ("compiler", "narrator", "gap"),
        "node.status": ("resolved", "unresolved", "implicit"),
        "edge.mode": ("explicit", "implicit", "suspended", "uncertain"),
        "path.kind": ("primary", "parallel", "embedded", "commentary", "heading"),
    },
    "arrays": ("segments", "nodes", "edges", "paths", "reports", "reciprocalCommunications",
               "nodeIds", "edgeIds", "pathIds"),
    "emptyArrays": ("segments and each path's nodeIds must be nonempty. A numbered report unit always has reports. "
                    "A pure heading or comment can use empty nodes/edges/paths/reports. A one-node path has edgeIds: []. "
                    "A genuinely missing chain can have pathIds: [] if the report is uncertain. Omit absent reciprocity."),
    "orderedOrExact": (
        "Return owned units exactly in supplied order. Use column order for every table row. Nonempty IDs are unique "
        "within each kind and unit. Explanatory basis and notes are nonempty. Each bound span has integer start and end "
        "with start < end in the exact unit. Use null for both endpoints only where permitted. Graph references use exact "
        "IDs. Segment coverage is continuous through the final code point, and reports are nonoverlapping and ordered."
    ),
    "additionalRejections": (
        "No duplicate physical narrator occurrence or duplicate phrase with the same physical endpoints and mode. "
        "Do not split a word or combining character at a report boundary. Do not place a transmission phrase wholly "
        "inside a protected formula. Do not alter inherited structure. Match each resolved narrator to an approved exact "
        "source form and ID. No dangling or unused edges, nodes or paths. Respect the reciprocal pair constraints."
    ),
}
AUDIT = {
    "rootKeys": ("verdict", "checkedUnitIds", "checks", "findings", "limits"),
    "findingKeys": ("id", "unitId", "reportId", "status", "detail"),
    "enums": {"verdict": ("pass", "hold"), "passingFinding.status": ("resolved", "human-only")},
    "exact": ("All inventories are JSON arrays. Copy checked unit IDs and the nine check IDs in exact order. "
              "Finding IDs are unique and nonempty, with exact unit ID and report ID if report-specific, otherwise null. "
              "A qualified uncertain report needs a human-only finding, as does each uncertain unit with no uncertain "
              "report. Use findings: [] only if all required uncertainty coverage is empty. Limits must be a nonempty "
              "array that includes the required exact limit. Each detail is specific and nonempty."),
}


def core_contract(stage, packet, previous):
    result = generic.contract(stage) | CORE[stage]
    result["sourceUnitIds"] = [row["id"] for row in packet["units"]]
    if stage in ("witness", "adjudication"):
        result["orderedFindingIds"] = [row["id"] for row in run.workflow.all_findings(previous)]
    if stage == "audit":
        result["orderedUnresolvedFindingIds"] = [
            row["findingId"] for row in previous["adjudication"]["decisions"] if row["disposition"] == "unresolved"
        ]
    return result


def audit_contract(graph, checks, required_limit):
    targets = []
    for unit in graph["units"]:
        reports = [row["id"] for row in unit["reports"] if row["status"] == "uncertain"]
        targets.extend({"unitId": unit["id"], "reportId": rid} for rid in reports)
        if unit["status"] == "uncertain" and not reports:
            targets.append({"unitId": unit["id"], "reportId": None})
    return AUDIT | {"checkedUnitIds": [unit["id"] for unit in graph["units"]],
                    "checks": checks, "requiredUncertainty": targets, "requiredLimit": required_limit}
