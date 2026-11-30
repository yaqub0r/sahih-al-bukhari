"""Derive exact executable review scopes from preserved owner boundaries."""
import copy
import hashlib
from scripts import review_job_v3 as j

def need(value,message):
 if not value:raise ValueError(message)

def measure(views):
 return sum(len(j.marker(raw).encode('utf8'))+j.marker(raw).count('\n')for raw in views)

def derive(batches,affected,fresh_views):
 need(type(batches)is list and [row['id']for row in batches]==[f'batch-{i}'for i in range(1,15)],'exact fourteen ordered owner batches')
 need(type(fresh_views)is dict and set(fresh_views)=={'batch-6','batch-8'},'exact two fresh executions')
 need(affected['id']=='batch-8' and affected['mode']=='fresh' and len(affected['ownedUnitIds'])==1,'one affected fresh owner')
 result=copy.deepcopy(batches);execution=[]
 for number,row in enumerate(result,1):
  need(row['mode']==('historical'if number<=5 else'fresh'),'actual inherited owner mode')
  row['mode']='historical'if number<=5 else'fresh'if number==6 else'held-composite'if number==8 else'previous'
  if number not in (6,8):continue
  fresh=row if number==6 else affected
  owned=fresh['ownedUnitIds'];context=fresh['contextUnitIds']
  need(type(owned)is list and owned and len(set(owned))==len(owned) and all(type(x)is str and x for x in owned),'ordered unique fresh owners')
  need(type(context)is list and len(set(context))==len(context) and not set(owned)&set(context) and all(type(x)is str and x for x in context),'disjoint complete fresh context')
  need([uid for uid in row['ownedUnitIds']if uid in owned]==owned,'fresh scope is ordered subset of original owner')
  views=fresh_views[row['id']]
  need(type(views)is list and views and all(type(v)is bytes and 0<len(v)<=48000 for v in views),'complete bounded serialized views')
  size=measure(views);need(size<=96000,'complete executable semantic scope exceeds cap')
  execution.append(dict(batchId=row['id'],ownedUnitIds=copy.deepcopy(owned),contextUnitIds=copy.deepcopy(context),retainedOwnedUnitIds=[uid for uid in row['ownedUnitIds']if uid not in owned],semanticViewBytes=size,semanticByteLimit=96000,measurement='review-job-v3-marked-utf8-plus-windows-crlf-v1',views=[dict(sha256=hashlib.sha256(v).hexdigest(),bytes=len(v))for v in views]))
 return result,execution
