"""Synthetic, public regressions for the closure diagnostic recovery producer."""
import ast
from pathlib import Path
import unittest
from scripts import review_host_v3 as host

ROOT=Path(__file__).resolve().parents[1]

def assignment(tree,name):
    return next(n for n in ast.walk(tree)if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id==name for t in n.targets))

class ClosureJobRecoveryTests(unittest.TestCase):
    def test_only_transport_wording_changes(self):
        old=ast.parse((ROOT/'scripts/friday_audit_jobs_v15.py').read_text('utf8'))
        new=ast.parse((ROOT/'scripts/friday_audit_jobs_v16.py').read_text('utf8'))
        old.body[0]=new.body[0]
        for name in ('COMMON','task'):
            assignment(old,name).value=assignment(new,name).value
        self.assertEqual(ast.dump(old),ast.dump(new))
        common=assignment(new,'COMMON').value.value
        self.assertIn('No authored diagnostics',common)
        self.assertIn('errors and the manifest',common)
        self.assertIn('unchanged 2000-byte diagnostic cap',common)

    def test_new_task_still_satisfies_actual_opaque_capture_guard(self):
        tree=ast.parse((ROOT/'scripts/friday_audit_jobs_v16.py').read_text('utf8'))
        job=dict(path='D:/synthetic/job.json',sha256='a'*64,bytes=1234)
        env=dict(job=job,role='structure-audit-closure',h=host,input_ref=dict(path='input',sha256='b'*64,bytes=1),launch=dict(path='launch',sha256='c'*64,bytes=1),count=4,views=[b'x'],PYTHON='python')
        task=eval(compile(ast.Expression(assignment(tree,'task').value),'<actual jobs16 task>','eval'),env)
        frozen=ast.parse((ROOT/'scripts/review_host_v3.py').read_text('utf8'))
        guard=next(n.args[0]for n in ast.walk(frozen)if isinstance(n,ast.Call)and len(n.args)>1 and isinstance(n.args[1],ast.Constant)and n.args[1].value=='local task must pin the visible opaque job')
        accepts=lambda text,ref=job:eval(compile(ast.Expression(guard),'<actual H3 opaque guard>','eval'),dict(task=text,job_ref=ref))
        self.assertTrue(accepts(task))
        self.assertIn('bytes=1234',task)
        self.assertIn('no text()/notify()',task)
        self.assertFalse(accepts('Follow the private job.\n'+task.split('\n',1)[1]))
        self.assertFalse(accepts(task,{**job,'sha256':'f'*64}))
        self.assertFalse(accepts(task,{**job,'path':'D:/synthetic/another.json'}))

if __name__=='__main__':unittest.main()
