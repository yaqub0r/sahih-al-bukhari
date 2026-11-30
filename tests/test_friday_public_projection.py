"""Pure synthetic current-Friday public boundary regression tests."""
import copy
import unittest
from scripts import friday_public_projection_v1 as p
from scripts import hadith_structure_v2 as h
from tests.test_hadith_structure_v2 import fixture

class FridayProjectionTests(unittest.TestCase):
 def setUp(self):
  self.source,self.graph,self.ledger=fixture()
  self.translation={'units':[{'id':'u','english':'Invented translated event.'}],'unresolved':[{'unitId':'u','publicSummary':'Synthetic translation caveat.'}]}
  self.audit={'verdict':'pass','checkedUnitIds':['u'],'checks':h.CHECKS,'findings':[],'limits':['Synthetic text; human-unreviewed.']}
 def project(self):return p.project(self.source,self.translation,self.graph,self.audit,{'u':1472},{'u':837})[0]
 def test_all_named_graph_fields_and_reciprocal_links_preserved(self):
  row=self.project();self.assertEqual(row['english'],self.translation['units'][0]['english'])
  self.assertEqual(row['isnad']['paths'],self.graph['units'][0]['paths'])
  self.assertEqual(row['isnad']['reciprocalCommunications'],self.graph['units'][0]['reciprocalCommunications'])
  self.assertEqual(row['humanReview'],'unreviewed');self.assertEqual(row['sourceOrdinal'],1472)
  self.assertEqual(row['uncertainties'],[{'reportId':None,'category':'translation','summary':'Synthetic translation caveat.'}])
 def test_private_extra_fields_never_cross_named_projection(self):
  unit=self.graph['units'][0]
  for collection in ('nodes','edges','segments','paths','reports','reciprocalCommunications'):
   for row in unit[collection]:row['privateEvidence']='synthetic private sentinel'
  self.assertNotIn('privateEvidence',repr(self.project()))
 def test_projected_nested_arrays_do_not_alias_private_graph(self):
  row=self.project();row['isnad']['paths'][0]['nodeIds'].append('public-mutation')
  row['isnad']['reciprocalCommunications'][0]['edgeIds'].append('public-mutation')
  self.assertNotIn('public-mutation',repr(self.graph))
 def test_missing_uncertainty_or_held_audit_blocks_projection(self):
  self.graph['units'][0]['reports'][0]['status']='uncertain'
  with self.assertRaises(ValueError):self.project()
  self.audit['findings']=[{'id':'synthetic-finding','unitId':'u','reportId':'r','status':'human-only','detail':'Synthetic chain uncertainty.'}]
  self.assertEqual(self.project()['uncertainties'][-1]['summary'],'Synthetic chain uncertainty.')
  self.audit['verdict']='hold'
  with self.assertRaises(ValueError):self.project()
 def test_order_drift_blocks_projection(self):
  self.translation['units'][0]['id']='other'
  with self.assertRaises(ValueError):self.project()
 def test_unknown_safe_caveat_is_preserved_verbatim(self):
  values=['Text-only synthetic evidence.','A newly discovered synthetic caveat must remain.']
  self.assertEqual(p.public_limits(values),values)
  self.assertIsNot(p.public_limits(values),values)
 def test_private_limit_holds_instead_of_being_dropped(self):
  for value in ['See .runtime/private.json','See D:/private/evidence.json','See /root/worker','hash '+('a'*64),'file://private/evidence']:
   with self.subTest(value=value),self.assertRaises(ValueError):p.public_limits(['Safe caveat.',value])

if __name__=='__main__':unittest.main()
