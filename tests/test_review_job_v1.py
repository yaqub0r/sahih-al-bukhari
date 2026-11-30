import base64
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from scripts import review_job_v1 as j
from scripts import reference_comparison_v1 as c


class ReviewTransportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.run = self.root / '.runtime' / 'synthetic-job'
        self.run.mkdir(parents=True)
        def save(name, value):
            p = self.run / name; p.write_bytes(j.encoded(value)); return j.ref(p)
        self.input = save('input.json', {'synthetic': True})
        self.instructions = save('instructions.json', {'synthetic': 'read every supplied view'})
        self.view = save('view.json', {'synthetic': [1, 2, 3]})
        self.role = 'english-reference-comparison'
        self.export = save('export.json', dict(role=self.role, plan=self.input, batchId='synthetic',
                                             views=[self.view], hostAdapter=j.ref(j.host.__file__)))
        self.job = self.run / 'job.json'
        self.value = dict(agentPath='/root/synthetic_review', batchId='synthetic', export=self.export,
                          input=self.input, instructions=self.instructions, ioHelper=j.ref(j.__file__),
                          output=str(self.run / 'review.json'), role=self.role)
        self.reseal()
        self.raw = j.encoded({'synthetic': 'independent output'})
        self.sha = j.raw_hash(self.raw)

    def reseal(self):
        self.job.write_bytes(j.encoded(self.value)); self.digest = j.raw_hash(self.job.read_bytes())

    def append(self, raw=None, offset=0, prefix=None):
        raw = self.raw if raw is None else raw
        return j.append_data(self.job, self.digest, total=len(self.raw), final_sha=self.sha, offset=offset,
                             prefix_sha=j.raw_hash(b'') if prefix is None else prefix,
                             data=base64.b64encode(raw).decode(), root=self.root)

    def test_complete_and_identical_retry(self):
        self.append(); self.append()
        first = j.commit_data(self.job, self.digest, self.root)
        self.assertEqual(self.raw, Path(self.value['output']).read_bytes())
        self.assertEqual(first, j.commit_data(self.job, self.digest, self.root))
        self.assertEqual('already-committed', self.append())

    def test_unknown_preexisting_output_is_not_admitted(self):
        Path(self.value['output']).write_text('{}')
        with self.assertRaises(ValueError): j.commit_data(self.job, self.digest, self.root)

    def test_committed_retry_rejects_wrong_prefix(self):
        self.append(); j.commit_data(self.job, self.digest, self.root)
        with self.assertRaises(ValueError): self.append(prefix='0' * 64)

    def test_partial_retry_and_conflict(self):
        self.append(self.raw[:8])
        with self.assertRaises(ValueError): self.append(b'not the same')
        self.append(self.raw[8:], offset=8, prefix=j.raw_hash(self.raw[:8]))
        j.commit_data(self.job, self.digest, self.root)

    def test_incomplete_commit_keeps_evidence(self):
        self.append(self.raw[:8])
        with self.assertRaises(ValueError): j.commit_data(self.job, self.digest, self.root)
        self.assertEqual(self.raw[:8], Path(self.value['output']).with_suffix('.pending').read_bytes())
        self.assertFalse(Path(self.value['output']).exists())

    def test_changed_job_and_input_hold(self):
        Path(self.input['path']).write_text('{"synthetic":false}')
        with self.assertRaises(ValueError): self.append()

    def test_invalid_route_fails_before_writing(self):
        self.value['agentPath'] = '/root/parent/child'; self.reseal()
        with self.assertRaises(ValueError): self.append()
        self.assertFalse(Path(self.value['output']).exists())

    def test_output_escape_rejected(self):
        self.value['output'] = str(self.root / 'public.json'); self.reseal()
        with self.assertRaises(ValueError): self.append()

    def test_atomic_link_failure_leaves_unpublished_data(self):
        self.append()
        with patch.object(j.os, 'link', side_effect=OSError('synthetic failure')):
            with self.assertRaises(OSError): j.commit_data(self.job, self.digest, self.root)
        self.assertFalse(Path(self.value['output']).exists())
        self.assertTrue(Path(self.value['output']).with_suffix('.pending').exists())
        j.commit_data(self.job, self.digest, self.root)

    def test_stale_or_partial_output_cannot_commit(self):
        self.append(); Path(self.value['output']).write_text('{}')
        with self.assertRaises(ValueError): j.commit_data(self.job, self.digest, self.root)

    def test_large_instructions_are_losslessly_bounded(self):
        raw = ('Synthetic Unicode 🧪 policy line.\n' * 3000).encode('utf8')
        parts = j.instruction_parts(raw)
        self.assertEqual(raw, b''.join(parts))
        self.assertTrue(all(len(p) <= 12000 for p in parts))

    def test_preflight_preserves_recovery_and_frozen_caps(self):
        task = self.run / 'task.txt'; task.write_text('synthetic task')
        result = j.preflight(self.job, self.digest, task, self.root)
        self.assertGreaterEqual(result['recoveryBytes'], 16384)
        task.write_text('x' * 84000)
        with self.assertRaises(ValueError): j.preflight(self.job, self.digest, task, self.root)


class ReferenceCoverageTests(unittest.TestCase):
    def setUp(self):
        self.source = {'units': [{'id': 'synthetic-1', 'arabic': 'ABC DEF'}]}
        self.candidate = {'status': 'agent_complete', 'humanReview': 'unreviewed',
                          'units': [{'id': 'synthetic-1', 'arabic': 'ABC DEF', 'english': 'synthetic'}]}
        self.report = dict(version=1, kind='private-english-reference-comparison-v1', inputSha256='a'*64,
                           witnessId='synthetic', sourceUnitIds=['synthetic-1'],
                           units=[dict(unitId='synthetic-1', clauses=[dict(start=0,end=7,referenceStart=0,
                               referenceEnd=9,status='agreement',findingIds=[],note='Synthetic judgment')])],
                           findings=[], verdict='comparison-complete', limits=['Synthetic evidence only'])

    def validate(self):
        return c.validate_review(self.report, self.source, self.candidate, 'reference',
                                 input_sha256='a'*64, witness_id='synthetic')

    def test_coverage_does_not_change_candidate(self):
        before = copy.deepcopy(self.candidate)
        result = self.validate()
        self.assertFalse(result['candidateChanged']); self.assertEqual(before, self.candidate)

    def test_missing_arabic_suffix_rejected(self):
        self.report['units'][0]['clauses'][0]['end'] = 6
        with self.assertRaises(ValueError): self.validate()

    def test_unaccounted_difference_rejected(self):
        self.report['units'][0]['clauses'][0]['status'] = 'difference'
        with self.assertRaises(ValueError): self.validate()

    def test_reference_omission_is_distinct_from_unavailable(self):
        clause = self.report['units'][0]['clauses'][0]
        clause.update(status='reference-omission', referenceStart=None, referenceEnd=None)
        self.validate()
        clause['status'] = 'unavailable'
        with self.assertRaises(ValueError): self.validate()
        self.report['verdict'] = 'hold'; self.validate()

    def test_material_finding_remains_pending(self):
        self.report['findings'] = [dict(id='f1',unitId='synthetic-1',start=0,end=3,severity='material',
                                      detail='Synthetic difference',arabicBasis='Synthetic source',recommendedAction='Adjudicate')]
        clause = self.report['units'][0]['clauses'][0]; clause.update(status='difference',findingIds=['f1'])
        self.assertEqual(['f1'], self.validate()['materialFindingIds'])


if __name__ == '__main__': unittest.main()
