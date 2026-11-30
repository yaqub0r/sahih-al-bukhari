"""Content-free checks for bounded translation stages and fresh host capture."""

import base64
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import translation_run_host_v1 as host
import translation_run_v1 as run


METHOD = {"provider": "fixture", "model": "fixture-model", "reasoning": "low"}
ROOT_ID, OPERATOR_ID, WORKER_ID = "fixture-root", "fixture-operator", "fixture-worker"
ROOT_TURN, OPERATOR_TURN, WORKER_TURN = "root-turn", "operator-turn", "worker-turn"
OPERATOR, WORKER = "/root/operator", "/root/operator/worker"
TASK = "Read a synthetic stage envelope."
MARKER = "TRANSLATION_INPUT fixture {}"
MANIFEST = '{"fixture":true}'
SCRIPTS = ["synthetic read", ("prefix ", " suffix")]
VALUE = {"fixture": True}


def row(kind, typ=None, turn=None, **fields):
    if typ:
        fields["type"] = typ
    if turn:
        fields["internal_chat_message_metadata_passthrough"] = {"turn_id": turn}
    return {"type": kind, "payload": fields}


def completed_tool_output(text):
    return [{"type": "input_text", "text": "Script completed\nWall time 0.1 seconds\nOutput:\n"},
            {"type": "input_text", "text": text}]


def metadata(identity, parent, route, depth):
    return row("session_meta", id=identity, model_provider=METHOD["provider"], session_id=ROOT_ID,
               parent_thread_id=parent, agent_path=route,
               source={"subagent": {"thread_spawn": {"depth": depth, "agent_path": route,
                                                     "parent_thread_id": parent}}})


def context(turn):
    return row("turn_context", turn_id=turn, root_turn_id=ROOT_TURN,
               model=METHOD["model"], effort=METHOD["reasoning"])


def worker_logs():
    return [
        metadata(WORKER_ID, OPERATOR_ID, WORKER, 2), context(WORKER_TURN),
        row("response_item", "agent_message", WORKER_TURN, author=OPERATOR, recipient=WORKER,
            content=[{"type": "input_text", "text": f"Message Type: NEW_TASK\nTask name: {WORKER}\nSender: {OPERATOR}\nPayload:\n"},
                     {"type": "encrypted_content", "encrypted_content": "opaque-fixture"}]),
        row("response_item", "custom_tool_call", WORKER_TURN, call_id="read", name="exec", input=SCRIPTS[0] + "\n"),
        row("response_item", "custom_tool_call_output", WORKER_TURN, call_id="read", output=completed_tool_output(MARKER)),
        row("response_item", "custom_tool_call", WORKER_TURN, call_id="submit", name="exec",
            input=SCRIPTS[1][0] + host.canonical(VALUE) + SCRIPTS[1][1] + "\n"),
        row("response_item", "custom_tool_call_output", WORKER_TURN, call_id="submit", output=completed_tool_output(MANIFEST)),
        row("response_item", "message", WORKER_TURN, role="assistant", phase="final_answer",
            content=[{"type": "output_text", "text": MANIFEST}]),
        row("event_msg", "task_complete", turn_id=WORKER_TURN, root_turn_id=ROOT_TURN, last_agent_message=MANIFEST),
    ]


def operator_logs():
    return [
        metadata(OPERATOR_ID, ROOT_ID, OPERATOR, 1), context(OPERATOR_TURN),
        row("response_item", "function_call", OPERATOR_TURN, name="spawn_agent", namespace="collaboration", call_id="spawn",
            arguments=host.canonical({"task_name": "worker", "model": METHOD["model"], "reasoning_effort": METHOD["reasoning"],
                                      "fork_turns": "none", "message": "opaque-fixture"})),
        row("response_item", "function_call_output", OPERATOR_TURN, call_id="spawn",
            output=host.canonical({"task_name": WORKER})),
    ]


