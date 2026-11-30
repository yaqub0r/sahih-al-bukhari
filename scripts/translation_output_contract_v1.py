"""Expose the output constraints of the pinned bounded translation validator."""

import translation_run_v1 as run


FORMULAS = (
    "Return one units row per input unit in the same order. For each unit find its matching "
    "formulaLiterals row by unitId. In formulaTargets, return one selector per string in that "
    "row's literals array in the same order. Return [] if that array is empty. Resolved selections "
    "must be nonoverlapping in that order and preserve the exact literal."
)
FINDINGS = (
    "Use a unique finding ID matching [a-z0-9][a-z0-9._-]{2,100}, a category from "
    "findingCategories, an input unitId, a nonempty detail, and a positive span within that unit."
)
DECISIONS = (
    "Return one decision per prior finding in critique then comparison order, preserving each "
    "list's order and exact IDs. Use [] when there are no findings. Every decision basis is nonempty."
)
STAGE_RULES = {
    "blind": FORMULAS,
    "critique": (
        "Use checkedUnitIds in exact input order and repeat the supplied checks in order. "
        "Use findings: [] if none. Prefix finding IDs with critique-. " + FINDINGS
    ),
    "comparison": (
        "Return only coverage and findings. Use findingCategories for finding.category and the "
        "specified coverage statuses for coverage.status. " + FINDINGS + " Cover every code point of "
        "each unit by a positive contiguous partition starting at 0. A coverage row only cites that "
        "unit's finding IDs. Every finding must be cited by coverage. Difference and reference-omits "
        "rows require at least one finding. For reference-omits use a null referenceLocation. "
        "Other rows require a nonempty referenceLocation."
    ),
    "witness": (
        DECISIONS + " Always include notRequiredReason. Use a nonempty explanation when decisions is "
        "empty. Null is suitable otherwise. List only registered witnessIds. Their order and IDs must "
        "exactly match evidence rows. Every evidence.query is nonempty."
    ),
    "adjudication": FORMULAS + " " + DECISIONS,
    "names": (
        "Use checkedUnitIds in exact input order. For each name use a positive Arabic span in its "
        "unit and an exact registered nameId, Arabic form and English rendering. targetOccurrence "
        "selects that exact rendering in the same adjudicated unit. Do not also return targetStart "
        "or targetEnd when using targetOccurrence."
    ),
    "audit": (
        "Use checkedUnitIds in exact input order and repeat the supplied audit checks in order. "
        "Only the prior unresolved adjudication findings may appear in unresolved, in the same "
        "order and with their exact IDs and unit IDs. Provide a nonempty independently written "
        "publicSummary and humanOnly:true for every included row. Use [] if none. An actionable "
        "defect makes publicEligible false."
    ),
}


def contract(stage):
    result = {
        "maxOutputBytes": run.MAX_OUTPUT,
        "format": "Use exactly the specified keys and JSON arrays for lists. Required text is nonempty. "
                  "The output and its canonical UTF-8 JSON must fit maxOutputBytes.",
        "rules": STAGE_RULES[stage],
    }
    if stage in ("critique", "comparison"):
        result["findingCategories"] = list(run.workflow.CHECKS)
    return result
