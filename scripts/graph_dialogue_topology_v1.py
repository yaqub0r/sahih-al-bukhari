"""Bounded immutable topology proposals for the held Friday dialogue unit.

This validates edit scope and structure, never semantic resolution or admission.
"""
import copy,json
from scripts.reference_comparison_v1 import closed,need,text
from scripts import hadith_structure_v2 as h2

UNIT='bukhari-l005334'
FINDINGS=('qa-dialogue-question-source','qa-answer-direction')
REMOVE={('nodes','n6'),('edges','e5'),('paths','p2')}
def same(a,b):return json.dumps(a,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)==json.dumps(b,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)

FIELDS={('edges','e6'):{'from','to','note'},('paths','p3'):{'nodeIds','note'},
 ('reports','r1'):{'pathIds','note'},('unit',UNIT):{'note'}}

def propose(review,source,graph,ledger,*,input_sha256,original_findings):
 h2.validate(source,graph,ledger)
 need([f['id']for f in original_findings]==list(FINDINGS) and all(f['unitId']==UNIT and f['status']=='hold'for f in original_findings),'exact authenticated dialogue holds')
 closed(review,'version kind inputSha256 unitId disposition reason sourceAnchors findingDecisions changes verdict limits')
 need(type(review['version'])is int and review['version']==1 and review['kind']=='private-bounded-dialogue-topology-v1' and review['inputSha256']==input_sha256 and review['unitId']==UNIT,'exact correction identity/input')
 need(review['disposition']in ('retain','repair','hold'),'honest disposition');text(review['reason'])
 old=next(u for u in graph['units']if u['id']==UNIT);src=next(u for u in source['units']if u['id']==UNIT)
 need(type(review['sourceAnchors'])is list and review['sourceAnchors'],'literal source basis')
 for anchor in review['sourceAnchors']:
  closed(anchor,'start end arabic');start,end=anchor['start'],anchor['end']
  need(type(start)is int and type(end)is int and 0<=start<end<=len(src['arabic']) and src['arabic'][start:end]==anchor['arabic'],'exact Arabic anchor')
 decisions=review['findingDecisions'];need(type(decisions)is list and len(decisions)==2,'every original hold')
 for row,finding in zip(decisions,original_findings):
  closed(row,'findingId disposition reason')
  need(row['findingId']==finding['id'] and row['disposition']in ('addressed','retain-for-qa','hold'),'explicit proposed finding accounting');text(row['reason'])
 need(type(review['changes'])is list,'explicit patch list')
 need(bool(review['changes'])==(review['disposition']=='repair'),'only a repair changes fields')
 candidate=copy.deepcopy(graph);unit=next(u for u in candidate['units']if u['id']==UNIT)
 used=set()
 for change in review['changes']:
  closed(change,'operation collection targetId field old new reason findingIds')
  collection,target,field=change['collection'],change['targetId'],change['field'];point=(collection,target,field)
  need(type(collection)is str and type(target)is str and (field is None or type(field)is str),'typed target')
  need(point not in used,'duplicate edit');used.add(point);text(change['reason'])
  need(type(change['findingIds'])is list and change['findingIds'] and len(change['findingIds'])==len(set(change['findingIds'])) and set(change['findingIds'])<=set(FINDINGS),'edit linked to actual held finding')
  if change['operation']=='remove':
   need((collection,target)in REMOVE and field is None and change['new']is None,'bounded removal only')
   rows=[r for r in old[collection]if r['id']==target];need(len(rows)==1 and same(change['old'],rows[0]),'exact complete old removed item')
   unit[collection]=[r for r in unit[collection]if r['id']!=target]
  else:
   need(change['operation']=='set' and (collection,target)in FIELDS and field in FIELDS[(collection,target)],'bounded field only')
   before=old if collection=='unit' else next(r for r in old[collection]if r['id']==target)
   after=unit if collection=='unit' else next(r for r in unit[collection]if r['id']==target)
   need(type(change['old'])is type(before[field]) and same(change['old'],before[field]) and type(change['new'])is type(change['old']) and change['new']!=change['old'],'exact typed old/new field')
   after[field]=copy.deepcopy(change['new'])
 # Source-bound occurrences cannot be merged, renumbered or borrowed for the answer.
 edge=next(e for e in unit['edges']if e['id']=='e6')
 need({edge['from'],edge['to']}=={'n5','n7'},'answer uses its own physical source occurrence')
 p3=next(p for p in unit['paths']if p['id']=='p3')
 need(p3['nodeIds']in (['n7','n5'],['n5','n7']),'bounded answer path')
 report=next(r for r in unit['reports']if r['id']=='r1')
 expected_paths=[pid for pid in next(r for r in old['reports']if r['id']=='r1')['pathIds']if any(p['id']==pid for p in unit['paths'])]
 need(report['pathIds']==expected_paths,'exact surviving report membership and order')
 need(review['verdict']in ('revision-complete','hold'),'honest verdict')
 held=review['disposition']=='hold' or any(r['disposition']=='hold'for r in decisions)
 need(review['verdict']!='revision-complete' or not held,'held revision cannot complete')
 need(type(review['limits'])is list and review['limits'],'honest limits')
 for limit in review['limits']:text(limit)
 h2.validate(source,candidate,ledger)
 need(all(a==b for a,b in zip(graph['units'],candidate['units'])if a['id']!=UNIT),'unchanged other units')
 return candidate,dict(changedUnitIds=[UNIT]if unit!=old else [],retainedUnitIds=[u['id']for u in graph['units']if u['id']!=UNIT],held=held or review['verdict']=='hold',proposedFindingDecisions=copy.deepcopy(decisions),sourceQaComplete=False,bilingualAuditComplete=False,publicationAuthorized=False)
