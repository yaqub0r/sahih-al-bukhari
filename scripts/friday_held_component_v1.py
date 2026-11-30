"""Inspect honest held reports and scoped component candidates; never create a PASS report.

Actual capture, independent scope authorship, current material equality and fresh
replacement reviews are mandatory caller gates. This module grants no admission.
"""
import copy,json
from scripts.reference_comparison_v1 import closed,need,text


def same(a,b):return json.dumps(a,sort_keys=True,separators=(',',':'),allow_nan=False)==json.dumps(b,sort_keys=True,separators=(',',':'),allow_nan=False)

def inspect(review,*,plan_ref,batch,checks):
    closed(review,'version kind plan batchId ownedUnitIds contextUnitIds checks judgments findings agentFixableHolds verdict limits')
    need(type(review['version'])is int and review['version']==11 and review['kind']=='private-friday-audit-partial-v11','original held protocol')
    need(same(review['plan'],plan_ref) and review['batchId']==batch['id'],'original plan/batch')
    owned,context=batch['ownedUnitIds'],batch['contextUnitIds'];ids=owned+context
    need(len(ids)==len(set(ids)) and review['ownedUnitIds']==owned and review['contextUnitIds']==context,'exact original ownership/context')
    need(len(checks)==9 and len(set(checks))==9 and review['checks']==checks,'all nine original dimensions')
    rows=review['judgments'];need(type(rows)is list and len(rows)==len(ids),'complete original judgments')
    held=[];passed=[]
    for row,uid in zip(rows,ids):
        closed(row,'unitId dimensions');need(row['unitId']==uid and type(row['dimensions'])is list and len(row['dimensions'])==9,'exact ordered unit/dimensions')
        for index,decision in enumerate(row['dimensions']):
            need(type(decision)is list and len(decision)==2 and decision[0]in ('pass','hold'),'honest explicit dimension');text(decision[1])
            if decision[0]=='hold':held.append([uid,index])
        if all(decision[0]=='pass'for decision in row['dimensions']):passed.append(uid)
    need(type(review['findings'])is list,'complete original findings');finding_ids=[];held_findings=[]
    for finding in review['findings']:
        closed(finding,'id unitId reportId status detail');text(finding['id']);text(finding['detail'])
        need(finding['id'].startswith(batch['id']+'-') and finding['id']not in finding_ids,'unique original batch finding');finding_ids.append(finding['id'])
        need(finding['unitId']in owned and (finding['reportId']is None or type(finding['reportId'])is str and finding['reportId']) and finding['status']in ('resolved','human-only','hold'),'original owned finding scope/status')
        if finding['status']=='hold':held_findings.append(copy.deepcopy(finding))
    need(review['verdict']=='PARTIAL_HOLD' and type(review['agentFixableHolds'])is list and review['agentFixableHolds'],'only a preserved honest HOLD')
    for value in review['agentFixableHolds']:text(value)
    need(type(review['limits'])is list and review['limits'],'original limitations retained')
    for value in review['limits']:text(value)
    return dict(ownedUnitIds=list(owned),contextUnitIds=list(context),heldDimensions=held,heldFindings=held_findings,allPassedUnitIds=passed,globalHolds=copy.deepcopy(review['agentFixableHolds']),limits=copy.deepcopy(review['limits']),admissionComplete=False)


def scoped_candidates(scope,inspection,*,report_ref,source,semantic_dependencies):
    """Validate an already-authenticated independent context review's scope mapping."""
    closed(scope,'report heldDimensions holdFindingIds globalHoldMappings disposition reason')
    need(same(scope['report'],report_ref) and scope['disposition']=='scoped','actual independent scope required');text(scope['reason'])
    held=scope['heldDimensions'];need(type(held)is list,'explicit held dimension accounting')
    for row in held:need(type(row)is list and len(row)==2 and type(row[0])is str and type(row[1])is int and 0<=row[1]<9,'typed held dimension coordinate')
    need(held==inspection['heldDimensions'] and scope['holdFindingIds']==[f['id']for f in inspection['heldFindings']],'every original held judgment/finding acknowledged')
    owned=inspection['ownedUnitIds'];ids=owned+inspection['contextUnitIds']
    need(type(source)is dict and type(source.get('units'))is list,'actual source unit inventory')
    units=source['units'];need(all(type(u)is dict and type(u.get('id'))is str and u['id'] for u in units),'typed source identities')
    by={u['id']:u for u in units};need(len(by)==len(units) and set(ids)<=set(by),'unique complete source identities')
    need(type(semantic_dependencies)is dict and all(type(k)is str and k in by for k in semantic_dependencies),'exact declared semantic dependency inventory')
    for uid,u in by.items():
        for values in (u.get('contextIds'),semantic_dependencies.get(uid,[])):
            need(type(values)is list and all(type(v)is str and v in by for v in values) and len(values)==len(set(values)),'known declared context dependencies')
    dependencies={}
    for uid in owned:
        seen={uid};pending=[uid]
        while pending:
            current=pending.pop()
            for dependency in by[current]['contextIds']+semantic_dependencies.get(current,[]):
                if dependency not in seen:seen.add(dependency);pending.append(dependency)
        values=[u['id']for u in units if u['id']in seen and u['id']!=uid]
        need(set(values)<=set(ids),'missing transitive context prevents old component reuse')
        dependencies[uid]=values
    need(set(inspection['contextUnitIds'])<=set(v for values in dependencies.values()for v in values),'every original context remains in actual dependency closure')
    affected={row[0]for row in held}|{f['unitId']for f in inspection['heldFindings']}
    mappings=scope['globalHoldMappings'];need(type(mappings)is list and len(mappings)==len(inspection['globalHolds']),'every original global hold explicitly scoped')
    for index,row in enumerate(mappings):
        closed(row,'index unitIds reason');text(row['reason']);values=row['unitIds']
        need(type(row['index'])is int and row['index']==index and type(values)is list and values and all(type(uid)is str for uid in values),'exact indexed nonempty scope')
        need(len(values)==len(set(values)) and values==[uid for uid in ids if uid in values],'ordered known affected units; wider issues need a new held plan')
        affected.update(values)
    impacted=[uid for uid in owned if uid in affected or any(v in affected for v in dependencies[uid])]
    retained=[uid for uid in owned if uid not in impacted]
    for uid in retained:
        need(uid in inspection['allPassedUnitIds'] and all(v in inspection['allPassedUnitIds']for v in dependencies[uid]),'retained owner and every governing unit must have all nine actual passes')
    return dict(affectedOwnedUnitIds=impacted,retainedOwnedUnitIds=retained,globalHoldMappings=copy.deepcopy(mappings),admissionComplete=False)


def retained_rows(review,candidates):
    """Return exact original rows/findings for separate current qualification."""
    ids=candidates['retainedOwnedUnitIds'];rows=[]
    for index,row in enumerate(review['judgments']):
        if row['unitId']in ids:
            need(all(d[0]=='pass'for d in row['dimensions']),'no held row reuse')
            rows.append(dict(originalJudgmentIndex=index,judgment=copy.deepcopy(row)))
    need([row['judgment']['unitId']for row in rows]==ids,'complete ordered retained candidates')
    findings=[copy.deepcopy(f)for f in review['findings']if f['unitId']in ids]
    need(all(f['status']!='hold'for f in findings),'no held finding reuse')
    return dict(originalVerdict=review['verdict'],judgments=rows,findings=findings,limits=copy.deepcopy(review['limits']),admissionComplete=False)
