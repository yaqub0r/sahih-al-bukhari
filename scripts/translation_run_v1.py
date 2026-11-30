"""Prepare bounded independent translation stages and resume their validated receipts."""

import argparse
import base64
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import translation_run_host_v1 as host
import translation_workflow as workflow


ROOT = workflow.ROOT
MAX_INPUT = 18000
MAX_OUTPUT = 12000
BASE = {
    "blind": (),
    "critique": ("blind",),
    "comparison": ("blind",),
    "witness": ("critique", "comparison"),
    "adjudication": ("blind", "critique", "comparison", "witness"),
    "names": ("adjudication",),
    "audit": ("blind", "critique", "comparison", "witness", "adjudication", "names"),
}
STAGE_RULES = {
    "blind": """Translate independently from Arabic only. Return {units:[{id,english,formulaTargets:[{occurrence}]}]}. For each ordered source formula choose its exact one-based target occurrence of the supplied literal, counted left to right. Preserve each exact Arabic formula at its matching English occurrence. Preserve attribution, ambiguity and every heading/chain/report. No reference access.""",
    "critique": """Independently critique the exact blind draft against Arabic only. Return {checkedUnitIds,checks,findings:[{id,unitId,category,detail,start,end}]}. Use the exact ordered check IDs. Identify all actionable omissions, additions, formula or attribution defects and uncertainties. Finding coordinates are exact Arabic spans. No reference access.""",
    "comparison": """Compare clause-level meaning only after Arabic critique. Independently compare Arabic and draft against the supplied private witness excerpt. Return {coverage:[{unitId,start,end,referenceLocation,status,findingIds}],findings:[{id,unitId,category,detail,start,end}]}. Partition every Arabic code point in order. Use status equivalent, difference or reference-omits. Use null location for omissions and record findings for differences and omissions. Prefix each finding ID with comparison-. Preserve independent English expression. Distinguish a verified witness omission from a defect in the draft. A partial excerpt may be insufficient to establish omission; hold an evidence gap.""",
    "witness": """Assess all critique then comparison findings in order. Return {decisions:[{findingId,status,basis,witnessIds,evidence:[{witnessId,status,query,location,sha256}]}],notRequiredReason}. Decision status resolved/unresolved/unavailable. For no findings, explain why no consultation is needed. Use only registered and precisely located supplied witness evidence when needed. Retrieval status retrieved requires exact location and passage-byte SHA-256, while unavailable or no_match requires null location and sha256. For a reported omission, cite the complete supplied block when it can establish the omission. Keep Arabic-grounded accuracy distinct from optional further corroboration. Never invent retrieval or consult outside the supplied authorized evidence.""",
    "adjudication": """Independently resolve every critique then comparison finding in order against Arabic. Return {units:[{id,english,formulaTargets:[{occurrence}]}],decisions:[{findingId,disposition,basis}]} with dispositions corrected, retained, unresolved. Address every finding against Arabic. A verified witness omission is a comparison fact. Preserve correctly supported English and exact formulas. Use unresolved for a remaining material question, even when some evidence is available. Do not copy witness expression. For every source formula choose the exact one-based target occurrence of its supplied literal, counted left to right. Preserve unresolved uncertainty.""",
    "names": """Reconcile exact bilingual name occurrences against the supplied registered identities. Return {checkedUnitIds,names:[{nameId,unitId,start,end,targetOccurrence,english}]}. Choose the exact one-based occurrence of your english string in the adjudicated unit, counted left to right. Each choice lists one exact Arabic and English pair and all applicable registered name IDs. Resolve an ID using contextual and reviewed occurrence evidence. Preserve the distinction between candidates and stop if the identity remains unresolved. If a necessary identity is absent, stop and report the missing ledger coverage.""",
    "audit": """Independently audit final English against every Arabic unit, exact formulas, named entities, attribution, uncertainty, and publication eligibility of fields. Return {checkedUnitIds,checks,publicEligible,unresolved:[{findingId,unitId,publicSummary,humanOnly}]}. Use exact ordered checks. Every unresolved adjudication finding needs an independently written uncertainty and humanOnly:true only if genuinely human-only. Actionable defects and material evidence gaps require publicEligible:false. Assess verified reference omissions separately from defects in the Arabic-grounded English. Follow the adopter output rules if present.""",
}


