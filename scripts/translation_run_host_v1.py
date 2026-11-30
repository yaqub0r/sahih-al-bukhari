"""Authenticate explicit Codex launches and bounded stage exposure from host JSONL."""

import hashlib
import json
import datetime
import re
from pathlib import Path


class HostError(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise HostError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def parse(raw):
    def unique(items):
        value = dict(items)
        need(len(value) == len(items), "duplicate JSON fields")
        return value

    def bad_constant(_):
        raise HostError("invalid JSON constant")

    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad_constant)


def logs(session):
    need(isinstance(session, str) and re.fullmatch(r"[0-9a-f-]{36}", session), "invalid host session ID")
    authority = Path.home() / ".codex" / "sessions"
    paths = list(authority.glob(f"*/*/*/rollout-*-{session}.jsonl"))
    need(len(paths) == 1, "selected host session log unavailable or ambiguous")
    return paths[0]


def read_host(path):
    # The selected operator log is live. Ignore only a trailing partial record.
    with Path(path).open("rb") as handle:
        for line in handle:
            if not line.endswith(b"\n"):
                break
            row = parse(line)
            need(isinstance(row, dict) and isinstance(row.get("payload"), dict), "invalid host record")
            yield row["type"], row["payload"], line


def settings(value):
    return {key: value[key] for key in ("provider", "model", "reasoning")}


def turn_of(payload):
    return payload.get("internal_chat_message_metadata_passthrough", {}).get("turn_id")


class Session:
    def __init__(self, session, path=None, *, fresh=False):
        self.id = session
        self.path = path or logs(session)
        self.rows, self.prefixes = [], []
        checksum, byte_count = hashlib.sha256(), 0
        for kind, payload, raw in read_host(self.path):
            self.rows.append((kind, payload))
            checksum.update(raw)
            byte_count += len(raw)
            self.prefixes.append({"bytes": byte_count, "sha256": checksum.hexdigest()})
        metas = [p for kind, p in self.rows if kind == "session_meta"]
        need(len(metas) == 1 and metas[0].get("id") == session, "host session identity")
        meta = metas[0]
        self.parent = meta.get("parent_thread_id")
        self.alias = meta.get("session_id", session)
        self.route = meta.get("agent_path", "/root")
        spawn = meta.get("source")
        spawn = spawn.get("subagent") if isinstance(spawn, dict) else None
        self.spawn = spawn.get("thread_spawn") if isinstance(spawn, dict) else None
        if self.spawn:
            need(isinstance(self.parent, str) and self.parent != session, "host parent identity")
            need(self.spawn.get("parent_thread_id") == self.parent, "host spawn parent mismatch")
            need(isinstance(self.route, str) and re.fullmatch(r"/root(?:/[a-z0-9_]+)+", self.route), "host worker route")
            self.depth = self.route.count("/") - 1
            need(self.spawn.get("agent_path") == self.route
                 and type(self.spawn.get("depth")) is int and self.spawn["depth"] == self.depth,
                 "host route/depth mismatch")
        else:
            need(self.parent is None and self.alias == self.id and self.route == "/root", "host root identity")
            self.depth = 0
        self.provider = meta.get("model_provider")
        self.turns = {}
        for kind, payload in self.rows:
            if kind == "turn_context":
                turn = payload.get("turn_id")
                observed = (payload.get("root_turn_id"),
                            dict(provider=self.provider, model=payload.get("model"), reasoning=payload.get("effort")))
                need(bool(turn) and self.turns.setdefault(turn, observed) == observed, "selected host settings drift")
        need(bool(self.turns), "host turn metadata unavailable")
        if fresh:
            need(len(self.turns) == 1 and not meta.get("forked_from") and not meta.get("forked_from_id"),
                 "worker must have one fresh non-forked turn")

    @property
    def complete(self):
        return any(kind == "event_msg" and p.get("type") == "task_complete" for kind, p in self.rows)

    def method(self, turn, approved):
        need(turn in self.turns, "selected host turn unavailable")
        need(self.turns[turn][1] == settings(approved), "observed model or reasoning differs from approved launch")
        return dict(sessionId=self.id, turnId=turn, **self.turns[turn][1])


