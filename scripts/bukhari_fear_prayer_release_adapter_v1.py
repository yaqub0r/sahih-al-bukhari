"""Validate the exact cumulative public-working successor through The Fear Prayer."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import bukhari_friday_release_adapter_v1 as friday
from scripts import bukhari_release_adapter_v2 as full_source
from scripts import hadith_integrity, hadith_supplements_v1
from scripts import release_distribution as d
from scripts.bukhari_isnad_adapter_v2 import validate_records as validate_isnads
from scripts.hadith_structure import closed, require

ROOT = Path(__file__).resolve().parents[1]
FULL = "release/collection-source-admission.json"
PREVIOUS = "release/proposals/bukhari-through-friday-working-3.json"
REGISTRY = "release/fear-prayer-projections-v1.json"
CONFIG = "release/distribution-fear-prayer-v1.config.json"
RELEASE = "bukhari-through-fear-prayer-working-4"
RIGHTS = "bukhari-through-fear-prayer-working-4-owner-authorized"
TITLE = "Sahih al-Bukhari through The Fear Prayer (human-unreviewed working release)"
TOTAL = 1595
PREDECESSOR_TOTAL = 1579
NUMBERED_REPORT_OCCURRENCES = 906
THROUGH = 18
ARABIC_BASIS = (
    "The underlying classical Arabic is the distribution subject. The owner authorized the "
    "cumulative text-only prefix through source division 18 under the disclosed and accepted "
    "editorial and database risks. Modern apparatus is excluded. Retained source-boundary "
    "uncertainties remain explicit. No OpenITI commercial grant is claimed."
)


def policy():
    full = d.read(ROOT / FULL)
    records = full["sourceUnits"][:TOTAL]
    divisions = full["sourceDivisions"][:THROUGH]
    require(len(records) == TOTAL and [r["number"] for r in divisions] == list(range(1, THROUGH + 1))
            and divisions[-1] == {"number": THROUGH, "startOrdinal": PREDECESSOR_TOTAL + 1, "endOrdinal": TOTAL}
            and full["sourceDivisions"][THROUGH]["startOrdinal"] == TOTAL + 1,
            "exact frozen complete division 18 required")
    count = sum(u["printedHadithNumber"] is not None for u in records)
    require(count == NUMBERED_REPORT_OCCURRENCES, "frozen numbered occurrence count drift")
    previous = d.read(ROOT / PREVIOUS)
    friday.validate_records(previous["records"], previous)
    require(len(previous["records"]) == PREDECESSOR_TOTAL, "exact published Friday predecessor required")
    return full, records, divisions, previous


def scope_for(units):
    return {
        "description": "Partial working release through source division 18, The Fear Prayer. Later divisions are excluded.",
        "completeWork": False,
        "includedUnitIds": [unit["sourceUnitId"] for unit in units],
        "numberedReportCount": NUMBERED_REPORT_OCCURRENCES,
    }


def validate_candidate(records, proposal):
    full, source_units, divisions, previous = policy()
    require(proposal["releaseId"] == RELEASE and proposal["previousReleaseId"] == previous["releaseId"],
            "successor/predecessor identity mismatch")
    require(proposal["title"] == TITLE and proposal["scope"] == scope_for(source_units), "exact cumulative working scope required")
    authority = proposal["sourceAuthority"]
    require(authority["id"] == full["sourceAuthorityId"]
            and authority["artifactSha256"] == full["sourceArtifactSha256"]
            and authority["revision"] == full["sourceRevision"], "frozen source identity mismatch")
    rights = proposal["rights"]
    require(rights["status"] == "approved" and rights["decisionId"] == RIGHTS
            and rights["originalContentLicense"] == "CC-BY-4.0"
            and rights["arabicBasis"] == ARABIC_BASIS, "exact released-scope rights required")
    full_source.validate_divisions(records, divisions, TOTAL)
    full_source.validate_source_binding(records, {"sourceUnits": source_units, "previousRecordDigests": []})
    require(records[:PREDECESSOR_TOTAL] == previous["records"], "previous public record changed")
    stripped = [{key: value for key, value in record.items() if key != "contextualIsnad"} for record in records]
    validate_isnads(stripped, {**proposal, "records": stripped})
    hadith_integrity.validate_public_records(stripped)
    hadith_supplements_v1.validate_contextual_isnads(records)


def registration(proposal):
    return {"releaseId": RELEASE, "proposalSha256": d.digest(proposal),
            "frozenSourcePolicySha256": d.sha((ROOT / FULL).read_bytes()),
            "priorReleaseProposalSha256": d.digest(d.read(ROOT / PREVIOUS)),
            "recordCount": TOTAL, "throughSourceDivision": THROUGH}


def validate_records(records, proposal):
    validate_candidate(records, proposal)
    registry = d.read(ROOT / REGISTRY)
    closed(registry, "version entries")
    require(type(registry["version"]) is int and registry["version"] == 1
            and registry["entries"] == [registration(proposal)],
            "exact independently reviewed registered successor proposal required")
