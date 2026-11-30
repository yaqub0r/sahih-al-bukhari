"""One anonymous-practice attribution proposal; no identity inference or old-edge edits."""
import copy
from scripts.reference_comparison_v1 import closed,need,text
from scripts import hadith_structure_v2 as h2
UNIT='bukhari-l005411'
FINDING='batch-8-hold-5411'
ATTRIBUTION_WINDOW=(240,258)


def propose(review,source,graph,ledger,*,input_sha256):
    h2.validate(source,graph,ledger)
    closed(review,'version kind inputSha256 unitId disposition reason sourceAnchors replacement verdict limits')
    need(type(review['version'])is int and review['version']==1 and review['kind']=='private-anonymous-attribution-proposal-v1' and review['inputSha256']==input_sha256 and review['unitId']==UNIT,'exact proposal identity')
    need(review['disposition']in ('retain','extend','hold'),'honest disposition');text(review['reason'])
    source_unit=next(u for u in source['units']if u['id']==UNIT);before=next(u for u in graph['units']if u['id']==UNIT)
    need(type(review['sourceAnchors'])is list and review['sourceAnchors'],'exact source anchors')
    for row in review['sourceAnchors']:
        closed(row,'start end arabic');a,z=row['start'],row['end']
        need(type(a)is int and type(z)is int and 0<=a<z<=len(source_unit['arabic']) and source_unit['arabic'][a:z]==row['arabic'],'literal source anchor')
    candidate=copy.deepcopy(graph)
    if review['disposition']=='extend':
        after=review['replacement'];need(type(after)is dict and set(after)==set(before),'complete exact unit schema')
        for key in before:
            if key not in ('nodes','edges','paths','reports','status','note'):need(after[key]==before[key],'protected unit field')
        for collection in ('nodes','edges','paths'):
            need(type(after[collection])is list and len(after[collection])==len(before[collection])+1 and after[collection][:-1]==before[collection],'append one item only; preserve all original topology')
        node,edge,path=(after[key][-1]for key in ('nodes','edges','paths'))
        need(node['kind']=='gap' and node['status']=='unresolved' and node['nameId']is None and node['start']is None and node['end']is None,'unknown source stays anonymous; no invented physical name')
        need(edge['from']=='n6' and edge['to']==node['id'] and edge['mode']=='uncertain','bounded Ibn Abbas-to-anonymous-source proposal')
        need(type(edge['start'])is int and type(edge['end'])is int and ATTRIBUTION_WINDOW[0]<=edge['start']<edge['end']<=ATTRIBUTION_WINDOW[1],'single disputed attribution occurrence only')
        need(any(row['start']==edge['start'] and row['end']==edge['end'] for row in review['sourceAnchors']),'new relation has its own exact literal source anchor')
        need(path['kind']=='embedded' and path['nodeIds']==['n6',node['id']] and path['edgeIds']==[edge['id']] and path['status']=='uncertain','one separate uncertain embedded path')
        need(type(after['reports'])is list and len(after['reports'])==len(before['reports'])==1,'preserve sole report')
        old_report,new_report=before['reports'][0],after['reports'][0]
        need(set(old_report)==set(new_report),'closed report')
        for key in old_report:
            if key not in ('pathIds','status','note'):need(new_report[key]==old_report[key],'protected report field')
        need(new_report['pathIds']==old_report['pathIds']+[path['id']] and new_report['status']=='uncertain' and after['status']=='uncertain','retain primary path and propagate new uncertainty')
        for value in (node['note'],edge['note'],path['note'],new_report['note'],after['note']):text(value)
        candidate['units']=[copy.deepcopy(after)if u['id']==UNIT else u for u in candidate['units']]
    else:need(review['replacement']is None,'retain/hold cannot mutate')
    need(review['verdict']in ('revision-complete','hold') and (review['verdict']!='revision-complete' or review['disposition']!='hold'),'honest held verdict')
    need(type(review['limits'])is list and review['limits'],'honest limits')
    for value in review['limits']:text(value)
    h2.validate(source,candidate,ledger)
    return candidate,dict(changedUnitIds=[UNIT]if candidate!=graph else [],held=review['verdict']=='hold' or review['disposition']=='hold',sourceQaComplete=False,bilingualAuditComplete=False,publicationAuthorized=False)