def spawn(parent, child, parent_turn, approved, *, plaintext=None, operator=False):
    child_turn = next(iter(child.turns))
    root_turn = parent.turns[parent_turn][0]
    need(bool(root_turn) and child.turns[child_turn][0] == root_turn, "root turn mismatch")
    need(child.parent == parent.id and child.route.rsplit("/", 1)[0] == parent.route
         and child.depth == parent.depth + 1, "direct parent route and depth required")
    # Host versions use either the immediate parent or the inherited root alias.
    need(child.alias in {parent.id, parent.alias}, "invalid nested session alias")
    tasks = [(i, p) for i, (kind, p) in enumerate(child.rows)
             if kind == "response_item" and p.get("type") == "agent_message"
             and (not operator or (turn_of(p) == child_turn and p.get("content", [{}])[0].get("text", "").startswith("Message Type: NEW_TASK\n")))]
    need(len(tasks) == 1, "one initial task and no steering required")
    task_index, task = tasks[0]
    header = f"Message Type: NEW_TASK\nTask name: {child.route}\nSender: {parent.route}\nPayload:\n"
    content = task.get("content")
    need(task.get("author") == parent.route and task.get("recipient") == child.route
         and turn_of(task) == child_turn and isinstance(content, list) and len(content) == 2
         and content[0] == {"type": "input_text", "text": header}
         and isinstance(content[1], dict) and set(content[1]) == {"type", "encrypted_content"}
         and content[1]["type"] == "encrypted_content" and bool(content[1]["encrypted_content"]), "task route or payload")
    name = child.route.rsplit("/", 1)[1]
    calls = []
    current = None
    for index, (kind, p) in enumerate(parent.rows):
        if kind == "turn_context":
            current = p["turn_id"]
        if kind == "response_item" and p.get("type") == "function_call" and p.get("name") == "spawn_agent" and p.get("namespace") == "collaboration":
            args = parse(p["arguments"])
            if args.get("task_name") == name:
                calls.append((index, p, current, args))
    need(len(calls) == 1, "unique actual spawn call required")
    index, call, current, args = calls[0]
    allowed = {content[1]["encrypted_content"]}
    if plaintext is not None:
        allowed.add(plaintext)
    need(current == turn_of(call) == parent_turn and args.get("message") in allowed
         and args == dict(task_name=name, model=approved["model"], reasoning_effort=approved["reasoning"],
                          fork_turns="none", message=args.get("message")), "explicit spawn settings or task mismatch")
    call_id = call.get("call_id")
    need(isinstance(call_id, str) and call_id, "spawn call identity")
    receipts = [(i, p) for i, (kind, p) in enumerate(parent.rows)
                if kind == "response_item" and p.get("type") == "function_call_output" and p.get("call_id") == call_id]
    need(len(receipts) == 1, "unique actual spawn result required")
    receipt_index, receipt = receipts[0]
    need(index < receipt_index and turn_of(receipt) == parent_turn
         and parse(receipt["output"]) == {"task_name": child.route}, "spawn result route")
    return task_index, dict(callSha256=digest(canonical(call).encode()), resultSha256=digest(canonical(receipt).encode()),
                            taskSha256=digest(canonical(task).encode()), route=child.route,
                            parentPrefix=parent.prefixes[receipt_index], childPrefix=child.prefixes[task_index],
                            transport="plaintext" if args["message"] == plaintext else "opaque")



def find_child(operator, name):
    route = operator.route + "/" + name
    now = datetime.datetime.now().date()
    # A new job is created in today's session folder. Include yesterday for
    # midnight rollover and the operator's own folder for resumed operations.
    base = Path.home() / ".codex" / "sessions"
    folders = {operator.path.parent}
    for days in (0, 1):
        day = now - datetime.timedelta(days=days)
        folders.add(base / day.strftime("%Y/%m/%d"))
    matches = []
    for folder in folders:
        for path in folder.glob("rollout-*.jsonl"):
            with path.open("rb") as handle:
                line = handle.readline()
            if not line.endswith(b"\n"):
                continue
            # Avoid parsing unrelated first records or reading any other turns.
            if route.encode() not in line:
                continue
            row = parse(line)
            meta = row["payload"]
            if row["type"] == "session_meta" and meta.get("agent_path") == route and meta.get("parent_thread_id") == operator.id:
                matches.append((meta["id"], path))
    need(len(matches) <= 1, "duplicate actual worker route; preserve both attempts")
    return Session(*matches[0], fresh=True) if matches else None


def calls_for(operator, name):
    return [p for kind, p in operator.rows
            if kind == "response_item" and p.get("type") == "function_call" and p.get("name") == "spawn_agent"
            and p.get("namespace") == "collaboration" and parse(p["arguments"]).get("task_name") == name]