class InputError(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise InputError(message)


def read(path):
    return host.parse(Path(path).read_bytes())


def encoded(value):
    return (host.canonical(value) + "\n").encode("utf-8")


def save(path, value):
    """Publish complete bytes once, or verify the unchanged existing artifact."""
    path = Path(path)
    raw = encoded(value)
    if not path.exists():
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            tmp = Path(handle.name)
            handle.write(raw)
        try:
            try:
                os.link(tmp, path)
            except FileExistsError:
                pass
        finally:
            tmp.unlink()
    need(path.read_bytes() == raw, f"sealed artifact drift: {path.name}")


def private(path, root=None):
    path = Path(path).absolute()
    value = path.resolve()
    runtime = (root or ROOT) / ".runtime"
    need(value.is_relative_to(runtime) and value != runtime, "run artifacts must be below .runtime/")
    need(not any(p.is_symlink() or getattr(p, "is_junction", lambda: False)()
                 for p in (path, *path.parents)), "reparse paths are unsupported")
    return value


def pin(path):
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": host.digest(raw)}


def pinned(ref, *, root=ROOT):
    need(type(ref) is dict and set(ref) == {"path", "bytes", "sha256"}, "closed private artifact pin")
    path = private(ref["path"], root)
    need(pin(path) == ref, "private input drift: " + path.name)
    return path


def bound_adopter(profile, ref):
    path = pinned(ref)
    need(profile["policyFiles"].get(path.relative_to(ROOT).as_posix()) == ref["sha256"],
         "adopter inputs must be bound by the prepared profile")
    return path


def command(run, *args):
    # Pass as arguments, including paths with spaces. The task renders the
    # Windows invocation separately and never interpolates private input text.
    return [sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "--run", str(run), *args]


def powershell(args):
    return "& " + " ".join("'" + str(part).replace("'", "''") + "'" for part in args)


def tool_script(args, *, submission=False):
    permissions = "require_escalated" if os.name == "nt" else "use_default"
    request = host.canonical(dict(cmd=powershell(args), workdir=str(ROOT),
                                  sandbox_permissions=permissions, max_output_tokens=16000))
    start = '// @exec: {"max_output_tokens": 18000}\n'
    finish = "\nconst response = await tools.exec_command(request);\ntext(response.output.trim());"
    if not submission:
        return start + "const request = " + request + ";" + finish
    start += "const result = "
    # Only Base64 data reaches the shell. The fixed V8 helper percent-encodes
    # Unicode as UTF-8, then decodes those byte values before Base64 conversion.
    finish = (';\nconst request = ' + request + ';\n'
              'const utf8 = encodeURIComponent(JSON.stringify(result)).replace('
              '/%([0-9A-F]{2})/g, (_, hex) => String.fromCharCode(parseInt(hex, 16)));\n'
              'const data = Uint8Array.from(utf8, ch => ch.charCodeAt(0)).toBase64();\n'
              """request.cmd += " '" + data + "'";""" + finish)
    return start, finish


def launch(method):
    return {**host.settings(method), "forkTurns": "none"}




def exact_span(text, literal, occurrence):
    """Convert an explicit one-based literal occurrence to code-point offsets."""
    need(isinstance(text, str) and isinstance(literal, str) and literal
         and type(occurrence) is int and occurrence > 0,
         "positive exact literal occurrence required")
    start = -1
    for _ in range(occurrence):
        start = text.find(literal, start + 1)
        need(start >= 0, "selected exact target occurrence is absent")
    return {"start": start, "end": start + len(literal)}


def source_formulas(unit):
    return [unit["arabic"][span["start"]:span["end"]] for span in unit["formulaSpans"]]


def normalize_spans(stage, value, packet, previous):
    """Keep raw worker output intact and derive the legacy numeric span wire."""
    if stage in ("blind", "adjudication"):
        units = []
        for output, source in zip(value["units"], packet["units"], strict=True):
            workflow.require(output["id"] == source["id"], "unit identity/order mismatch")
            targets = []
            for selector, literal in zip(output["formulaTargets"], source_formulas(source), strict=True):
                if "occurrence" in selector:
                    workflow.closed(selector, ("occurrence",))
                    selector = exact_span(output["english"], literal, selector["occurrence"])
                targets.append(selector)
            units.append({**output, "formulaTargets": targets})
        return {**value, "units": units}
    if stage == "names":
        target = {unit["id"]: unit["english"] for unit in previous["adjudication"]["units"]}
        names = []
        for row in value["names"]:
            name = {**row}
            if "targetOccurrence" in name:
                need("targetStart" not in name and "targetEnd" not in name,
                     "target occurrence and explicit offsets cannot be combined")
                span = exact_span(target[name["unitId"]], name["english"], name.pop("targetOccurrence"))
                name.update(targetStart=span["start"], targetEnd=span["end"])
            names.append(name)
        return {**value, "names": names}
    return value


def name_choices(units, translations, ledger, anchors=None):
    """Expose only applicable registered pairs, preserving distinct identity IDs."""
    source = {unit["id"]: unit["arabic"] for unit in units}
    target = {unit["id"]: unit["english"] for unit in translations}
    registered = {}
    for identity in ledger["identities"]:
        pairs = identity["renderings"] if ledger["version"] == 2 else [
            {"arabic": form, "english": identity["english"]} for form in identity["arabicForms"]]
        registered[identity["id"]] = {(pair["arabic"], pair["english"]) for pair in pairs}

    selected = {}
    if anchors is not None:
        for anchor in anchors:
            uid = anchor["unitId"]
            first, last = anchor["start"], anchor["end"]
            pair = (anchor["arabic"], anchor["english"])
            identity = anchor["nameId"]
            need(uid in source and uid in target and type(first) is int and type(last) is int
                 and 0 <= first < last <= len(source[uid]) and source[uid][first:last] == pair[0],
                 "reviewed name anchor differs from selected source occurrence")
            need(pair in registered.get(identity, ()) and pair[1] in target[uid],
                 "reviewed name pair differs from registered or adjudicated wording")
            selected.setdefault(identity, set()).add(pair)
    else:
        for identity, pairs in registered.items():
            applicable = {(arabic, english) for arabic, english in pairs
                          if any(arabic in text and english in target[uid] for uid, text in source.items())}
            if applicable:
                selected[identity] = applicable

    grouped = {}
    for identity, pairs in selected.items():
        for pair in pairs:
            grouped.setdefault(pair, []).append(identity)
    return [{"arabic": arabic, "english": english, "nameIds": sorted(ids)}
            for (arabic, english), ids in sorted(grouped.items())]


def stage_payload(packet, profile, previous, stage, reference=None, extra=None, name_anchors=None):
    payload = {
        "stage": stage,
        "units": packet["units"],
        "prior": {s: previous[s] for s in BASE[stage] if s in previous},
        "rules": STAGE_RULES[stage],
        "offsets": "Unicode code-point offsets, zero-based start inclusive and end exclusive.",
    }
    if stage in ("blind", "adjudication"):
        payload["formulaLiterals"] = [{"unitId": unit["id"], "literals": source_formulas(unit)}
                                      for unit in packet["units"]]
    if stage in ("critique", "comparison", "audit"):
        payload["checks"] = list(workflow.CHECKS if stage == "critique" else workflow.AUDIT_CHECKS)
    if stage == "comparison":
        need(reference is not None, "qualified comparison witness required")
        payload["reference"] = reference
    if stage == "names":
        ledger = read(workflow.safe_path(ROOT, profile["nameLedger"]["path"]))
        payload["identities"] = name_choices(packet["units"], previous["adjudication"]["units"],
                                             ledger, name_anchors)
    if stage not in ("blind", "critique") and extra is not None:
        payload["adopter"] = extra
    return payload


def marker(raw):
    return "TRANSLATION_INPUT " + host.digest(raw) + " " + raw.decode("utf-8").removesuffix("\n")


def input_and_task(run, packet, profile, previous, stage, attempt, reference, extra, name_anchors=None):
    path = run / "attempts" / f"{stage}-{attempt:02d}" / "input.json"
    name = f"tr_{packet['runId'][:10]}_{stage}_{attempt:02d}"
    selected = launch(profile["methods"][stage])
    payload = stage_payload(packet, profile, previous, stage, reference=reference, extra=extra,
                            name_anchors=name_anchors)
    payload.update(stageInputSha256=workflow.stage_input(packet, profile, stage, previous),
                   launch=selected)
    raw = encoded(payload)
    need(len(marker(raw).encode("utf-8")) <= MAX_INPUT, "stage input exceeds verified byte cap; narrow scope via adopter")
    sha = host.digest(raw)
    scripts = [tool_script(command(run, "read", "--stage", stage, "--attempt", str(attempt), "--sha256", sha)),
               tool_script(command(run, "commit", "--stage", stage, "--attempt", str(attempt), "--sha256", sha, "--data-base64"),
                           submission=True)]
    prefix, suffix = scripts[1]
    task = "\n".join((
        f"Independent translation stage {stage}. Read the sealed input once (SHA-256 {sha}).",
        "Run the following exact functions.exec JavaScript (no fences).",
        scripts[0],
        "Use only the returned stage input. Do not read other files or chats, use the web, delegate, or accept later steering.",
        "Use the following exact second functions.exec script. Replace ONLY RESULT_JSON with your strict JSON object.",
        "Author a compact JSON object using double-quoted keys and strings, with no JavaScript expressions.",
        prefix + "RESULT_JSON" + suffix,
        "Return only the one JSON manifest line from the second tool call verbatim as your final answer.",
        "For a missing prerequisite, integrity problem, or unresolved additional evidence requirement, preserve the failure and stop.",
    ))
    return path, payload, task, dict(task_name=name, model=selected["model"],
                                    reasoning_effort=selected["reasoning"], fork_turns="none"), scripts


def selected_attempt(run, stage, attempt):
    need(type(attempt) is int and 1 <= attempt <= 99, "attempt number outside 1..99")
    return private(run / "attempts" / f"{stage}-{attempt:02d}")


def worker_artifacts(run, stage, attempt, sha):
    attempt_dir = selected_attempt(run, stage, attempt)
    inp = attempt_dir / "input.json"
    raw = private(inp).read_bytes()
    need(host.digest(raw) == sha and len(marker(raw).encode("utf-8")) <= MAX_INPUT, "bounded stage input drift")
    return raw, attempt_dir


def output_manifest(directory, stage, raw):
    out = private(directory / "output.json")
    need(out.stat().st_size <= MAX_OUTPUT, "output exceeds bounded stage limit")
    output = out.read_bytes()
    value = host.parse(output)
    need(type(value) is dict, "stage output must be a JSON object")
    return dict(stage=stage, inputSha256=host.digest(raw), outputSha256=host.digest(output)), value


def verify_operator(session_id, method):
    operator = host.Session(session_id)
    operator.method(next(iter(operator.turns)), method)
    host.need(operator.depth > 0, "this capture adapter requires an explicitly launched operator")
    origin = host.Session(operator.parent)
    _, proof = host.spawn(origin, operator, host.launch_turn(origin, operator), method, operator=True)
    return operator, proof


class Run:
    def __init__(self, directory, adopter=None):
        self.path = private(directory)
        need(subprocess.run(["git", "check-ignore", "-q", str(self.path / "run.json")],
                            cwd=ROOT).returncode == 0, "runtime must be ignored by Git")
        self.config = read(self.path / "run.json")
        need(type(self.config) is dict and set(self.config) == {"version", "profile", "source", "reference", "adopter"}
             and self.config["version"] == 1, "unsupported runner configuration")
        self.profile = workflow.load_profile(pinned(self.config["profile"]))
        for file in (Path(__file__), Path(host.__file__), *(Path(p) for p in getattr(adopter, "policy_files", ()))):
            need(file.resolve().relative_to(ROOT).as_posix() in self.profile["policyFiles"],
                 "reviewed runner/adapter pin required: " + file.name)
        self.packet = read(self.path / "packet.json")
        s = workflow.inventory(pinned(self.config["source"]), self.profile)
        need(workflow.select_scope(s, [u["id"] for u in self.packet["units"]]) == self.packet["units"]
             and not self.packet["context"] and s["exclusions"] == self.packet["exclusions"], "prepared scope/source drift")
        self.reference = None
        if self.profile["englishComparison"]["enabled"]:
            reference = pinned(self.config["reference"])
            witness_id = self.profile["englishComparison"]["witnessId"]
            witness = next(w for w in self.profile["witnesses"] if w["id"] == witness_id)
            workflow.verify_file(reference, witness)
            self.reference = {"id": witness_id, "text": reference.read_text(encoding="utf-8")}
        else:
            need(self.config["reference"] is None, "unexpected disabled comparison witness")
        need((adopter is None) == (self.config["adopter"] is None), "registered adopter driver required")
        self.adopter = adopter(self.path, bound_adopter(self.profile, self.config["adopter"]),
                               self.packet, self.profile) if adopter else None
        self.previous, self.sessions = workflow.history(self.path, self.packet, self.profile)
        self.operator, self.operator_launch = verify_operator(self.packet["coordinatorSessionId"],
                                                            self.profile["coordinatorMethod"])
        for stage in self.previous:
            self.verify(stage)

    def planned(self, stage, attempt, previous):
        extra = self.adopter.inputs(stage, previous) if self.adopter else None
        reference = self.reference if stage == "comparison" else None
        anchors = getattr(self.adopter, "name_anchors", None) if stage == "names" else None
        return input_and_task(self.path, self.packet, self.profile, previous, stage, attempt, reference, extra, anchors)

    def attempts(self, stage):
        values = [int(p.name.rsplit("-", 1)[-1]) for p in (self.path / "attempts").glob(stage + "-*")
                  if p.is_dir() and re.fullmatch(stage + r"-[0-9]{2}", p.name)]
        need(sorted(values) == list(range(1, len(values) + 1)), "attempt sequence gap")
        return len(values)

    def next(self, retry=False):
        stages = workflow.stages(self.profile)
        owner = {"operatorSession": self.operator.id, "operatorRoute": self.operator.route}
        if len(self.previous) == len(stages):
            return {"action": "complete", "validatedStages": list(self.previous), "humanReview": "unreviewed", **owner}
        stage = stages[len(self.previous)]
        attempt = self.attempts(stage) or 1
        directory = selected_attempt(self.path, stage, attempt)
        if retry:
            need((directory / "hold.json").is_file(), "retry requires a recorded rejection")
            attempt += 1
            directory = selected_attempt(self.path, stage, attempt)
        path, payload, task, arguments, _ = self.planned(stage, attempt, self.previous)
        directory.mkdir(parents=True, exist_ok=True)
        save(path, payload)
        save(directory / "task.json", {"message": task, **arguments})
        result = {"action": "launch", "stage": stage, "attempt": attempt, "validatedStages": list(self.previous),
                  "inputBytes": len(marker(path.read_bytes()).encode("utf-8")), "taskFile": str(directory / "task.json"),
                  "launch": arguments, **owner}
        if (directory / "hold.json").exists():
            result.update(action="hold", reason=read(directory / "hold.json"))
            return result
        calls = host.calls_for(self.operator, arguments["task_name"])
        if calls:
            worker = host.find_child(self.operator, arguments["task_name"])
            if worker:
                result.update(action="admit" if worker.complete else "wait", workerSession=worker.id)
            else:
                result.update(action="wait", reason="launch already requested; reconcile host session")
        return result

    def authenticate(self, stage, attempt, operator_turn, previous, worker=None):
        path, payload, task, arguments, scripts = self.planned(stage, attempt, previous)
        raw = encoded(payload)
        need(private(path).read_bytes() == raw and read(private(path.with_name("task.json"))) == {"message": task, **arguments},
             "stage envelope or launch drift")
        worker = worker or host.find_child(self.operator, arguments["task_name"])
        if not worker or not worker.complete:
            raise host.HostError("actual worker completion unavailable; keep the same attempt")
        host.need(worker.route == self.operator.route + "/" + arguments["task_name"], "worker route differs from the stage attempt")
        manifest, value = output_manifest(path.parent, stage, raw)
        approved = launch(self.profile["methods"][stage])
        coordinator, observed, receipt = host.capture_stage(
            self.operator, worker, operator_turn, launch(self.profile["coordinatorMethod"]),
            approved, task, marker(raw), host.canonical(manifest), scripts, value)
        binding = {"version": 1, "adapter": "codex-nested-opaque-exposure-v1",
                   "attempt": attempt, "operatorLaunch": self.operator_launch,
                   "operatorTurn": operator_turn, "workerSession": worker.id, "manifest": manifest, "records": receipt}
        normalized = normalize_spans(stage, value, self.packet, previous)
        output = self.adopter.output(stage, normalized, previous) if self.adopter else normalized
        workflow.validate_output(stage, output, self.packet, self.profile, previous)
        legacy_wire = {
            **observed, "coordinator": coordinator, "stage": stage, "context": "fresh",
            "runId": self.packet["runId"], "inputSha256": payload["stageInputSha256"],
            "outputSha256": workflow.digest(output), "launch": approved,
            "coordinatorLaunch": host.settings(launch(self.profile["coordinatorMethod"])), "adapter": "codex-jsonl-v1",
        }
        binding["normalizedOutputSha256"] = legacy_wire["outputSha256"]
        return output, legacy_wire, binding

    def verify(self, stage):
        receipt = read(private(self.path / (stage + ".json")))
        p = read(private(self.path / (stage + "-capture.json")))
        previous = {s: self.previous[s] for s in workflow.stages(self.profile)[:workflow.stages(self.profile).index(stage)]}
        worker = host.Session(p["workerSession"], fresh=True)
        output, legacy, binding = self.authenticate(stage, p["attempt"], p["operatorTurn"], previous, worker)
        need(p == binding and receipt["output"] == output and receipt["host"] == legacy,
             "saved host/output binding drift")

    def admit(self):
        state = self.next()
        need(state["action"] == "admit", "stage must have an actual completed worker; inspect next")
        stage, attempt = state["stage"], state["attempt"]
        worker = host.Session(state["workerSession"], fresh=True)
        operator_turn = host.launch_turn(self.operator, worker)
        try:
            output, legacy, binding = self.authenticate(stage, attempt, operator_turn, self.previous, worker)
        except (ValueError, OSError, KeyError, TypeError) as error:
            kind = "host-evidence" if isinstance(error, host.HostError) else "semantic-or-artifact"
            save(selected_attempt(self.path, stage, attempt) / "hold.json", {"kind": kind, "reason": str(error)})
            raise
        save(self.path / (stage + "-capture.json"), binding)
        workflow.record(self.path, self.packet, self.profile, stage, output, legacy)
        self.previous[stage] = output
        return self.next()


def main(argv=None, adopter=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("next", "retry", "admit", "read", "commit"))
    parser.add_argument("--run", required=True)
    parser.add_argument("--stage", choices=workflow.STAGES)
    parser.add_argument("--attempt", type=int)
    parser.add_argument("--sha256")
    parser.add_argument("--data-base64")
    args = parser.parse_args(argv)
    try:
        directory = private(args.run)
        if args.command in ("read", "commit"):
            need(args.stage is not None and args.attempt is not None and args.sha256, "exact attempt input required")
            raw, job = worker_artifacts(directory, args.stage, args.attempt, args.sha256)
            if args.command == "read":
                print(marker(raw))
            else:
                data = args.data_base64
                need(data is not None and len(data) <= 4 * ((MAX_OUTPUT + 2) // 3),
                     "bounded Base64 submission required")
                decoded = base64.b64decode(data, validate=True)
                need(len(decoded) <= MAX_OUTPUT, "bounded JSON output required")
                value = host.parse(decoded.decode("utf-8"))
                need(type(value) is dict and len(encoded(value)) <= MAX_OUTPUT, "bounded stage output object required")
                save(private(job / "output.json"), value)
                print(host.canonical(output_manifest(job, args.stage, raw)[0]))
        else:
            scope = Run(directory, adopter=adopter)
            result = scope.admit() if args.command == "admit" else scope.next(retry=args.command == "retry")
            print(host.canonical(result))
    except host.HostError as error:
        print(host.canonical({"action": "hold", "kind": "host-evidence", "reason": str(error)}), file=sys.stderr)
        return 2
    except (workflow.WorkflowError, ValueError, OSError, KeyError, TypeError) as error:
        print(host.canonical({"action": "hold", "kind": "input-or-validation", "reason": str(error)}), file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

