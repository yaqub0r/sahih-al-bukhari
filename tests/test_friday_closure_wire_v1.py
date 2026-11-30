import copy,unittest
from scripts import friday_closure_wire_v1 as wire

class ClosureWireTests(unittest.TestCase):
    def sample(self):
        return {'reports':[{'unitId':'synthetic-'+str(i),'nineDecisions':[['pass','A distinct synthetic reason '+str(i)]for _ in range(9)],'completeOriginalVerdict':'HOLD'if i==0 else'PASS','limits':['Synthetic only; no admission.']}for i in range(12)],'literalObjects':[{'ct':[0,[]]},{'cs':1},{'cv':0}],'numbers':[0,0.0,False,True,None]}
    def test_complete_roundtrip_and_reduction(self):
        original=self.sample();before=copy.deepcopy(original);packed=wire.pack(original)
        self.assertEqual(wire.encoded(wire.unpack(packed)),wire.encoded(original));self.assertEqual(original,before)
        self.assertLess(len(wire.encoded(packed)),len(wire.encoded(original)))
    def test_reserved_literal_objects_and_json_scalars(self):
        for original in ({'ct':[0,[]]},{'cs':0},{'cv':0},[],{},None,True,1,1.0,'plain synthetic text'):
            self.assertEqual(wire.encoded(wire.unpack(wire.pack(original))),wire.encoded(original))
    def mutate(self,fn):
        inner=wire.context.unpack(wire.pack(self.sample()));fn(inner)
        with self.assertRaises((ValueError,AssertionError)):wire.unpack(wire.context.pack(inner))
    def test_missing_or_extra_outer_fields(self):
        self.mutate(lambda v:v.update(extra=True));self.mutate(lambda v:v.pop('kind'))
    def test_invalid_schema_columns(self):
        self.mutate(lambda v:v['schemas'][0].append(v['schemas'][0][0]))
        self.mutate(lambda v:v['schemas'][0].append(1))
    def test_unused_schema_rejected(self):
        self.mutate(lambda v:v['schemas'].append(['unusedSyntheticColumn']))
    def test_bad_object_index_and_arity(self):
        for row in ([True,[]],[0.0,[]],[-1,[]],[9999,[]],[0,[]],[0,{},'extra']):
            self.mutate(lambda v,row=row:v.update(value={'ct':row}))
    def test_non_json_inputs_rejected(self):
        for original in ({1:'bad'},(1,2),{'x':object()},float('nan')):
            with self.assertRaises((ValueError,AssertionError)):wire.pack(original)

    def test_non_json_wire_literals_rejected(self):
        for bad in ((1,2),{1:'coerced key'},float('nan'),float('inf')):
            packed=wire.pack(None);packed['value']['value']=bad
            with self.assertRaises((ValueError,AssertionError)):wire.unpack(packed)

    def test_shared_containers_and_malformed_references(self):
        repeated=[['pass','A complete independently supplied synthetic reason']]*9
        original={'rows':[{'completeChecks':repeated,'original':True}for _ in range(20)]}
        packed=wire.pack(original);inner=wire.context.unpack(packed)
        self.assertTrue(inner['shared']);self.assertEqual(wire.unpack(packed),original)
        for bad in (True,0.0,-1,999999):
            altered=copy.deepcopy(inner);altered['value']={'cv':bad}
            with self.assertRaises((ValueError,AssertionError)):wire.unpack(wire.context.pack(altered))
        for rows in ([{'cv':0}],[{'cv':1},[]],[[]]):
            altered={'kind':inner['kind'],'schemas':[],'shared':rows,'value':None}
            with self.assertRaises((ValueError,AssertionError)):wire.unpack(wire.context.pack(altered))

if __name__=='__main__':unittest.main()
