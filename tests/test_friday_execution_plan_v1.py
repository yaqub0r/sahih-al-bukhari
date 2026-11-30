"""Pure execution-scope and task/capture interface regressions; synthetic data only."""
import ast
import copy
import hashlib
from pathlib import Path
import unittest
from scripts import friday_execution_plan_v1 as execution

ROOT=Path(__file__).resolve().parents[1]

class ExecutionPlanTests(unittest.TestCase):
    def setUp(self):
        self.rows=[dict(id=f'batch-{i}',mode='historical' if i<=5 else 'fresh',ownedUnitIds=[f'u{i}a',f'u{i}b'],contextUnitIds=['context'])for i in range(1,15)]
        self.affected=dict(id='batch-8',mode='fresh',ownedUnitIds=['u8b'],contextUnitIds=['context','governing'])
        self.views={'batch-6':[b'{"complete":true}\n'],'batch-8':[b'{"complete":"synthetic"}\n']}

    def test_modes_ownership_commitments_and_no_aliases(self):
        original=copy.deepcopy(self.rows)
        rows,scopes=execution.derive(self.rows,self.affected,self.views)
        self.assertEqual([r['mode']for r in rows],['historical']*5+['fresh','previous','held-composite']+['previous']*6)
        self.assertEqual(self.rows,original)
        self.assertEqual([r['ownedUnitIds']for r in rows],[r['ownedUnitIds']for r in original])
        self.assertEqual(scopes[1]['retainedOwnedUnitIds'],['u8a'])
        for scope in scopes:
            raw=self.views[scope['batchId']][0]
            self.assertEqual(scope['views'],[dict(sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))])
            self.assertEqual(scope['semanticViewBytes'],execution.measure([raw]))
        scopes[1]['contextUnitIds'].append('changed');rows[0]['ownedUnitIds'].append('changed')
        self.assertEqual(self.rows,original);self.assertEqual(self.affected['contextUnitIds'],['context','governing'])

    def test_raw_below_cap_physical_above_is_rejected(self):
        self.views['batch-6']=[b'x'*47999,b'y'*47999]
        self.assertLess(sum(map(len,self.views['batch-6'])),96000)
        self.assertGreater(execution.measure(self.views['batch-6']),96000)
        with self.assertRaisesRegex(ValueError,'exceeds cap'):execution.derive(self.rows,self.affected,self.views)

    def test_invalid_owner_mode_view_and_scope(self):
        mutations=[lambda r,a,v:r.pop(),lambda r,a,v:r.reverse(),lambda r,a,v:r[6].update(mode='previous'),lambda r,a,v:a.update(ownedUnitIds=['unowned']),lambda r,a,v:a.update(ownedUnitIds=['u8a','u8b']),lambda r,a,v:a.update(contextUnitIds=['u8b']),lambda r,a,v:a.update(contextUnitIds=['context','context']),lambda r,a,v:v.update({'batch-6':[b'x'*48001]}),lambda r,a,v:v.update({'batch-6':['text']}),lambda r,a,v:v.update({'batch-8':[]}),lambda r,a,v:v.update({'batch-7':[b'x']})]
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                rows,affected,views=copy.deepcopy((self.rows,self.affected,self.views));mutate(rows,affected,views)
                with self.assertRaises((ValueError,TypeError,KeyError)):execution.derive(rows,affected,views)

    def test_prepared_task_matches_frozen_opaque_capture_grammar(self):
        # Evaluate the actual task expression against the actual frozen host guard.
        # This protects the public preparation/capture interface without private engines.
        source=ast.parse((ROOT/'scripts/friday_audit_jobs_v15.py').read_text('utf8'))
        task=next(n for n in ast.walk(source)if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='task'for t in n.targets))
        from scripts import review_host_v3 as host
        job=dict(path='D:/synthetic/job.json',sha256='a'*64,bytes=10)
        env=dict(job=job,role='structure-audit-context',h=host,input_ref=dict(path='input',sha256='b'*64,bytes=1),launch=dict(path='launch',sha256='c'*64,bytes=1),count=4,views=[b'x'],PYTHON='python')
        prepared=eval(compile(ast.Expression(task.value),'<actual jobs15 task>','eval'),env)
        host_ast=ast.parse((ROOT/'scripts/review_host_v3.py').read_text('utf8'))
        guard=next(n.args[0]for n in ast.walk(host_ast)if isinstance(n,ast.Call)and len(n.args)>1 and isinstance(n.args[1],ast.Constant)and n.args[1].value=='local task must pin the visible opaque job')
        accepts=lambda text,ref=job:eval(compile(ast.Expression(guard),'<frozen H3 opaque guard>','eval'),dict(task=text,job_ref=ref))
        self.assertTrue(accepts(prepared))
        self.assertFalse(accepts('Follow the private job.\n'+prepared.split('\n',1)[1]))
        self.assertFalse(accepts(prepared,{**job,'sha256':'d'*64}))
        self.assertFalse(accepts(prepared,{**job,'path':'D:/synthetic/other.json'}))
        self.assertFalse(accepts('\n'+prepared))

if __name__=='__main__':unittest.main()
