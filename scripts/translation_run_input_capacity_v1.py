"""Run the pinned v1 stages with a larger, still exact input exposure."""

import argparse
import base64
from pathlib import Path
import sys

import translation_run_v1 as v1


MAX_INPUT = 40000
POLICY = Path(__file__).resolve().relative_to(v1.ROOT).as_posix()


def check_input(raw):
    exposed = v1.marker(raw)
    v1.need(len(exposed.encode("utf-8")) <= MAX_INPUT,
            "stage input exceeds expanded byte cap; narrow the context-closed scope")
    return exposed


def stage_envelope(packet, profile, previous, stage, reference=None, extra=None, name_anchors=None):
    payload = v1.stage_payload(packet, profile, previous, stage, reference, extra, name_anchors)
    payload.update(stageInputSha256=v1.workflow.stage_input(packet, profile, stage, previous),
                   launch=v1.launch(profile["methods"][stage]))
    return payload


def task_scripts(directory, stage, attempt, sha):
    command = [sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "--run", str(directory)]
    selector = ["--stage", stage, "--attempt", str(attempt), "--sha256", sha]
    return [
        v1.tool_script([*command, "read", *selector]),
        v1.tool_script([*command, "commit", *selector, "--data-base64"], submission=True),
    ]


class Run(v1.Run):
    def __init__(self, directory, adopter=None):
        super().__init__(directory, adopter)
        self.check_policy()

    def check_policy(self):
        v1.need(POLICY in self.profile["policyFiles"], "reviewed expanded input capacity pin required")

    def envelope(self, stage, previous):
        extra = self.adopter.inputs(stage, previous) if self.adopter else None
        reference = self.reference if stage == "comparison" else None
        anchors = getattr(self.adopter, "name_anchors", None) if stage == "names" else None
        return stage_envelope(self.packet, self.profile, previous, stage, reference, extra, anchors)

    def planned(self, stage, attempt, previous):
        self.check_policy()
        payload = self.envelope(stage, previous)
        raw = v1.encoded(payload)
        check_input(raw)
        sha = v1.host.digest(raw)
        scripts = task_scripts(self.path, stage, attempt, sha)
        prefix, suffix = scripts[1]
        # Keep the task instructions identical to v1; only the executable path
        # changes. The v1 host authenticator checks both exact calls and results.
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
        name = f"tr_{self.packet['runId'][:10]}_{stage}_{attempt:02d}"
        selected = payload["launch"]
        launch = dict(task_name=name, model=selected["model"], reasoning_effort=selected["reasoning"], fork_turns="none")
        return self.path / "attempts" / f"{stage}-{attempt:02d}" / "input.json", payload, task, launch, scripts


def worker_command(directory, stage, attempt, sha, operation, data=None):
    job = v1.selected_attempt(directory, stage, attempt)
    raw = v1.private(job / "input.json").read_bytes()
    v1.need(v1.host.digest(raw) == sha, "bounded stage input drift")
    exposed = check_input(raw)
    if operation == "read":
        return exposed
    v1.need(data is not None and len(data) <= 4 * ((v1.MAX_OUTPUT + 2) // 3),
            "bounded Base64 submission required")
    decoded = base64.b64decode(data, validate=True)
    v1.need(len(decoded) <= v1.MAX_OUTPUT, "bounded JSON output required")
    value = v1.host.parse(decoded.decode("utf-8"))
    v1.need(type(value) is dict and len(v1.encoded(value)) <= v1.MAX_OUTPUT,
            "bounded stage output object required")
    v1.save(v1.private(job / "output.json"), value)
    return v1.host.canonical(v1.output_manifest(job, stage, raw)[0])


def main(argv=None, adopter=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("next", "retry", "admit", "read", "commit"))
    parser.add_argument("--run", required=True)
    parser.add_argument("--stage", choices=v1.workflow.STAGES)
    parser.add_argument("--attempt", type=int)
    parser.add_argument("--sha256")
    parser.add_argument("--data-base64")
    args = parser.parse_args(argv)
    try:
        directory = v1.private(args.run)
        if args.command in ("read", "commit"):
            v1.need(args.stage is not None and args.attempt is not None and args.sha256, "exact attempt input required")
            print(worker_command(directory, args.stage, args.attempt, args.sha256, args.command, args.data_base64))
        else:
            scope = Run(directory, adopter=adopter)
            result = scope.admit() if args.command == "admit" else scope.next(retry=args.command == "retry")
            print(v1.host.canonical(result))
    except v1.host.HostError as error:
        print(v1.host.canonical({"action": "hold", "kind": "host-evidence", "reason": str(error)}), file=sys.stderr)
        return 2
    except (v1.workflow.WorkflowError, ValueError, OSError, KeyError, TypeError) as error:
        print(v1.host.canonical({"action": "hold", "kind": "input-or-validation", "reason": str(error)}), file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
