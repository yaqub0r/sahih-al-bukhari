"""Admit an exact cumulative bilingual projection without a graph companion."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import bukhari_release_adapter_v2 as source_checks
from scripts import release_distribution as d

ROOT = Path(__file__).resolve().parents[1]
CONFIG = "release/distribution-translation-v1.config.json"
POLICY = "release/translation-prefixes-v1.json"
SOURCE = "release/collection-source-admission.json"
RECORD_FIELDS = (
    "sourceUnitId", "sourceOrdinal", "bookSection", "kind", "printedHadithNumber",
    "arabic", "arabicSha256", "english", "machineState", "humanReview",
)


def projected_record(record):
    return {
        **{key: record[key] for key in RECORD_FIELDS},
        "uncertainties": [
            {"category": item["category"], "summary": item["summary"]}
            for item in record["uncertainties"]
        ],
    }


def source_scope(release_id):
    registry = d.read(ROOT / POLICY)
    d.closed(registry, "version scopes admitted", "translation prefix policy")
    d.require(type(registry["version"]) is int and registry["version"] == 1,
              "unsupported translation prefix policy")
    d.require(release_id in registry["scopes"], "translation release scope not registered")
    scope = registry["scopes"][release_id]
    common = "title scopeDescription throughDivision predecessorReleaseId predecessorRecordsSha256 numberedReportCount"
    standalone = "standaloneManifestSha256" in scope
    if standalone:
        d.closed(scope, common + " fromDivision standaloneManifestSha256 standaloneTemplateRevision",
                 "standalone translation scope")
        d.hexsha(scope["standaloneTemplateRevision"], 40)
    else:
        d.closed(scope, common + " minimumReferenceLanguages requiredReuseSha256 "
                 "draftOrigin draftArtifactSha256 qualifiedWitnesses", "translation scope")
        d.require(type(scope["minimumReferenceLanguages"]) is int and scope["minimumReferenceLanguages"] >= 2,
                  "multilingual review requires at least two witness languages")
        if scope["requiredReuseSha256"] is not None:
            d.hexsha(scope["requiredReuseSha256"])
        d.require(scope["draftOrigin"] in ("imported", "authored"), "invalid registered draft origin")
        if scope["draftArtifactSha256"] is not None:
            d.hexsha(scope["draftArtifactSha256"])
    full = d.read(ROOT / SOURCE)
    through = scope["throughDivision"]
    d.require(type(through) is int and 1 < through <= len(full["sourceDivisions"]),
              "invalid source division")
    start = scope["fromDivision"] if standalone else through
    d.require(type(start) is int and 1 < start <= through, "invalid starting source division")
    if standalone:
        manifests = scope["standaloneManifestSha256"]
        d.require(isinstance(manifests, dict) and set(manifests) == {str(i) for i in range(start, through + 1)},
                  "each new source division requires a registered standalone manifest")
        for digest in manifests.values():
            d.hexsha(digest)
    divisions = full["sourceDivisions"][:through]
    d.require([division["number"] for division in divisions] == list(range(1, through + 1)),
              "incomplete source division prefix")
    previous_id = scope["predecessorReleaseId"]
    predecessor_path = d.contained(ROOT, "release/proposals/" + previous_id + ".json")
    predecessor = d.read(predecessor_path)
    previous = predecessor["records"]
    d.require(predecessor["releaseId"] == previous_id, "predecessor release identity mismatch")
    d.require(d.sha(b"".join(d.canonical(row) + b"\n" for row in previous))
              == scope["predecessorRecordsSha256"], "immutable published predecessor digest mismatch")
    total = divisions[-1]["endOrdinal"]
    d.require(len(previous) == divisions[start - 1]["startOrdinal"] - 1 and total > len(previous),
              "exact predecessor across the registered complete division boundary required")
    units = full["sourceUnits"][:total]
    d.require(sum(unit["printedHadithNumber"] is not None for unit in units) == scope["numberedReportCount"],
              "frozen numbered report count differs from registered scope")
    return full, scope, units, divisions, predecessor, registry["admitted"]


def proposal_scope(scope, units, complete_work):
    return {
        "description": scope["scopeDescription"],
        "includedUnitIds": [unit["sourceUnitId"] for unit in units],
        "numberedReportCount": scope["numberedReportCount"],
        "completeWork": complete_work,
    }


def validate_candidate(records, proposal):
    full, scope, units, divisions, predecessor, _ = source_scope(proposal["releaseId"])
    complete = len(units) == full["totalUnits"]
    d.require(proposal["title"] == scope["title"]
              and proposal["previousReleaseId"] == predecessor["releaseId"]
              and proposal["scope"] == proposal_scope(scope, units, complete),
              "exact cumulative scope and predecessor required")
    authority = proposal["sourceAuthority"]
    d.require(authority["id"] == full["sourceAuthorityId"]
              and authority["revision"] == full["sourceRevision"]
              and authority["artifactSha256"] == full["sourceArtifactSha256"],
              "frozen source authority identity mismatch")
    source_checks.validate_divisions(records, divisions, len(units))
    source_checks.validate_source_binding(records, {"sourceUnits": units, "previousRecordDigests": []})
    prior_projection = [projected_record(row) for row in predecessor["records"]]
    d.require(records[:len(prior_projection)] == prior_projection,
              "predecessor bilingual projection changed")
    for row in records:
        d.text(row["english"])
        for uncertainty in row["uncertainties"]:
            d.text(uncertainty["summary"])


def validate_records(records, proposal):
    validate_candidate(records, proposal)
    if proposal["rights"]["status"] == "approved":
        _, _, _, _, _, admitted = source_scope(proposal["releaseId"])
        d.require(proposal["releaseId"] in admitted, "reviewed translation projection not registered")
        entry = admitted[proposal["releaseId"]]
        d.closed(entry, "proposalSha256 privateEvidenceSha256", "reviewed translation projection")
        d.hexsha(entry["privateEvidenceSha256"])
        d.require(entry["proposalSha256"] == d.digest(proposal), "reviewed translation proposal drift")
        d.require(proposal["rights"]["originalContentLicense"] == "CC-BY-4.0",
                  "translation projection content license must match owner decision")
