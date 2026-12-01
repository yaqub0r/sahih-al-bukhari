"""Assemble a closed private Fear Prayer candidate from exact admitted cohorts."""

import argparse
from pathlib import Path
import sys
from types import SimpleNamespace

import bukhari_book_bilingual_revision_v1 as bilingual
import bukhari_book_citation_graph_revision_v1 as citation
import bukhari_book_composed_revision_v1 as composition
import bukhari_book_core_v1 as core
import bukhari_book_eligibility_evidence_v1 as eligibility
import bukhari_book_eligibility_recovery_v1 as eligible_recovery
import bukhari_book_future_core_v1 as future
import bukhari_book_terminal_retry_v1 as handshake
import bukhari_book_core_revision_v1 as recovery
import bukhari_book_core_strict_v1 as strict
import bukhari_book_mixed_revision_v1 as mixed
import bukhari_book_production_v1 as production
import bukhari_book_structure_v1 as structure
import translation_run_v1 as run

sys.path.insert(0, str(run.ROOT))
from scripts import bukhari_fear_prayer_release_adapter_v1 as adapter
from scripts import collection_release as collector
from scripts.friday_public_projection_v1 import project as project_verified_h2
from scripts import release_distribution as distribution

W = run.workflow


def verify_cohort(spec, ordinals, printed, registered_sessions):
    keys = ("configuration", "readiness", "run", "auditInput")
    revision_key = next((key for key in ("compositionConfiguration", "mixedConfiguration", "eligibilityConfiguration") if key in spec), None)
    if revision_key:
        keys += (revision_key,)
    if "structureRevision" in spec:
        keys += ("structureRevision",)
    W.closed(spec, keys)
    config = run.pinned(spec["configuration"])
    ready = run.pinned(spec["readiness"])
    future_method = (ready.parent / future.BINDING).is_file()
    base_ready = future.verified(ready) if future_method else ready
    bound = run.read(base_ready.parent / "qualification-binding.json")
    run.need(bound["configuration"] == run.pin(config), "collector used a different exact qualification configuration")
    if not future_method:
        run.need(production.bind_profile(config, base_ready.parent) == run.pin(base_ready),
                 "source, name, witness or extraction qualification drift")
    context = run.pinned(bound["context"])
    directory = run.private(spec["run"])
    ready_doc = run.read(ready)
    if revision_key:
        consumer = {"compositionConfiguration": composition, "mixedConfiguration": mixed,
                    "eligibilityConfiguration": eligible_recovery}[revision_key]
        accepted = consumer.candidate(run.pinned(spec[revision_key]), directory, live=False)
        current = run.read(run.pinned(accepted))
        frozen_profile = W.load_profile(run.pinned(ready_doc["profile"]))
        run.need(current["qualification"]["frozenCoreProfileSha256"] == W.digest(frozen_profile)
                 and current["sourceSha256"] == bound["source"]["sha256"], "composite revision source or profile differs")
        core_worker_ids = current["qualification"]["semanticSessions"]
    else:
        if future_method:
            consumer = handshake.HandshakeRun if (directory / handshake.MARKER).is_file() else future.EligibilityRun
            cohort = consumer(directory)
        elif (directory / eligibility.MARKER).is_file():
            cohort = eligibility.EligibilityRun(directory)
        elif (directory / "bilingual-revision.json").is_file():
            cohort = bilingual.BilingualRevisionRun(directory)
        elif (directory / "revision.json").is_file():
            cohort = recovery.RevisionRun(directory)
        else:
            cohort = strict.StrictRun(directory)
        run.need(ready_doc["profile"] == cohort.config["profile"], "core run used a different prepared profile")
        core_worker_ids = [run.read(directory / (stage + ".json"))["host"]["sessionId"] for stage in W.stages(cohort.profile)]
    config = production.configuration(config)
    qualifications = set(bound["semanticSessions"])
    roles = config["structure"]
    audit_input = run.pinned(spec["auditInput"])
    run.need(audit_input.name == "input.json", "exact independently captured final H2 input required")
    revised_structure = "structureRevision" in spec
    if revised_structure:
        graph_config = run.pinned(spec["structureRevision"])
        graph_request = run.read(citation.historical_configuration(graph_config))
        run.need(revision_key is None and future_method and graph_request["readiness"] == run.pin(ready)
                 and graph_request["configuration"] == bound["configuration"]
                 and run.private(graph_request["run"]) == directory
                 and run.private(graph_request["audit"]) == audit_input.parent,
                 "graph-only recovery must retain the exact Core candidate and reviewed audit route")
        graph = citation.verify(graph_config)
    else:
        graph = structure.operate("admit", run.pinned(bound["source"]), run.pinned(bound["ledger"]),
                                  run.pinned(bound["coverage"]), context, run.pinned(bound["annotations"]),
                                  roles["extraction"], audit_input.parent, roles["operator"], roles["out"],
                                  directory / "submission.json")
    manifest = run.read(run.pinned(graph))
    scope = run.read(context)
    if revised_structure:
        # citation.operate has reauthenticated each raw actor and rebuilt the exact companion.
        run.need(manifest["kind"] == citation.COMPANION and manifest["version"] == 3,
                 "explicit whole extraction and scoped correction lineage required")
        refs = manifest["artifacts"]
        run.need(refs["source"] == bound["source"] and refs["ledger"] == bound["ledger"]
                 and run.pinned(refs["translation"]) == directory / "submission.json"
                 and refs["auditInput"] == spec["auditInput"],
                 "composite companion differs from exact sources, English, or bilingual audit input")
        original, repair, audit = (manifest["semanticActors"][key] for key in
                                   ("originalFullExtraction", "scopedCorrection", "freshWholeBilingualAudit"))
        actors = {*core_worker_ids, original, repair, audit}
        run.need(len(actors) == len(core_worker_ids) + 3 and actors.isdisjoint(registered_sessions)
                 and original in qualifications and qualifications.isdisjoint([*core_worker_ids, repair, audit]),
                 "semantic role reused across composite qualification, core, or audit")
        registered_sessions.update(actors)
        source, current, structure_graph, audited = (run.read(run.pinned(refs[key])) for key in
                                                     ("source", "translation", "structure", "audit"))
        core.carry.validate_carried(scope, current, structure_graph)
        rows = project_verified_h2(source, current, structure_graph, audited, ordinals, printed)
        for row in rows:
            row["bookSection"] = f"source-division-{config['division']:03}"
        repaired = next(row for row in rows if row["sourceUnitId"] == citation.UNIT_ID)
        report_id = repaired["isnad"]["reports"][-1]["id"]
        run.need(any(item["category"] == "structure" and item["reportId"] == report_id
                     for item in repaired["uncertainties"]),
                 "newly represented printed citation must disclose its unresolved transmission")
        admit = {"ownedUnitIds": scope["ownedUnitIds"], "contextUnitIds": scope["contextUnitIds"], "records": rows}
    else:
        audit = run.read(run.ROOT / ".runtime" / manifest["artifacts"]["auditReceipt"]["path"])["sessionId"]
        run.need(len(set(core_worker_ids + [audit])) == len(core_worker_ids) + 1
                 and qualifications.isdisjoint([*core_worker_ids, audit]),
                 "semantic worker reused across qualification, core, or structure audit")
    if revision_key:
        if revision_key == "eligibilityConfiguration":
            ids = [unit["id"] for unit in current["units"]]
            ordered = [u["id"] for u in run.read(run.pinned(bound["source"]))["units"]]
            run.need(ids == ordered and set(ids) == set(scope["ownedUnitIds"] + scope["contextUnitIds"]),
                     "mixed eligibility correction source ownership drift")
            structure_graph = run.read(run.ROOT / ".runtime" / manifest["artifacts"]["structure"]["path"])
            core.carry.validate_carried(scope, current, structure_graph)
        else:
            run.need(scope["contextUnitIds"] == [] and scope["ownedUnitIds"] == [u["id"] for u in current["units"]],
                     "scoped composite correction requires a wholly owned context-closed packet")
        run.need(all(manifest["artifacts"][key]["sha256"] == bound[key]["sha256"] for key in ("source", "ledger")),
                 "composite companion binding drift")
        actors = {*core_worker_ids, audit}
        extraction_actor = run.read(run.ROOT / ".runtime" / manifest["artifacts"]["extractionReceipt"]["path"])["sessionId"]
        actors.add(extraction_actor)
        run.need(len(actors) == len(core_worker_ids) + 2 and actors.isdisjoint(registered_sessions),
                 "semantic roles were reused across projected scopes")
        registered_sessions.update(actors)
        rows = collector.project_collection(f"source-division-{config['division']:03}", manifest, ordinals, printed)
        admit = {"ownedUnitIds": scope["ownedUnitIds"], "contextUnitIds": scope["contextUnitIds"], "records": rows}
    elif not revised_structure:
        entry = {
            "version": 1, "sourceDivision": config["division"], "runDirectory": core.relative(directory),
            "companionManifest": core.relative(run.pinned(graph)), "continuedContext": core.relative(context),
            "ownedUnitIds": scope["ownedUnitIds"],
        }
        admit = collector.admitted_cohort(entry, ordinals, printed, registered_sessions)
    owned = set(admit["ownedUnitIds"])
    for note in run.read(run.pinned(bound["annotations"])):
        if note["unitId"] not in owned or note["classification"] not in {"textual-uncertainty", "boundary-formula"}:
            continue
        record = next(r for r in admit["records"] if r["sourceUnitId"] == note["unitId"])
        actual = {item["category"] for item in record["uncertainties"]}
        run.need({"translation", "structure"} <= actual,
                 "reviewed substantive source uncertainty must survive both public audit projections")
        if note["classification"] == "boundary-formula":
            run.need(any(p["start"] == note["start"] and p["end"] == note["end"] and p["kind"] == "uncertain"
                         for p in record["segments"]), "detached boundary formula lacks its own uncertain segment")
    return admit


