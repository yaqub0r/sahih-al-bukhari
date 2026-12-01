"""Authenticate bounded book worker transport. Semantic admission belongs to closed role consumers."""

import argparse
import base64
from pathlib import Path
import sys

import translation_run_host_v1 as host
import translation_run_input_capacity_v1 as capacity
import translation_run_v1 as run


ROLES = {
    "source-preparation", "source-review", "reference-qualification",
    "extraction", "structure-audit", "release-review",
}
METHOD = {"provider": "openai", "model": "gpt-6.1-sol", "reasoning": "low"}


def selected_job(directory, digest):
    directory = run.private(directory)
    raw = run.private(directory / "input.json").read_bytes()
    run.need(host.digest(raw) == digest, "book input digest drift")
    value = host.parse(raw)
    run.workflow.closed(value, ("version", "role", "operatorSession", "inputs"))
    run.need(type(value["version"]) is int and value["version"] == 1
             and value["role"] in ROLES and isinstance(value["inputs"], dict), "unsupported book evidence job")
    return directory, raw, value


def transport(directory, raw, job):
    sha = host.digest(raw)
    start = [sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "--job", str(directory)]
    target = ["--sha256", sha]
    scripts = (
        run.tool_script([*start, "read", *target]),
        run.tool_script([*start, "commit", *target, "--data-base64"], submission=True),
    )
    prefix, suffix = scripts[1]
    message = "\n".join((
        f"Perform only the independent book evidence role {job['role']}.",
        "Run the following exact functions.exec JavaScript with no fences.",
        scripts[0],
        "Use only the exact returned job. Follow its role instructions and output schema.",
        "Do not read other files or chats, browse, delegate, or accept steering.",
        "Then run the following exact functions.exec JavaScript, replacing only RESULT_JSON.",
        "Use a compact JSON object with double-quoted keys and strings, no JavaScript expressions.",
        prefix + "RESULT_JSON" + suffix,
        "Return only the tool's one JSON manifest line verbatim as your final answer.",
        "For a missing prerequisite or integrity problem, preserve the failure and stop.",
    ))
    launch = {"task_name": "book_" + job["role"].replace("-", "_") + "_" + sha[:12],
              "model": METHOD["model"], "reasoning_effort": METHOD["reasoning"], "fork_turns": "none"}
    return message, launch, scripts


def plan(directory, digest):
    directory, raw, job = selected_job(directory, digest)
    operator, _ = run.verify_operator(job["operatorSession"], METHOD)
    capacity.check_input(raw)
    message, launch, _ = transport(directory, raw, job)
    return {"message": message, **launch, "operatorSession": operator.id}


def result(directory, raw):
    output = run.private(directory / "output.json")
    result_raw = output.read_bytes()
    value = host.parse(result_raw)
    run.need(isinstance(value, dict) and result_raw == run.encoded(value)
             and len(result_raw) <= run.MAX_OUTPUT, "invalid bounded book output")
    return {"version": 1, "role": host.parse(raw)["role"], "inputSha256": host.digest(raw),
            "outputSha256": host.digest(result_raw), "outputBytes": len(result_raw)}, value


def worker(directory, digest, action, data=None):
    directory, raw, _ = selected_job(directory, digest)
    marker = capacity.check_input(raw)
    if action == "read":
        return marker
    run.need(data is not None and len(data) <= 4 * ((run.MAX_OUTPUT + 2) // 3),
             "bounded Base64 submission required")
    decoded = base64.b64decode(data, validate=True)
    run.need(len(decoded) <= run.MAX_OUTPUT, "book output exceeds the verified byte limit")
    value = host.parse(decoded.decode("utf-8"))
    run.need(isinstance(value, dict) and len(run.encoded(value)) <= run.MAX_OUTPUT,
             "bounded JSON object required")
    run.save(run.private(directory / "output.json"), value)
    return host.canonical(result(directory, raw)[0])


def authenticate(directory, digest):
    directory, raw, job = selected_job(directory, digest)
    operator, launch_proof = run.verify_operator(job["operatorSession"], METHOD)
    message, launch, scripts = transport(directory, raw, job)
    worker = host.find_child(operator, launch["task_name"])
    if not worker or not worker.complete:
        raise host.HostError("actual book worker completion unavailable")
    run.need(worker.route == operator.route + "/" + launch["task_name"],
             "book worker route differs from the job")
    manifest, value = result(directory, raw)
    launch_method = {**METHOD, "forkTurns": "none"}
    turn = host.launch_turn(operator, worker)
    coordinator, observed, records = host.capture_stage(
        operator, worker, turn, launch_method, launch_method, message,
        capacity.check_input(raw), host.canonical(manifest), scripts, value,
    )
    return value, {"version": 1, "kind": "private-book-job-evidence-v1", "manifest": manifest,
                   "operatorLaunch": launch_proof, "coordinator": coordinator, "worker": observed,
                   "launch": launch_method, "records": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "read", "commit", "capture"))
    parser.add_argument("--job", required=True, type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--data-base64")
    args = parser.parse_args()
    if args.command in ("read", "commit"):
        print(worker(args.job, args.sha256, args.command, args.data_base64))
    elif args.command == "plan":
        print(host.canonical(plan(args.job, args.sha256)))
    else:
        _, proof = authenticate(args.job, args.sha256)
        run.save(run.private(args.job / "capture.json"), proof)
        print(host.canonical(proof))


if __name__ == "__main__":
    main()
