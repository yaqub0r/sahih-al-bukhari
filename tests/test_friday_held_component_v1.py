import copy
import unittest
from scripts import friday_held_component_v1 as held


class HeldComponentTests(unittest.TestCase):
    def setUp(self):
        self.plan={'path':'synthetic/plan.json','sha256':'0'*64,'bytes':1}
        self.ref={'path':'synthetic/held.json','sha256':'1'*64,'bytes':2}
        self.batch={'id':'batch-1','ownedUnitIds':['unit-a','unit-b'],'contextUnitIds':['heading-a']}
        self.checks=[f'dimension-{i}'for i in range(9)]
        rows=[{'unitId':uid,'dimensions':[['pass','Specific synthetic judgment.']for _ in range(9)]}for uid in ['unit-a','unit-b','heading-a']]
        rows[1]['dimensions'][2]=['hold','The second synthetic unit needs a correction.']
        self.report=dict(version=11,kind='private-friday-audit-partial-v11',plan=self.plan,batchId='batch-1',ownedUnitIds=self.batch['ownedUnitIds'],contextUnitIds=self.batch['contextUnitIds'],checks=self.checks,judgments=rows,findings=[dict(id='batch-1-f1',unitId='unit-b',reportId='r1',status='hold',detail='Specific synthetic defect.')],agentFixableHolds=['The defect in unit-b must be resolved.'],verdict='PARTIAL_HOLD',limits=['Synthetic fixture; no actual admission.'])
        self.scope=dict(report=self.ref,heldDimensions=[['unit-b',2]],holdFindingIds=['batch-1-f1'],globalHoldMappings=[dict(index=0,unitIds=['unit-b'],reason='Independent synthetic localization.')],disposition='scoped',reason='All original held fields considered.')
        self.source={'units':[{'id':'heading-a','contextIds':[]},{'id':'unit-a','contextIds':['heading-a']},{'id':'unit-b','contextIds':['heading-a']}]}
        self.semantic={}

    def inspect(self,report=None):
        return held.inspect(self.report if report is None else report,plan_ref=self.plan,batch=self.batch,checks=self.checks)

    def candidates(self,scope=None):
        return held.scoped_candidates(self.scope if scope is None else scope,self.inspect(),report_ref=self.ref,source=self.source,semantic_dependencies=self.semantic)

    def test_preserves_original_hold_and_exact_passed_row(self):
        original=copy.deepcopy(self.report)
        candidates=self.candidates();rows=held.retained_rows(self.report,candidates)
        self.assertEqual(candidates['retainedOwnedUnitIds'],['unit-a'])
        self.assertEqual(candidates['affectedOwnedUnitIds'],['unit-b'])
        self.assertEqual(rows['judgments'],[{'originalJudgmentIndex':0,'judgment':self.report['judgments'][0]}])
        self.assertEqual(self.report,original)
        self.assertEqual(rows['originalVerdict'],'PARTIAL_HOLD')
        self.assertFalse(rows['admissionComplete'])

    def test_context_global_hold_blocks_all_dependent_owners(self):
        scope=copy.deepcopy(self.scope);scope['globalHoldMappings'][0]['unitIds']=['heading-a']
        self.assertEqual(self.candidates(scope)['retainedOwnedUnitIds'],[])

    def test_context_only_hold_is_preserved_and_scoped(self):
        self.report['judgments'][1]['dimensions'][2]=['pass','Specific resolved synthetic judgment.']
        self.report['judgments'][2]['dimensions'][3]=['hold','Synthetic governing context issue.']
        self.report['findings']=[]
        self.scope['heldDimensions']=[['heading-a',3]];self.scope['holdFindingIds']=[]
        self.scope['globalHoldMappings'][0]['unitIds']=['heading-a']
        self.assertEqual(self.candidates()['affectedOwnedUnitIds'],['unit-a','unit-b'])

    def test_transitive_owner_dependency_cannot_be_retained(self):
        self.source['units'][1]['contextIds']=['unit-b']
        self.assertEqual(self.candidates()['retainedOwnedUnitIds'],[])
        self.source['units'][1]['contextIds']=['heading-a']
        self.semantic={'unit-a':['unit-b']}
        self.assertEqual(self.candidates()['retainedOwnedUnitIds'],[])

    def test_missing_transitive_context_and_omitted_original_context_rejected(self):
        self.source['units'].append({'id':'missing-context','contextIds':[]})
        self.source['units'][0]['contextIds']=['missing-context']
        with self.assertRaises(ValueError):self.candidates()
        for row in self.source['units']:row['contextIds']=[]
        with self.assertRaises(ValueError):self.candidates()

    def test_rejects_omitted_global_hold_and_wrong_acknowledgments(self):
        for key,value in [('globalHoldMappings',[]),('heldDimensions',[]),('holdFindingIds',[]),('disposition','hold')]:
            with self.subTest(key=key):
                scope=copy.deepcopy(self.scope);scope[key]=value
                with self.assertRaises(ValueError):self.candidates(scope)

    def test_rejects_malformed_or_relabelled_original(self):
        changes=[('version',11.0),('verdict','PARTIAL_PASS'),('agentFixableHolds',[]),('judgments',self.report['judgments'][:-1]),('limits',[])]
        for key,value in changes:
            with self.subTest(key=key):
                report=copy.deepcopy(self.report);report[key]=value
                with self.assertRaises(ValueError):self.inspect(report)
        report=copy.deepcopy(self.report);report['plan']['bytes']=1.0
        with self.assertRaises(ValueError):self.inspect(report)

    def test_rejects_untyped_unknown_or_unordered_scope(self):
        for index,ids in [(0.0,['unit-b']),(0,['unknown']),(0,[]),(0,['unit-b','unit-b']),(0,['heading-a','unit-b'])]:
            with self.subTest(index=index,ids=ids):
                scope=copy.deepcopy(self.scope);scope['globalHoldMappings'][0].update(index=index,unitIds=ids)
                with self.assertRaises(ValueError):self.candidates(scope)
        scope=copy.deepcopy(self.scope);scope['heldDimensions']=[['unit-b',2.0]]
        with self.assertRaises(ValueError):self.candidates(scope)


if __name__=='__main__':unittest.main()
