"""Lossless context tables and repeated strings; no semantic authority."""
import copy
from collections import Counter
from scripts import review_graph_codec_v1 as graph
need,closed=graph.need,graph.closed
PATHS=[('governingSource','units'),('governingSource','exclusions'),('governingHeadingEnglish',)]

def table(rows):
 need(type(rows)is list,'context table rows');schemas=[];values=[]
 for row in rows:
  need(type(row)is dict and all(type(k)is str for k in row),'literal context record')
  cols=sorted(row)
  if cols not in schemas:schemas.append(cols)
  values.append([schemas.index(cols),[copy.deepcopy(row[k])for k in cols]])
 return dict(kind='exact-context-record-table-v1',schemas=schemas,rows=values)

def untable(value):
 closed(value,['kind','schemas','rows']);need(value['kind']=='exact-context-record-table-v1','context table identity')
 schemas=value['schemas'];need(type(schemas)is list and type(value['rows'])is list,'table lists')
 for cols in schemas:need(type(cols)is list and all(type(k)is str for k in cols)and cols==sorted(set(cols)),'exact string columns')
 need(len({tuple(cols)for cols in schemas})==len(schemas),'unique schemas');used=[];rows=[]
 for row in value['rows']:
  need(type(row)is list and len(row)==2 and type(row[0])is int and 0<=row[0]<len(schemas)and type(row[1])is list and len(row[1])==len(schemas[row[0]]),'exact table arity')
  if row[0]not in used:used.append(row[0])
  rows.append(dict(zip(schemas[row[0]],copy.deepcopy(row[1]))))
 need(used==list(range(len(schemas))),'complete canonical table schema use');return rows

def pack(value):
 original=copy.deepcopy(value);value=copy.deepcopy(value)
 for path in PATHS:
  if path[0]not in value:continue
  parent=value
  for key in path[:-1]:parent=parent[key]
  parent[path[-1]]=table(parent[path[-1]])
 if 'relevantLedger'in value:value['relevantLedger']['identities']=graph.pack_identities(value['relevantLedger']['identities'])
 counts=Counter()
 def scan(v):
  if type(v)is str:counts[v]+=1
  elif type(v)is list:
   for x in v:scan(x)
  elif type(v)is dict:
   for key in sorted(v):scan(v[key])
 scan(value);strings=[s for s,n in counts.items()if n>1 and len(s)>12];indices={s:i for i,s in enumerate(strings)}
 def enc(v):
  if type(v)is str and v in indices:return {'cs':indices[v]}
  if type(v)is list:return [enc(x)for x in v]
  if type(v)is dict:return {k:enc(v[k])for k in sorted(v)}
  return v
 result=dict(version=1,kind='lossless-context-wire-v1',strings=strings,value=enc(value),identityColumns=list(graph.IDENTITY_COLUMNS),renderingColumns=list(graph.RENDERING_COLUMNS))
 need(unpack(result)==original,'exact context pack inverse');return result

def unpack(wire):
 closed(wire,['version','kind','strings','value','identityColumns','renderingColumns'])
 need(type(wire['version'])is int and wire['version']==1 and wire['kind']=='lossless-context-wire-v1','context codec identity')
 need(wire['identityColumns']==graph.IDENTITY_COLUMNS and wire['renderingColumns']==graph.RENDERING_COLUMNS,'exact context identity columns')
 strings=wire['strings'];need(type(strings)is list and all(type(s)is str for s in strings)and len(set(strings))==len(strings),'unique context string list');used=set()
 def dec(v):
  if type(v)is dict and set(v)=={'cs'}:
   i=v['cs'];need(type(i)is int and 0<=i<len(strings),'exact string index')
   used.add(i)
   return strings[i]
  if type(v)is list:return [dec(x)for x in v]
  if type(v)is dict:return {k:dec(x)for k,x in v.items()}
  return v
 value=dec(wire['value']);need(used==set(range(len(strings))),'complete string dictionary use')
 need(type(value)is dict,'context object')
 for path in PATHS:
  if path[0]not in value:continue
  parent=value
  for key in path[:-1]:parent=parent[key]
  parent[path[-1]]=untable(parent[path[-1]])
 if 'relevantLedger'in value:value['relevantLedger']['identities']=graph.unpack_identities(value['relevantLedger']['identities'])
 return value