def launch_turn(operator, worker):
    name = worker.route.rsplit("/", 1)[1]
    turns = [turn_of(p) for p in calls_for(operator, name)]
    need(len(turns) == 1 and turns[0] in operator.turns, "exact actual operator launch turn required")
    return turns[0]


def exposed_body(payload):
    # The worker uses functions.exec with text(result.output.trim()). Retain
    # exactly one text body from the authenticated completed tool response.
    output = payload.get("output")
    if payload.get("type") == "custom_tool_call_output":
        need(isinstance(output, list) and len(output) == 2
             and all(isinstance(row, dict) and set(row) == {"type", "text"}
                     and row["type"] == "input_text" and isinstance(row["text"], str) for row in output),
             "expected completed input-read tool output")
        need(re.fullmatch(r"Script completed\nWall time [0-9]+(?:\.[0-9]+)? seconds\nOutput:\n", output[0]["text"]),
             "input-read tool did not complete")
        return output[1]["text"].removesuffix("\n")
    return output if isinstance(output, str) else None


def capture_stage(operator, worker, operator_turn, operator_launch, worker_launch, task, marker, manifest, scripts, value):
    worker_turn = next(iter(worker.turns))
    coordinator = operator.method(operator_turn, operator_launch)
    observed = worker.method(worker_turn, worker_launch)
    task_index, receipt = spawn(operator, worker, operator_turn, worker_launch, plaintext=task)
    calls, results, finals, completes = [], [], [], []
    for index, (kind, p) in enumerate(worker.rows):
        typ = p.get("type")
        if index > task_index:
            if kind == "response_item":
                need(typ in {"reasoning", "message", "custom_tool_call", "custom_tool_call_output",
                             "function_call", "function_call_output"}, "unexpected stage response item")
            need(not (kind == "response_item" and typ == "message" and p.get("role") in {"user", "system", "developer"})
                 and not (kind == "event_msg" and typ in {"user_message", "agent_message"}), "unexpected worker steering")
        if kind == "response_item" and typ in {"custom_tool_call", "function_call"}:
            calls.append((index, p))
        if kind == "response_item" and typ in {"custom_tool_call_output", "function_call_output"}:
            results.append((index, p))
        if kind == "response_item" and typ == "message" and p.get("role") == "assistant" and p.get("phase") == "final_answer":
            finals.append((index, p))
        if kind == "event_msg" and typ == "task_complete":
            completes.append((index, p))
    need(len(calls) == len(results) == 2 and len(finals) == len(completes) == 1,
         "exact read, submission, final and completion required; additional tools hold admission")
    (read_index, read_call), (write_index, write_call) = calls
    (ri, read), (wi, written) = results
    fi, final = finals[0]
    ci, complete = completes[0]
    need(task_index < read_index < ri < write_index < wi < fi < ci, "stage input/final order mismatch")
    for call, result in zip((read_call, write_call), (read, written)):
        need(call["type"] == "custom_tool_call" and call.get("name") == "exec"
             and type(call.get("call_id")) is str and bool(call["call_id"])
             and call["call_id"] == result.get("call_id")
             and turn_of(call) == turn_of(result) == worker_turn, "bounded stage tool attribution")
    need(turn_of(final) == worker_turn and read_call.get("input", "").removesuffix("\n") == scripts[0]
         and exposed_body(read) == marker and exposed_body(written) == manifest,
         "exact bounded input or output exposure required")
    prefix, suffix = scripts[1]
    submitted = write_call.get("input", "").removesuffix("\n")
    need(submitted.startswith(prefix) and submitted.endswith(suffix)
         and parse(submitted[len(prefix):-len(suffix)]) == value, "exact bounded submission script required")
    content = final.get("content")
    need(isinstance(content, list) and len(content) == 1 and content[0].get("type") == "output_text"
         and content[0].get("text") == manifest and complete.get("last_agent_message") == manifest
         and complete.get("turn_id") == worker_turn and complete.get("root_turn_id") == operator.turns[operator_turn][0],
         "actual worker final manifest mismatch")
    need(all((kind == "event_msg" and p.get("type") == "token_count") for kind, p in worker.rows[ci + 1:]),
         "records after worker completion")
    return coordinator, observed, dict(**receipt, inputReadSha256=digest(canonical(read).encode()),
                                        writeSha256=digest(canonical(written).encode()), finalSha256=digest(canonical(final).encode()),
                                        completedWorkerPrefix=worker.prefixes[ci])