class RunnerTests(unittest.TestCase):
    def test_blind_and_critique_exclude_witness_and_adopter(self):
        packet = {"units": [{"id": "fixture-unit", "arabic": "fixture", "formulaSpans": []}]}
        previous = {"blind": {"units": []}, "comparison": {"private": "fixture-witness"}}
        for stage, allowed in (("blind", {}), ("critique", {"blind": {"units": []}})):
            with self.subTest(stage=stage):
                result = run.stage_payload(packet, {}, previous, stage, "fixture-witness", {"anything": "fixture"})
                self.assertEqual(result["prior"], allowed)
                self.assertNotIn("reference", result)
                self.assertNotIn("adopter", result)
        result = run.stage_payload(packet, {}, previous, "comparison", "fixture-witness")
        self.assertIn("reference", result)
        self.assertEqual(result["prior"], {"blind": {"units": []}})

    def test_sealed_artifact_is_idempotent_and_rejects_drift(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.json"
            run.save(path, {"fixture": 1})
            original = path.stat().st_mtime_ns
            run.save(path, {"fixture": 1})
            self.assertEqual(original, path.stat().st_mtime_ns)
            with self.assertRaisesRegex(run.InputError, "sealed artifact drift"):
                run.save(path, {"fixture": 2})
            self.assertEqual(run.read(path), {"fixture": 1})

    def test_self_repinned_adopter_manifest_cannot_change_prepared_inputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "adopter.json"
            path.write_bytes(run.encoded({"fixture": 1}))
            profile = {"policyFiles": {"adopter.json": run.pin(path)["sha256"]}}
            with patch.object(run, "ROOT", root), patch.object(run, "pinned", return_value=path):
                self.assertEqual(run.bound_adopter(profile, run.pin(path)), path)
                path.write_bytes(run.encoded({"fixture": 2}))
                with self.assertRaisesRegex(run.InputError, "bound by the prepared profile"):
                    run.bound_adopter(profile, run.pin(path))

    def test_generated_submission_data_option_is_last(self):
        arguments = run.command(Path("fixture-run"), "commit", "--stage", "blind", "--data-base64")
        self.assertEqual(arguments[-2:], ["blind", "--data-base64"])
        self.assertEqual(arguments[4:7], ["--run", "fixture-run", "commit"])



    def test_commit_decodes_strict_bounded_utf8_before_writing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            attempt = root / ".runtime" / "fixture-run" / "attempts" / "blind-01"
            attempt.mkdir(parents=True)
            source = run.encoded({"fixture": True})
            (attempt / "input.json").write_bytes(source)
            args = ["--run", str(attempt.parent.parent), "commit", "--stage", "blind", "--attempt", "1",
                    "--sha256", host.digest(source), "--data-base64"]
            out = attempt / "output.json"
            with patch.object(run, "ROOT", root), redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                for invalid in ("abc!", "YQ", base64.b64encode(bytes([255])).decode("ascii"),
                                base64.b64encode(b"x" * (run.MAX_OUTPUT + 1)).decode("ascii")):
                    self.assertEqual(run.main([*args, invalid]), 3)
                    self.assertFalse(out.exists())
                punctuation = "".join(map(chr, [0x2018, 0x2019, 0x628, 0x651, 0x1F680, 39, 34, 96, 10]))
                value = {"fixture": punctuation + " $(inert)"}
                data = base64.b64encode(run.encoded(value)).decode("ascii")
                self.assertEqual(run.main([*args, data]), 0)
            self.assertEqual(out.read_bytes(), run.encoded(value))

    def test_exact_occurrence_normalizes_formula_then_names_without_mutating_submission(self):
        literal = "\u0628\u0651"
        unit = {"id": "fixture-unit", "arabic": f"{literal}:{literal}",
                "formulaSpans": [{"start": 0, "end": 2}, {"start": 3, "end": 5}]}
        english = f"\U0001f600 {literal} / {literal}"
        candidate = {"id": unit["id"], "english": english, "formulaTargets": [{"occurrence": 1}, {"occurrence": 2}]}
        raw = {"units": [candidate]}
        original = run.encoded(raw)
        result = run.normalize_spans("blind", raw, {"units": [unit]}, {})
        self.assertEqual(result, {"units": [{**candidate, "formulaTargets": [
            {"start": 2, "end": 4}, {"start": 7, "end": 9}]}]})
        self.assertEqual(run.encoded(raw), original)
        decision = {"units": [{"id": unit["id"], "english": "\U0001f600 fixture / fixture"}]}
        names = {"names": [{"unitId": unit["id"], "english": "fixture", "targetOccurrence": 2}]}
        normalized = run.normalize_spans("names", names, {}, {"adjudication": decision})
        self.assertEqual(normalized["names"], [{"unitId": unit["id"], "english": "fixture",
                                               "targetStart": 12, "targetEnd": 19}])
        self.assertEqual(names["names"][0]["targetOccurrence"], 2)

    def test_exact_occurrence_rejects_unavailable_and_invalid_selectors(self):
        for value in (True, 0, -1, "1", 3):
            with self.subTest(value=value), self.assertRaises(run.InputError):
                run.exact_span("one one", "one", value)
        with self.assertRaisesRegex(run.InputError, "absent"):
            run.exact_span("changed form", "exact form", 1)
        with self.assertRaises(run.InputError):
            run.exact_span(123, "exact form", 1)
        with self.assertRaises(TypeError):
            run.normalize_spans("names", {"names": [123]}, {}, {"adjudication": {"units": []}})
        names = {"names": [{"unitId": "fixture-unit", "english": "fixture", "targetOccurrence": 1,
                            "targetStart": 0, "targetEnd": 7}]}
        decision = {"units": [{"id": "fixture-unit", "english": "fixture"}]}
        with self.assertRaisesRegex(run.InputError, "cannot be combined"):
            run.normalize_spans("names", names, {}, {"adjudication": decision})

    def test_large_ambiguous_ledger_groups_identical_pairs_without_losing_ids(self):
        packet = {"runId": "fixture-run", "units": [{"id": "fixture-unit", "arabic": "xx fixture-form yy"}]}
        previous = {"adjudication": {"units": [{"id": "fixture-unit", "english": "xx fixture-name yy"}]}}
        pair = {"arabic": "fixture-form", "english": "fixture-name"}
        identities = [{"id": f"fixture-{number:04d}", "renderings": [pair]} for number in range(420)]
        ledger = {"version": 2, "identities": identities}
        anchor = {"unitId": "fixture-unit", "start": 3, "end": 15, "nameId": "fixture-0042", **pair}
        profile = {"methods": {"names": METHOD}, "nameLedger": {"path": "fixture-ledger.json"}}
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            (base / "fixture-ledger.json").write_bytes(run.encoded(ledger))
            with patch.object(run, "ROOT", base):
                _, unanchored, _, _, _ = run.input_and_task(base, packet, profile, previous, "names", 1, None, None)
                _, anchored, _, _, _ = run.input_and_task(
                    base, packet, profile, previous, "names", 1, None, None, [anchor])
        self.assertEqual(unanchored["identities"], [{**pair, "nameIds": [row["id"] for row in identities]}])
        self.assertEqual(anchored["identities"], [{**pair, "nameIds": [anchor["nameId"]]}])
        self.assertLess(len(run.marker(run.encoded(unanchored)).encode("utf8")), run.MAX_INPUT)

    def test_unanchored_choices_keep_all_exact_bilingual_candidates(self):
        units = [{"id": "fixture-a", "arabic": "fixture form"}, {"id": "fixture-b", "arabic": "another"}]
        translations = [{"id": "fixture-a", "english": "fixture name"},
                        {"id": "fixture-b", "english": "unrelated name"}]
        ledger = {"version": 1, "identities": [
            {"id": "fixture-first", "arabicForms": ["fixture form", "missing form"], "english": "fixture name"},
            {"id": "fixture-second", "arabicForms": ["fixture form"], "english": "fixture name"},
            {"id": "fixture-third", "arabicForms": ["fixture form"], "english": "unrelated name"},
        ]}
        pair = {"arabic": "fixture form", "english": "fixture name"}
        self.assertEqual(run.name_choices(units, translations, ledger),
                         [{**pair, "nameIds": ["fixture-first", "fixture-second"]}])
        anchor = {"unitId": "fixture-a", "start": 0, "end": 12, "nameId": "fixture-first", **pair}
        for change, reason in (({"start": 1}, "source occurrence"), ({"nameId": "absent"}, "registered"),
                               ({"nameId": "fixture-third", "english": "unrelated name"}, "adjudicated wording")):
            with self.subTest(change=change), self.assertRaisesRegex(run.InputError, reason):
                run.name_choices(units, translations, ledger, [dict(anchor, **change)])

    def test_distinct_name_pairs_remain_subject_to_input_cap(self):
        pairs = [{"arabic": "fixture-form", "english": f"fixture-english-{n:04d}"} for n in range(290)]
        packet = {"runId": "fixture-run", "units": [{"id": "fixture-unit", "arabic": "fixture-form"}]}
        previous = {"adjudication": {"units": [{"id": "fixture-unit",
                                                "english": " ".join(pair["english"] for pair in pairs)}]}}
        ledger = {"version": 2, "identities": [
            {"id": f"fixture-{n:04d}", "renderings": [pair]} for n, pair in enumerate(pairs)]}
        profile = {"methods": {"names": METHOD}, "nameLedger": {"path": "fixture-ledger.json"}}
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            (base / "fixture-ledger.json").write_bytes(run.encoded(ledger))
            with patch.object(run, "ROOT", base), self.assertRaisesRegex(run.InputError, "stage input exceeds"):
                run.input_and_task(base, packet, profile, previous, "names", 1, None, None)

    def test_stage_cap_checked_before_any_job_write(self):
        packet = {"units": [{"id": "fixture", "arabic": "x" * run.MAX_INPUT, "formulaSpans": []}], "runId": "abc"}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            with self.assertRaisesRegex(run.InputError, "stage input exceeds"):
                run.input_and_task(path, packet, {"methods": {"blind": METHOD}}, {}, "blind", 1, None, None)
            self.assertEqual(list(path.iterdir()), [])

    def capture(self, messages=None, coordinator=None, padding=b""):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            o, w = path / "operator.jsonl", path / "worker.jsonl"
            o.write_bytes(b"".join(run.encoded(r) for r in (coordinator or operator_logs())))
            w.write_bytes(b"".join(padding + run.encoded(r) for r in (messages or worker_logs())))
            operator = host.Session(OPERATOR_ID, o)
            worker = host.Session(WORKER_ID, w, fresh=True)
            return host.capture_stage(operator, worker, OPERATOR_TURN, METHOD, METHOD,
                                      TASK, MARKER, MANIFEST, SCRIPTS, VALUE)

    def test_authentic_shape_checks_immediate_route_and_both_turns(self):
        operator, worker, binding = self.capture()
        self.assertEqual((operator["turnId"], worker["turnId"]), (OPERATOR_TURN, WORKER_TURN))
        self.assertEqual(binding["route"], WORKER)
        self.assertEqual(binding["transport"], "opaque")
        self.assertTrue(binding["inputReadSha256"])

    def test_equivalent_host_records_change_exact_raw_prefix(self):
        _, _, normal = self.capture()
        _, _, padded = self.capture(padding=b" ")
        self.assertEqual(normal["taskSha256"], padded["taskSha256"])
        self.assertNotEqual(normal["completedWorkerPrefix"], padded["completedWorkerPrefix"])

    def test_rejected_transport_mutations(self):
        for index, key, value in (
            (0, "parent_thread_id", ROOT_ID),
            (1, "root_turn_id", "wrong-root-turn"),
            (1, "effort", "different"),
            (2, "author", "/root"),
            (2, "recipient", "/root/other"),
            (3, "input", "arbitrary command"),
            (4, "output", completed_tool_output(MARKER + "changed")),
            (5, "input", SCRIPTS[1][0] + "{}" + SCRIPTS[1][1]),
            (6, "output", completed_tool_output("wrong output")),
            (8, "last_agent_message", "wrong manifest"),
        ):
            with self.subTest(index=index, field=key):
                messages = worker_logs()
                messages[index]["payload"][key] = value
                with self.assertRaises(host.HostError):
                    self.capture(messages=messages)
        messages = worker_logs()
        messages.insert(3, row("response_item", "custom_tool_call", WORKER_TURN, call_id="other", name="exec", input="other"))
        with self.assertRaisesRegex(host.HostError, "additional tools"):
            self.capture(messages=messages)
        messages = worker_logs()
        messages[0]["payload"]["source"]["subagent"]["thread_spawn"]["depth"] = 1
        with self.assertRaisesRegex(host.HostError, "route/depth"):
            self.capture(messages=messages)

    def test_reused_capture_must_use_selected_attempt_route(self):
        scope = run.Run.__new__(run.Run)
        scope.operator = SimpleNamespace(route=OPERATOR)
        with tempfile.TemporaryDirectory() as temp, patch.object(run, "private", side_effect=lambda p: p):
            path = Path(temp) / "input.json"
            payload = {"fixture": True}
            args = {"task_name": "selected_stage_attempt"}
            run.save(path, payload)
            run.save(path.with_name("task.json"), {"message": TASK, **args})
            scope.planned = lambda *_: (path, payload, TASK, args, SCRIPTS)
            worker = SimpleNamespace(route=WORKER, complete=True)
            with self.assertRaisesRegex(host.HostError, "worker route differs from the stage attempt"):
                scope.authenticate("blind", 1, OPERATOR_TURN, {}, worker)

    def test_unknown_response_tool_cannot_read_outside_stage(self):
        messages = worker_logs()
        messages.insert(3, row("response_item", "web_search_call", WORKER_TURN))
        with self.assertRaisesRegex(host.HostError, "unexpected stage response item"):
            self.capture(messages=messages)

    def test_spawn_requires_explicit_fork_and_method(self):
        for key in ("fork_turns", "model", "reasoning_effort"):
            with self.subTest(key=key):
                coordinator = operator_logs()
                call = coordinator[2]["payload"]
                args = host.parse(call["arguments"])
                del args[key]
                call["arguments"] = host.canonical(args)
                with self.assertRaisesRegex(host.HostError, "explicit spawn"):
                    self.capture(coordinator=coordinator)


if __name__ == "__main__":
    unittest.main()

