"""Local integration tests using synthetic captures and the frozen qualifier.

The historical engine is private, immutable local tooling. These tests explicitly
skip when it is absent; that skip is not CI coverage of the integrity scope.
"""
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class UpstreamIntegrityScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        frozen = ROOT / '.runtime/continuation-v1/bounded_isnad_audit_v10.py'
        if not frozen.is_file():
            raise unittest.SkipTest('Reviewed frozen local qualifier unavailable; no mocked substitute.')
        from scripts import review_integrity_scope_v5
        cls.scope_module = review_integrity_scope_v5

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='synthetic-scope-v5-', dir=ROOT / '.runtime')
        self.addCleanup(self.directory.cleanup)
        self.root = ROOT
        self.run = Path(self.directory.name)
        self.authority = self.run / 'synthetic-authority'
        self.authority.mkdir()
        self.h = self.scope_module.h
        self.legacy = self.scope_module.b.host
        self.originals = [(module, module.validate, module.validate_dag)
                          for module in (self.h, self.legacy)]
        self.policy = self.h.Policy(self.root, self.authority, {
            'provider': 'openai', 'model': 'gpt-6-astra', 'reasoning': 'xhigh'})
        self.capture = self.synthetic_capture()
        self.roots = []
        for number in range(2):
            path = self.run / f'upstream-{number}.json'
            self.write(path, {'host': self.policy.ref(self.capture['host'], private=True)})
            self.roots.append(path)

    def tearDown(self):
        for module, validate, validate_dag in self.originals:
            self.assertIs(module.validate, validate)
            self.assertIs(module.validate_dag, validate_dag)

    def write(self, path, value):
        raw = value if isinstance(value, bytes) else (self.h.encoded(value) + '\n').encode()
        path.write_bytes(raw)
        return self.policy.ref(path, private=True)

    def synthetic_capture(self):
        h = self.h
        role = 'structure-audit-context'
        source = self.run / 'input.json'
        source_ref = self.write(source, {'synthetic': True})
        launch = self.run / 'launch.json'
        launch_ref = self.write(launch, {**h.APPROVED, 'forkTurns': 'none'})
        task = self.run / 'task.txt'
        task_text = h.encoded({'role': role, 'input': source_ref, 'launch': launch_ref}) + '\n'
        self.write(task, task_text.encode())
        output = self.run / 'review.json'
        output_ref = self.write(output, {'syntheticReviewOnly': True})
        final = h.encoded({'version': 1, 'role': role, 'inputSha256': source_ref['sha256'],
                          'outputs': [{'kind': 'context-review', **output_ref,
                                       'canonicalSha256': h.canonical({'syntheticReviewOnly': True})}]})
        agent = '/root/synthetic_scope_test'
        worker_session, parent_session = 'synthetic-worker', 'synthetic-parent'
        worker_turn, root_turn = 'synthetic-worker-turn', 'synthetic-root-turn'

        def row(kind, payload):
            return {'type': kind, 'payload': payload}

        def attribution(turn):
            return {'internal_chat_message_metadata_passthrough': {'turn_id': turn}}

        worker_rows = [
            row('session_meta', {'id': worker_session, 'session_id': parent_session,
                'parent_thread_id': parent_session, 'model_provider': 'openai', 'agent_path': agent,
                'source': {'subagent': {'thread_spawn': {'parent_thread_id': parent_session,
                    'agent_path': agent, 'depth': 1}}}}),
            row('turn_context', {'turn_id': worker_turn, 'root_turn_id': root_turn,
                'model': h.APPROVED['model'], 'effort': h.APPROVED['reasoning']}),
            row('response_item', {'type': 'message', 'role': 'user',
                'content': [{'type': 'input_text', 'text': 'Synthetic parser test only.'}]}),
            row('response_item', {'type': 'agent_message', 'author': '/root', 'recipient': agent,
                **attribution(worker_turn), 'content': [
                    {'type': 'input_text', 'text': f'Message Type: NEW_TASK\nTask name: {agent}\nSender: /root\nPayload:\n'},
                    {'type': 'encrypted_content', 'encrypted_content': 'synthetic-opaque-placeholder'}]}),
            row('response_item', {'type': 'message', 'role': 'assistant', 'phase': 'final_answer',
                **attribution(worker_turn), 'content': [{'type': 'output_text', 'text': final}]}),
            row('event_msg', {'type': 'task_complete', 'turn_id': worker_turn,
                'root_turn_id': root_turn, 'last_agent_message': final}),
        ]
        arguments = {'message': task_text, 'task_name': 'synthetic_scope_test', 'fork_turns': 'none',
                     'model': h.APPROVED['model'], 'reasoning_effort': h.APPROVED['reasoning']}
        root_rows = [
            row('session_meta', {'id': parent_session, 'model_provider': 'openai'}),
            row('turn_context', {'turn_id': root_turn, 'model': 'gpt-6-astra', 'effort': 'xhigh'}),
            row('response_item', {'type': 'function_call', 'name': 'spawn_agent', 'call_id': 'synthetic-call',
                'arguments': h.encoded(arguments), **attribution(root_turn)}),
            row('response_item', {'type': 'function_call_output', 'call_id': 'synthetic-call',
                'output': h.encoded({'task_name': agent}), **attribution(root_turn)}),
        ]
        worker = self.authority / 'worker.jsonl'
        coordinator = self.authority / 'coordinator.jsonl'
        for path, values in ((worker, worker_rows), (coordinator, root_rows)):
            path.write_bytes(''.join(h.encoded(value) + '\n' for value in values).encode())
        host = self.run / 'host.json'
        evidence = h.capture(self.policy, role=role, input_path=source, launch_path=launch,
            task_path=task, worker_log=worker, worker_session=worker_session, worker_turn=worker_turn,
            coordinator_log=coordinator, coordinator_turn=root_turn,
            snapshot_path=self.run / 'root-prefix.jsonl', sidecar_path=host)
        return {'host': host, 'worker': worker, 'coordinator': coordinator, 'evidence': evidence}

    def scope(self):
        return self.scope_module.IntegrityScope(self.policy,
            expected_refs=[self.policy.ref(path, private=True) for path in self.roots],
            purpose='Synthetic local upstream-host regression')

    def test_upstream_reuse_keeps_direct_validation_fresh(self):
        original = self.h.validate
        calls = []

        def counted(policy, path):
            calls.append(str(path))
            return original(policy, path)

        with patch.object(self.h, 'validate', new=counted):
            with self.scope() as scope:
                for root in self.roots:
                    self.h.validate_dag(self.policy, [root], [])
                self.assertEqual(len(calls), 1)
                self.assertEqual(scope.full_host_validations['h3'], 1)
                for _ in range(2):
                    self.assertEqual(self.h.validate(self.policy, self.capture['host']), self.capture['evidence'])
                self.assertEqual(len(calls), 3)

    def test_worker_and_selected_prefix_drift_reject_reuse(self):
        for field in ('worker', 'coordinator'):
            with self.subTest(field=field):
                path = self.capture[field]
                raw = path.read_bytes()
                try:
                    with self.assertRaises(ValueError):
                        with self.scope() as scope:
                            self.h.validate_dag(self.policy, [self.roots[0]], [])
                            path.write_bytes(b'X' + raw[1:])
                            self.h.validate_dag(self.policy, [self.roots[1]], [])
                    self.assertTrue(scope.scope.invalid)
                    self.assertFalse(scope.host_memo)
                    self.assertFalse(scope.scope.memo)
                finally:
                    path.write_bytes(raw)

    def test_foreign_owner_cannot_return_a_cached_host(self):
        errors = []
        with self.assertRaises(ValueError):
            with self.scope() as scope:
                self.h.validate_dag(self.policy, [self.roots[0]], [])

                def foreign_call():
                    try:
                        self.h.validate(self.policy, self.capture['host'])
                    except Exception as error:
                        errors.append(error)

                thread = threading.Thread(target=foreign_call)
                thread.start()
                thread.join()
                self.assertEqual(len(errors), 1)
                raise errors[0]
        self.assertTrue(scope.scope.invalid)
        self.assertFalse(scope.host_memo)

    def test_dag_hook_replacement_is_rejected_before_host_return(self):
        with self.assertRaises(ValueError):
            with self.scope() as scope:
                self.h.validate_dag(self.policy, [self.roots[0]], [])
                wrapper = self.legacy.validate_dag
                self.legacy.validate_dag = lambda *args: []
                try:
                    self.h.validate(self.policy, self.capture['host'])
                finally:
                    self.legacy.validate_dag = wrapper
        self.assertTrue(scope.scope.invalid)
        self.assertFalse(scope.host_memo)


if __name__ == '__main__':
    unittest.main()
