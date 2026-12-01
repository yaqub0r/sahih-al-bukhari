"""Admit a private exact-use witness and independently review passage alignment."""

import argparse
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
import re
import sys

import translation_book_evidence_v1 as evidence
import translation_run_v1 as run

sys.path.insert(0, str(run.ROOT))
from scripts import reference_comparison_v1 as reference

WORKFLOW = run.workflow
DECISION = run.ROOT / "docs/decisions/private-english-comparison-risk-acceptance.md"
RULE = (
    "Assess only the exact English edition as a private comparison witness for these Arabic units. "
    "Independently align complete witness blocks against source meaning rather than printed numbers. "
    "Each block is an exact slice, located by its ID and code point interval in the supplied artifact. "
    "Review every heading, comment and numbered report occurrence in Arabic order. Name every issue "
    "that limits comparison, including abbreviated chains, omitted authorial material, or altered "
    "coverage. Do not resolve Arabic uncertainties from this reference or author a translation. "
    "If a unit has only partial coverage, include the applicable complete block(s) and explain the "
    "partial gap. Use blockIds: [] only when nothing in the witness corresponds to that unit. "
    "Missing material does not disqualify a usable comparator if the limitation is explicit. "
    "Hold if the exact excerpt or edition cannot support safe matching. "
    "Return {verdict,editionBasis,units:[{unitId,blockIds,basis}],limitations}. "
    "verdict is pass or hold. Justify every mapping or omission briefly; no witness quotation in output."
)



class PageText(HTMLParser):
    BLOCKS = {"p", "div", "li", "tr", "h1", "h2", "h3", "h4", "td"}

    def __init__(self):
        super().__init__()
        self.tokens = []
        self.suppressed = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.suppressed += 1
        if tag in self.BLOCKS | {"br", "hr"}:
            self.tokens.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.suppressed -= 1
        if tag in self.BLOCKS:
            self.tokens.append("\n")

    def handle_data(self, text):
        if not self.suppressed:
            self.tokens.append(text)

    @classmethod
    def render(cls, raw):
        parser = cls()
        parser.feed(raw.decode("utf-8"))
        parser.close()
        return "\n".join(" ".join(line.split()) for line in "".join(parser.tokens).splitlines()
                         if line.strip()) + "\n"


def acquisition(directory, terms_path):
    directory = run.private(directory)
    raw = run.read(directory / "acquisition.json")
    WORKFLOW.closed(raw, ("version", "status", "retrievedAtUtc", "sourcePages", "normalizedPage",
                           "exactSection", "index", "sectionCodePointInterval", "mechanicalTransform",
                           "statusOfMatch", "privateComparisonPolicy"))
    run.need(raw["version"] == 1 and raw["status"] == "candidate-pending-exact-use-qualification",
             "unrecognized witness acquisition")
    for entry in (raw["normalizedPage"], raw["exactSection"], raw["index"]):
        run.pinned({**entry, "path": str(run.ROOT / entry["path"])})
    policy = raw["privateComparisonPolicy"]
    WORKFLOW.verify_file(DECISION, {"bytes": policy["bytes"], "sha256": policy["sha256"]})
    run.need(run.ROOT / policy["path"] == DECISION, "exact private comparison policy required")
    for page in raw["sourcePages"].values():
        path = run.ROOT / page["path"]
        run.pinned({"path": str(path), "bytes": page["bytes"], "sha256": page["sha256"]})
        run.need(page["url"].startswith("https://") and page["resolvedUrl"].startswith("https://"),
                 "HTTPS witness evidence required")
    chapter = raw["sourcePages"]["work"]
    run.need(chapter["status"] == 200, "witness chapter retrieval failed")
    rendered = PageText.render((run.ROOT / chapter["path"]).read_bytes())
    run.need(rendered.encode("utf-8") == (run.ROOT / raw["normalizedPage"]["path"]).read_bytes(),
             "witness normalized text does not derive from exact captured HTML")
    terms = run.read(run.private(terms_path))
    WORKFLOW.closed(terms, ("version", "translator", "edition", "permissionStatus",
                            "explicitRestrictionFound", "licenseGranted", "intendedUse", "pages",
                            "termsReview", "limitations"))
    run.need(type(terms["version"]) is int and terms["version"] == 1
             and terms["permissionStatus"] == "permission unconfirmed; owner accepts risk"
             and terms["explicitRestrictionFound"] is False and terms["licenseGranted"] is False
             and terms["intendedUse"] == "commercial-private-comparison"
             and terms["pages"] == raw["sourcePages"], "exact-use terms evidence is held or changed")
    for field in ("translator", "edition"):
        WORKFLOW.text(terms[field])
    for field in ("termsReview", "limitations"):
        run.need(isinstance(terms[field], list) and bool(terms[field]), "terms evidence required")
        for row in terms[field]:
            WORKFLOW.text(row)
    return raw, terms


