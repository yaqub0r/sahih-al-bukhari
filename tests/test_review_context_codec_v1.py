"""Synthetic lossless-context and graph transport boundary regressions."""
import copy
import json
import unittest
from scripts import review_context_codec_v1 as c
from scripts import review_graph_codec_v1 as g

class ContextTransportTests(unittest.TestCase):
 def payload(self):
  return {'z':['last repeated synthetic reason '*4]*2,'a':['first repeated synthetic reason '*4]*2,
   'governingSource':{'units':[{'id':'synthetic-a','arabic':'س','contextIds':[]},{'id':'synthetic-b','arabic':'س','contextIds':['synthetic-a'],'extra':True}],
                      'exclusions':[{'start':1,'end':2,'reason':'synthetic furniture'},{'start':3,'end':4,'reason':'synthetic furniture'}]},
   'governingHeadingEnglish':[{'id':'synthetic-a','english':'Synthetic heading','arabic':'س'}],
   'relevantLedger':{'identities':[{'id':'synthetic-name','english':'Synthetic Name','arabicForms':['س'], 'renderings':[{'arabic':'س','english':'Synthetic Name'}]}],'decisions':[]}}
 def test_serialized_inverse_and_insertion_order(self):
  value=self.payload();packed=c.pack(value)
  self.assertEqual(c.unpack(json.loads(json.dumps(packed,sort_keys=True))),value)
  self.assertEqual(c.pack(json.loads(json.dumps(value,sort_keys=True))),packed)
 def test_all_fields_and_optional_schema_retained(self):
  value=self.payload();self.assertEqual(c.unpack(c.pack(value)),value)
  self.assertEqual(c.untable(c.table([{}, {'x':None}, {'x':False}])),[{}, {'x':None}, {'x':False}])
 def test_unused_string_rejected(self):
  value=c.pack(self.payload());value['strings'].append('hidden extra evidence')
  with self.assertRaises(ValueError):c.unpack(value)
 def test_bool_string_index_rejected(self):
  value=c.pack({'x':['repeat this synthetic sentence twice']*2});value['value']['x'][0]={'cs':True}
  with self.assertRaises(ValueError):c.unpack(value)
 def test_reserved_collision_pack_rejected(self):
  with self.assertRaises(ValueError):c.pack({'x':{'cs':0},'y':['repeat this synthetic sentence twice']*2})
 def test_identity_labels_are_not_shared_mutable_constants(self):
  value=c.pack(self.payload());value['identityColumns'][0]='tampered'
  self.assertEqual(g.IDENTITY_COLUMNS[0],'id')
  with self.assertRaises(ValueError):c.unpack(value)
 def test_unused_or_malformed_table_schema_rejected(self):
  cases=[{'kind':'exact-context-record-table-v1','schemas':[['a']],'rows':[]},
   {'kind':'exact-context-record-table-v1','schemas':[[7]],'rows':[[0,['x']]]},
   {'kind':'exact-context-record-table-v1','schemas':[['a']],'rows':[[True,['x']]]},
   {'kind':'exact-context-record-table-v1','schemas':[['a']],'rows':[[0,[]]]}]
  for value in cases:
   with self.subTest(value=value),self.assertRaises(ValueError):c.untable(value)
 def test_graph_empty_collection_columns_do_not_hide_data(self):
  value=g.pack_graph({'version':2,'units':[]})
  value['graphTable']['rowColumns']['edges']=['hidden']
  with self.assertRaises(ValueError):g.unpack_graph(value)
 def test_graph_empty_array_and_integer_version_required(self):
  for change in ('bool','dict'):
   value=g.pack_graph({'version':2,'units':[]})
   if change=='bool':value['graphTable']['version']=True
   else:value['graphTable']['units']={}
   with self.subTest(change=change),self.assertRaises(ValueError):g.unpack_graph(value)
 def test_graph_nonempty_schema_inverse(self):
  unit={'id':'synthetic-unit','sha256':'0'*64,'status':'complete','note':'Synthetic note','segments':[], 'nodes':[], 'edges':[], 'paths':[], 'reports':[], 'extra':{'flag':False}}
  value={'version':2,'units':[unit]};self.assertEqual(g.unpack_graph(g.pack_graph(value)),value)

if __name__=='__main__':unittest.main()
