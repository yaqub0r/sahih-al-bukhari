"""Pure lossless graph and identity tables; no semantic admission authority."""
import collections
import copy
COLLECTIONS = ['segments','nodes','edges','paths','reports']
UNIT_FIELDS = ['id','sha256','status','note']
IDENTITY_COLUMNS = ['id','english','arabicForms','additionalEnglishLabels','renderings']
RENDERING_COLUMNS = ['arabicFormsIndex','englishLabelsIndex']
def need(ok,message):
    if not ok: raise ValueError(message)
def closed(value,keys):
    need(type(value) is dict and set(value)==set(keys),'closed codec object')

def pack_graph(graph):
 closed(graph,['version','units']);need(type(graph['version'])is int and graph['version']in (1,2) and type(graph['units'])is list,'strict graph envelope');cols={key:sorted(next((unit[key][0].keys()for unit in graph['units']if unit[key]), []))for key in COLLECTIONS}
 for u in graph['units']:
  need(set(UNIT_FIELDS+COLLECTIONS)<=set(u),'complete graph unit fields required')
  for key in COLLECTIONS:
   for row in u[key]:need(set(row)==set(cols[key]),'nonuniform graph row schema')
 table=dict(version=graph['version'],unitColumns=UNIT_FIELDS+COLLECTIONS+['extras'],rowColumns=cols,units=[[*[u[k]for k in UNIT_FIELDS],*[[[r[k]for k in cols[c]]for r in u[c]]for c in COLLECTIONS],{k:v for k,v in u.items()if k not in UNIT_FIELDS and k not in COLLECTIONS}]for u in graph['units']])
 counts=collections.Counter()
 def count(v):
  if type(v)is str:counts[v]+=1
  elif type(v)is list:
   for x in v:count(x)
  elif type(v)is dict:
   for x in v.values():count(x)
 count(table);strings=[s for s,n in counts.items()if n>1 and len(s)>12];index={s:i for i,s in enumerate(strings)}
 def enc(v):
  if type(v)is str and v in index:return {'s':index[v]}
  if type(v)is list:return [enc(x)for x in v]
  if type(v)is dict:return {k:enc(x)for k,x in v.items()}
  return v
 result=dict(version=1,kind='lossless-full-graph-table-v1',strings=strings,graphTable=enc(table));need(unpack_graph(result)==graph,'exact full graph inverse required');return result

def unpack_graph(value):
 closed(value,['version','kind','strings','graphTable']);need(type(value['version'])is int and value['version']==1 and value['kind']=='lossless-full-graph-table-v1','graph codec version');strings=value['strings'];need(type(strings)is list and all(type(s)is str for s in strings)and len(set(strings))==len(strings),'unique exact string dictionary')
 used=set()
 def dec(v):
  if type(v)is dict and set(v)=={'s'}:
   need(type(v['s'])is int and 0<=v['s']<len(strings),'valid graph string reference');used.add(v['s']);return strings[v['s']]
  if type(v)is list:return [dec(x)for x in v]
  if type(v)is dict:return {k:dec(x)for k,x in v.items()}
  return v
 table=dec(value['graphTable']);need(used==set(range(len(strings))),'all graph dictionary strings used');closed(table,['version','unitColumns','rowColumns','units']);need(type(table['version'])is int and table['version']in (1,2) and type(table['units'])is list and type(table['rowColumns'])is dict and table['unitColumns']==UNIT_FIELDS+COLLECTIONS+['extras']and set(table['rowColumns'])==set(COLLECTIONS),'exact graph column contract');units=[]
 for key in COLLECTIONS:
  cols=table['rowColumns'][key];need(type(cols)is list and all(type(k)is str for k in cols) and len(cols)==len(set(cols)),'strict graph columns')
  need(any(type(row)is list and len(row)==10 and bool(row[4+COLLECTIONS.index(key)]) for row in table['units']) or cols==[],'unused collection columns forbidden')
 for row in table['units']:
  need(type(row)is list and len(row)==10,'exact graph unit row');u=dict(zip(UNIT_FIELDS,row[:4]));extras=row[-1];need(type(extras)is dict and not set(extras)&set(UNIT_FIELDS+COLLECTIONS),'graph extras collision')
  for i,key in enumerate(COLLECTIONS):
   cols=table['rowColumns'][key];need(type(cols)is list and all(type(key)is str for key in cols) and len(cols)==len(set(cols)),'unique graph fields');rows=row[4+i];need(type(rows)is list,'graph rows required');u[key]=[]
   for fields in rows:need(type(fields)is list and len(fields)==len(cols),'exact graph field count');u[key].append(dict(zip(cols,fields)))
  u.update(extras);units.append(u)
 return dict(version=table['version'],units=units)

def pack_identities(facts):
 rows=[]
 for z in facts:
  closed(z,['id','english','arabicForms','renderings']);need(type(z['arabicForms'])is list and type(z['renderings'])is list,'full identity lists');labels=[z['english']]
  for q in z['renderings']:
   closed(q,['arabic','english']);need(q['arabic']in z['arabicForms'],'registered exact form')
   if q['english']not in labels:labels.append(q['english'])
  rows.append([z['id'],z['english'],copy.deepcopy(z['arabicForms']),labels[1:],[[z['arabicForms'].index(q['arabic']),labels.index(q['english'])]for q in z['renderings']]])
 need(unpack_identities(rows)==facts,'all full identity facts exact inverse');return rows

def unpack_identities(rows):
 need(type(rows)is list,'identity rows list');facts=[];used=set()
 for z in rows:
  need(type(z)is list and len(z)==5,'exact five identity columns');ident,en,forms,extra,pairs=z;need(type(ident)is str and ident not in used and type(en)is str and type(forms)is list and all(type(a)is str for a in forms)and type(extra)is list and all(type(a)is str for a in extra)and type(pairs)is list,'exact full identity types');used.add(ident);labels=[en]+extra;need(len(set(labels))==len(labels),'unique canonical/additional English labels');render=[];first=[]
  for q in pairs:
   need(type(q)is list and len(q)==2 and all(type(i)is int for i in q)and 0<=q[0]<len(forms)and 0<=q[1]<len(labels),'strict nonbool bounded rendering indices');need(forms.index(forms[q[0]])==q[0],'canonical exact form index');render.append(dict(arabic=forms[q[0]],english=labels[q[1]]))
   if q[1]>0 and q[1]not in first:first.append(q[1])
  need(first==list(range(1,len(labels))),'every additional label used in first-appearance order')
  facts.append(dict(id=ident,english=en,arabicForms=copy.deepcopy(forms),renderings=render))
 return facts