def prepared(source_path, witness_directory, terms_path, witness_id):
    source_path = run.private(source_path)
    source = run.read(source_path)
    raw, terms = acquisition(witness_directory, terms_path)
    excerpt = run.ROOT / raw["exactSection"]["path"]
    text = excerpt.read_text(encoding="utf-8")
    full_page = (run.ROOT / raw["normalizedPage"]["path"]).read_text(encoding="utf-8")
    first, last = raw["sectionCodePointInterval"]
    run.need(type(first) is int and type(last) is int and 0 <= first < last <= len(full_page)
             and full_page[first:last] == text, "bounded witness slice became detached")
    index = run.read(run.ROOT / raw["index"]["path"])
    blocks = []
    finish = 0
    for row in index:
        WORKFLOW.closed(row, ("id", "start", "end", "sha256"))
        run.need(type(row["id"]) is str
                 and re.fullmatch(r"title|heading-[IVXLCDM]+|report-[0-9]+", row["id"]),
                 "unsupported reference block identifier")
        run.need(type(row["start"]) is int and type(row["end"]) is int
                 and row["start"] == finish < row["end"] <= len(text), "reference block gap or overlap")
        part = text[row["start"]:row["end"]]
        run.need(evidence.host.digest(part.encode("utf-8")) == row["sha256"], "reference block digest drift")
        blocks.append({**row, "text": part})
        finish = row["end"]
    run.need(finish == len(text) and len({b["id"] for b in blocks}) == len(blocks),
             "unique full reference block inventory required")
    WORKFLOW.identifier(witness_id)
    payload = {
        "units": source["units"], "sourceSha256": WORKFLOW.file_hash(source_path),
        "witnessId": witness_id, "edition": terms["edition"], "translator": terms["translator"],
        "url": raw["sourcePages"]["work"]["resolvedUrl"],
        "witnessSha256": WORKFLOW.file_hash(excerpt), "witnessBlocks": blocks,
        "acquisitionSha256": WORKFLOW.file_hash(run.private(witness_directory) / "acquisition.json"),
        "termsSha256": WORKFLOW.file_hash(terms_path),
        "policyFiles": {path.relative_to(run.ROOT).as_posix(): WORKFLOW.file_hash(path) for path in (
            DECISION, Path(__file__).resolve(), Path(reference.__file__), Path(evidence.__file__),
            Path(run.__file__), Path(evidence.capacity.__file__), Path(evidence.host.__file__),
        )},
        "instructions": RULE,
    }
    return payload, excerpt, raw, terms


def validate_alignment(payload, output):
    WORKFLOW.closed(output, ("verdict", "editionBasis", "units", "limitations"))
    run.need(output["verdict"] == "pass", "reference alignment held")
    WORKFLOW.text(output["editionBasis"])
    run.need(type(output["units"]) is list and all(type(row) is dict for row in output["units"])
             and [r.get("unitId") for r in output["units"]] == [u["id"] for u in payload["units"]],
             "reference alignment must account for exact Arabic scope")
    blocks = {b["id"]: b for b in payload["witnessBlocks"]}
    aligned = {}
    for row in output["units"]:
        WORKFLOW.closed(row, ("unitId", "blockIds", "basis"))
        WORKFLOW.text(row["basis"])
        ids = row["blockIds"]
        run.need(isinstance(ids, list) and len(ids) == len(set(ids))
                 and all(uid in blocks for uid in ids), "unknown or repeated reference block")
        run.need(ids == sorted(ids, key=lambda uid: blocks[uid]["start"]), "reference blocks out of order")
        aligned[row["unitId"]] = ids
    run.need(isinstance(output["limitations"], list) and bool(output["limitations"]), "witness limits not reviewed")
    for item in output["limitations"]:
        WORKFLOW.text(item)
    report_ids = {unit["id"] for unit in payload["units"] if unit["kind"] == "report"}
    run.need(any(aligned.values()) and all(aligned[uid] for uid in report_ids),
             "missing numbered report comparison coverage")
    return aligned


def operate(action, job_path, operator, source, witness_directory, terms, witness_id, output_directory=None):
    payload, excerpt, raw, registry_terms = prepared(source, witness_directory, terms, witness_id)
    document = {"version": 1, "role": "reference-qualification", "operatorSession": operator, "inputs": payload}
    encoded = run.encoded(document)
    sha = evidence.host.digest(encoded)
    job_path = run.private(job_path)
    if action == "prepare":
        evidence.capacity.check_input(encoded)
        job_path.mkdir(exist_ok=True)
        run.save(job_path / "input.json", document)
        return sha
    if action == "plan":
        return evidence.plan(job_path, sha)
    reviewed, proof = evidence.authenticate(job_path, sha)
    aligned = validate_alignment(payload, reviewed)
    out = run.private(output_directory)
    out.mkdir(exist_ok=True)
    registry = {
        "version": 1, "witnessId": witness_id, "translator": registry_terms["translator"],
        "edition": registry_terms["edition"], "url": payload["url"],
        "retrievedDate": datetime.fromisoformat(raw["retrievedAtUtc"]).date().isoformat(),
        "referenceSha256": payload["witnessSha256"], "originalHtmlSha256": raw["sourcePages"]["work"]["sha256"],
        "decisionSha256": WORKFLOW.file_hash(DECISION),
        "permissionStatus": registry_terms["permissionStatus"], "explicitRestrictionFound": False,
        "licenseGranted": False, "privateComparisonAllowed": True, "redistributionAllowed": False,
        "termsReview": registry_terms["termsReview"],
        "limitations": registry_terms["limitations"] + reviewed["limitations"],
    }
    reference.validate_registry(registry, excerpt, DECISION)
    run.save(out / "registry.json", registry)
    compiled = {"version": 1, "witnessId": witness_id, "sourceSha256": payload["sourceSha256"],
                "registry": run.pin(out / "registry.json"), "excerpt": run.pin(excerpt),
                "blocks": payload["witnessBlocks"], "locationsByUnit": aligned,
                "qualification": proof}
    run.save(out / "reference-qualification.json", compiled)
    return run.pin(out / "reference-qualification.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "plan", "admit"))
    parser.add_argument("--operator", required=True)
    parser.add_argument("--witness-id", required=True)
    for name in ("job", "source", "witness", "terms"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    print(evidence.host.canonical(operate(args.action, args.job, args.operator, args.source,
                                          args.witness, args.terms, args.witness_id, args.out)))


if __name__ == "__main__":
    main()
