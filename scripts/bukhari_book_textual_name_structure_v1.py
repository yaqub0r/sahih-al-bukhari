"""Preserve uncertainty when a printed narrator has only a scoped textual identity."""

import translation_run_v1 as run

CATEGORY = "qualified-textual-narrator-id-v1"
RULE = (
    "A reviewed scoped ledger ID can identify the exact printed actor occurrence even when the actor's "
    "expanded historical identity remains uncertain. If an extracted narrator node uses a reviewed "
    "name span, bind its exact qualified ledger ID. The node status resolved signifies this textual ID "
    "binding alone. Explain in the node note that the fuller identity remains unknown. Require an uncertain "
    "path, report and unit, and an independently written human-only disclosure. Preserve the printed "
    "name, all actual graph edges and any attested transmission uncertainty. This rule does not make a "
    "person a transmitter merely because their name appears, and does not authorize an expanded identity."
)


def validate(auxiliary, notes, coverage, graph):
    for item in auxiliary["items"]:
        if item["category"] != CATEGORY:
            continue
        uid = item["unitId"]
        relevant = [note for note in notes if note["unitId"] == uid and note["classification"] == "textual-uncertainty"]
        run.need(len(relevant) == 1, "a scoped textual narrator needs its own exact uncertainty note")
        note = relevant[0]
        span = note["start"], note["end"]
        names = [row["nameId"] for row in coverage["alignmentMentions"] if row["unitId"] == uid
                 and (row["start"], row["end"]) == span]
        run.need(len(names) == 1, "a scoped textual narrator needs an independently reviewed exact ledger binding")
        unit = next(u for u in graph["units"] if u["id"] == uid)
        nodes = [node for node in unit["nodes"] if node["kind"] == "narrator" and (node["start"], node["end"]) == span]
        run.need(len(nodes) == 1 and nodes[0]["nameId"] == names[0] and nodes[0]["status"] == "resolved",
                 "scoped textual narrator must bind the exact local ledger ID")
        run.workflow.text(nodes[0]["note"])
        paths = [path for path in unit["paths"] if nodes[0]["id"] in path["nodeIds"]]
        path_ids = {path["id"] for path in paths}
        reports = [report for report in unit["reports"] if path_ids.intersection(report["pathIds"])]
        run.need(unit["status"] == "uncertain" and paths and reports
                 and all(row["status"] == "uncertain" for row in paths + reports),
                 "scoped textual identity must preserve path, report and unit uncertainty")
