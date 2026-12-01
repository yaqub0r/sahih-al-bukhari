"""Use a reviewed terminal-handshake clarification for one exact held medium role."""

import argparse
from pathlib import Path

import bukhari_book_future_core_v1 as future
import translation_run_v1 as run

W = run.workflow
MARKER = "adjudication-handshake-retry-v2.json"
PREFIX = ("blind", "critique", "comparison", "witness")
HOLD = "exact read, submission, final and completion required; additional tools hold admission"
INSTRUCTION = (
    "Terminal handshake: immediately after the commit tool returns its JSON manifest, emit that exact "
    "manifest as your final answer. Make no further tool or collaboration calls, including "
    "collaboration.send_message, and send no separate status or completion report. The exact final "
    "answer already reaches the operator. Stop immediately after that answer."
)


def policy(scope):
    p = scope.path / "attempts" / "adjudication-01"
    run.need(scope.packet["issue"] == 60 and tuple(scope.previous)[:len(PREFIX)] == PREFIX
             and scope.profile["methods"]["adjudication"] == future.ADJUDICATION,
             "terminal-handshake retry requires the exact final claim and four accepted preceding stages")
    hold = run.read(p / "hold.json")
    run.need(hold == {"kind": "host-evidence", "reason": HOLD}, "exact genuine post-commit host hold required")
    previous = {stage: scope.previous[stage] for stage in PREFIX}
    path, payload, task, launch, scripts = future.EligibilityRun.planned(scope, "adjudication", 1, previous)
    raw = run.encoded(payload)
    run.need(path == p / "input.json" and path.read_bytes() == raw
             and run.read(p / "task.json") == {"message": task, **launch}, "held original adjudication input drift")
    worker = run.host.find_child(scope.operator, launch["task_name"])
    run.need(worker is not None and worker.complete, "held exact actual worker required")
    manifest, value = run.output_manifest(p, "adjudication", raw)
    turn = run.host.launch_turn(scope.operator, worker)
    try:
        run.host.capture_stage(
            scope.operator, worker, turn, run.launch(scope.profile["coordinatorMethod"]),
            run.launch(scope.profile["methods"]["adjudication"]), task, run.marker(raw),
            run.host.canonical(manifest), scripts, value,
        )
    except run.host.HostError as exc:
        run.need(str(exc) == HOLD, "held original did not reproduce its exact strict rejection")
    else:
        raise run.InputError("previous adjudication must remain held")
    outputs = [i for i, (kind, row) in enumerate(worker.rows) if kind == "response_item"
               and row.get("type") == "custom_tool_call_output"]
    finals = [i for i, (kind, row) in enumerate(worker.rows) if kind == "response_item"
              and row.get("role") == "assistant" and row.get("phase") == "final_answer"]
    additional = [i for i, (kind, row) in enumerate(worker.rows) if kind == "response_item"
                  and row.get("type") == "function_call" and row.get("namespace") == "collaboration"
                  and row.get("name") == "send_message"]
    run.need(len(outputs) == 2 and len(finals) == len(additional) == 1
             and outputs[-1] < additional[0] < finals[0], "specific extra post-commit communication not found")
    return {"version": 1, "kind": "private-exact-adjudication-terminal-handshake-v1",
            "adapterSha256": W.file_hash(Path(__file__)), "packetSha256": W.digest(scope.packet),
            "originalWorker": worker.id, "postCommitCallRecord": worker.prefixes[additional[0]],
            "originalTask": run.pin(p / "task.json"), "originalInput": run.pin(path),
            "originalOutput": run.pin(p / "output.json"), "originalHold": run.pin(p / "hold.json"),
            "retryMethod": future.ADJUDICATION, "clarification": INSTRUCTION}


class HandshakeRun(future.EligibilityRun):
    def __init__(self, directory):
        directory = run.private(directory)
        self.handshake = run.read(directory / MARKER)
        super().__init__(directory)
        run.need(self.handshake == policy(self), "reviewed terminal handshake evidence drift")

    def planned(self, stage, attempt, previous):
        path, payload, message, launch, scripts = super().planned(stage, attempt, previous)
        if stage == "adjudication" and attempt == 2:
            message += "\n" + INSTRUCTION
        return path, payload, message, launch, scripts


def prepare(directory):
    directory = run.private(directory)
    original = future.EligibilityRun(directory)
    run.need(tuple(original.previous) == PREFIX, "reviewed retry begins immediately after the unchanged prefix")
    attempts = original.attempts("adjudication")
    run.need(attempts in (1, 2), "exactly one medium retry is authorized")
    run.save(directory / MARKER, policy(original))
    retry = HandshakeRun(directory)
    prepared = retry.next(retry=attempts == 1)
    run.need(prepared["stage"] == "adjudication" and prepared["attempt"] == 2 and prepared["action"] == "launch"
             and run.pin(Path(prepared["taskFile"]).with_name("input.json"))["sha256"]
                 == retry.handshake["originalInput"]["sha256"], "exactly one unchanged-input retry is authorized")
    return prepared


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "next", "admit", "submit"))
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "prepare":
        result = prepare(args.run)
    else:
        scope = HandshakeRun(args.run)
        action = {"next": scope.next, "admit": scope.admit, "submit": lambda: future.core.submit(scope)}
        result = action[args.action]()
    print(run.host.canonical(result))


if __name__ == "__main__":
    main()