def prepare(index_path, output):
    index = run.read(run.private(index_path))
    W.closed(index, ("version", "authority", "inventory", "cohorts"))
    run.need(type(index["version"]) is int and index["version"] == 1 and type(index["cohorts"]) is list
             and index["cohorts"], "exact production cohort ledger required")
    full, source_units, _, previous = adapter.policy()
    authority, inventory = (run.pinned(index[k]) for k in ("authority", "inventory"))
    run.need(W.file_hash(authority) == full["authoritySha256"] and W.file_hash(inventory) == full["inventorySha256"],
             "immutable source and inventory inputs changed")
    normalized = run.read(authority)
    source = {"units": normalized["units"][:adapter.TOTAL], "exclusions": normalized["exclusions"]}
    ordinals = {row["sourceUnitId"]: row["sourceOrdinal"] for row in source_units}
    printed = {row["unitId"]: row["number"] for row in run.read(inventory)["printedReportNumbers"]}
    sessions = set()
    cohorts = [verify_cohort(spec, ordinals, printed, sessions) for spec in index["cohorts"]]
    required = [row["sourceUnitId"] for row in source_units[adapter.PREDECESSOR_TOTAL:]]
    run.need([uid for cohort in cohorts for uid in cohort["ownedUnitIds"]] == required,
             "exact full Fear Prayer cohort ownership required")
    records = collector.merge_owned(source, previous["records"], cohorts)
    proposal = {
        **previous,
        "releaseId": adapter.RELEASE, "previousReleaseId": previous["releaseId"], "title": adapter.TITLE,
        "scope": adapter.scope_for(source_units), "records": records,
        "sourceAuthority": {**previous["sourceAuthority"], "limitations": [
            "Text-only transcription using the pinned source; scan verification was outside scope.",
            "Arabic source layout, repeated printed labels and textual transmission limits are preserved.",
            "Original English and project-authored ordered-isnad structure remain human-unreviewed.",
        ]},
        "rights": {**previous["rights"], "decisionId": adapter.RIGHTS, "arabicBasis": adapter.ARABIC_BASIS},
    }
    config = distribution.read(run.ROOT / adapter.CONFIG)
    schema, _ = distribution.load_contract(run.ROOT, config)
    distribution.validate_proposal(proposal, config, schema, SimpleNamespace(validate_records=adapter.validate_candidate))
    output = run.private(output)
    run.save(output, proposal)
    run.save(output.with_name("public-registration-candidate.json"),
             {"version": 1, "entries": [adapter.registration(proposal)]})
    return run.pin(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    print(run.host.canonical(prepare(args.index, args.out)))


if __name__ == "__main__":
    main()
