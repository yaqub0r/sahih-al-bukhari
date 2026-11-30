"""Current dialogue-repair audit, composing frozen v11 semantics without rebinding evidence."""
from pathlib import Path
from scripts import friday_bilingual_audit_v11 as previous
from scripts import source_graph_admission_v3 as sources
from scripts import friday_bilingual_audit_v12 as epoch
from scripts import friday_held_component_v1 as held
from scripts import friday_bilingual_audit_v13 as prior_successor
from scripts import friday_execution_plan_v1 as execution
import copy
from scripts import friday_closure_wire_v1 as closure_wire
b,h,j,capture=previous.b,previous.h,previous.j,previous.capture
need,closed,text,load=previous.need,previous.closed,previous.text,previous.load
ROOT=previous.ROOT
CHECKS=previous.CHECKS
UNIT=sources.UNIT
CHANGED=('bukhari-l005334',UNIT)
POLICY='docs/decisions/friday-held-bilingual-reuse-v1.md'
EXECUTION_POLICY='docs/decisions/friday-explicit-execution-plan-v1.md'
LIMITS=epoch.LIMITS+['The original batch-8 report remains HOLD. Exact unchanged passed judgments are separately qualified with complete dependency equality and independently scoped global holds; the affected component has fresh complete bilingual review. No old report or capture is relabeled PASS.']


def modules():
    return dict(previous=previous.modules(),audit=j.ref(__file__),source=sources.modules(),epoch=j.ref(epoch.__file__),held=j.ref(held.__file__),closureWire=j.ref(closure_wire.__file__),policy=j.ref(ROOT/POLICY),priorSuccessor=j.ref(prior_successor.__file__),execution=j.ref(execution.__file__),executionPolicy=j.ref(ROOT/EXECUTION_POLICY))


def data_for(policy,foundation_ref):
    f=load(policy,foundation_ref)
    closed(f,'version kind baseFoundation basePlan baseContext sourceInput sourceProof graph heldPartial validators policies'.split())
    need(type(f['version'])is int and f['version']==14 and f['kind']=='private-friday-execution-foundation-v14','successor foundation identity')
    need(held.same(f['validators'],modules()) and held.same(f['policies'],[j.ref(ROOT/POLICY),j.ref(ROOT/EXECUTION_POLICY)]),'exact successor code/policy')
    base=previous.data_for(policy,f['baseFoundation']);oldplan=load(policy,f['basePlan'])
    need(oldplan['foundation']==f['baseFoundation'],'actual old plan/foundation');previous.validate_plan(base,oldplan)
    gp=load(policy,f['sourceProof']);si=load(policy,f['sourceInput'])
    middle=load(policy,si['oldInput'])
    need(gp['input']==f['sourceInput'] and gp['graph']==f['graph'] and middle['oldInput']==base.foundation['sourceInput'] and middle['oldProof']==base.foundation['sourceProof'] and gp['originalBilingualHold']==f['heldPartial'],'exact two-step source successor and held report lineage')
    need(gp['source']==base.old_plan['wholeInput']['artifacts']['source'] and gp['ledger']==base.old_plan['wholeInput']['artifacts']['ledger'],'unchanged source/ledger')
    values={**dict(base),'graph':load(policy,f['graph']),'extractorEvidence':dict(kind='current-qualified-anonymous-source-graph',input=f['sourceInput'],proof=f['sourceProof'],sessionIds=gp['freshSourceSessionIds'],inheritedActorCount=len(gp['sessionIds']))}
    # Construct fresh indexes/material cache: mutating base['graph'] would leave stale indexes.
    d=b.Artifacts(values)
    for key in ('book','bookSourceReview','classifications','old_plan'):setattr(d,key,getattr(base,key))
    need(held.same(d.book,gp['historicalBook']) and d.book['compiled']['units']==[],'same empty historical book')
    d.foundation={**base.foundation,'sourceInput':f['sourceInput'],'sourceProof':f['sourceProof'],'graph':f['graph']}
    d.foundation_ref=foundation_ref;d.successor=f;d.base_data=base;d.base_plan=oldplan
    d.excluded=base.excluded|set(gp['sessionIds'])
    need([u['id']for u in d['graph']['units']]==[u['id']for u in base['graph']['units']],'unchanged graph inventory')
    changed=[u['id']for u,v in zip(d['graph']['units'],base['graph']['units'])if u!=v]
    need(changed in ([CHANGED[0]],list(CHANGED)),'only supported dialogue and optional anonymous source changes')
    for key in ('source','translation','inventory','ledger'):need(held.same(d[key],base[key]),'unchanged non-graph material')
    need({k:v for k,v in d['graph'].items()if k!='units'}=={k:v for k,v in base['graph'].items()if k!='units'},'unchanged graph contract/header')
    b.h2.validate(d['source'],d['graph'],d['ledger'])
    return d


def qualify_foundation(policy,foundation_ref):
    d=data_for(policy,foundation_ref);f=d.foundation
    candidate,proof=previous.english.qualify_final(policy,f['englishInput'])
    need(held.same(candidate,d['translation']) and held.same(proof,load(policy,f['englishProof'])),'authentic unchanged English admission')
    gp=sources.qualify(policy,f['sourceInput']);need(held.same(gp,load(policy,f['sourceProof'])),'authentic current dialogue source admission')
    # sources.qualify requalifies the exact historical source proof too.
    d.qualified=True;d.base_data.qualified=True
    return d


def affected_batch(d,p):
    row=next(row for row in p['batches']if row['id']=='batch-8')
    return dict(id=row['id'],mode='fresh',ownedUnitIds=[UNIT],contextUnitIds=b.dependencies(d['source'],[UNIT],p['semanticDependencies']))


def plan(d):
    p=previous.plan(d);old=d.base_plan
    p.update(version=14,kind='private-friday-execution-plan-v14',limits=LIMITS)
    for key in ('unitIds','chapters','semanticDependencies','contextGraphEvidence','checks','contract'):need(held.same(p[key],old[key]),'unchanged governing dependency: '+key)
    # Preserve already reviewed owners. Batch8 is reviewed as a truthful composite;
    # its entire changed packet need not fit a fresh-partial budget.
    p['batches']=copy.deepcopy(old['batches'])
    for row in p['batches']:
        if row['mode']=='fresh':row['semanticViewBytes']=measure(previous.partial_views(d,row))
        if row['id']=='batch-6':need(row['semanticViewBytes']<=96000,'complete affected batch6 budget')
    p['heldComponentRepair']=dict(original=d.successor['heldPartial'],batchId='batch-8',freshOwnedUnitIds=[UNIT],freshContextUnitIds=affected_batch(d,p)['contextUnitIds'])
    affected=affected_batch(d,p)
    fresh_views={'batch-6':partial_views(d,next(row for row in p['batches']if row['id']=='batch-6')),'batch-8':partial_views(d,affected)}
    p['batches'],p['executionScopes']=execution.derive(p['batches'],affected,fresh_views)
    return p


def validate_plan(d,p):need(held.same(p,plan(d)),'exact current successor plan')
def partial_views(d,batch):
    if batch['id']!='batch-8':return previous.partial_views(d,batch)
    need(batch['ownedUnitIds']==[UNIT],'batch8 requires actual affected component scope')
    proof=load_for_payload(d.foundation['sourceProof'])
    value=dict(kind='complete-held-component-recheck-v13',currentBilingualMaterial=previous.payload(d,batch['ownedUnitIds'],batch['contextUnitIds']),originalHeldReview=load_for_payload(d.successor['heldPartial']['review']),actualAffectedSourceQa=load_for_payload(proof['affectedQa']['review']),sourceQualification=dict(input=d.foundation['sourceInput'],proof=d.foundation['sourceProof'],limits=proof['limits']),limits=LIMITS)
    return b.compact_views(value,11000)
measure=previous.measure


def policy_sections():return previous.policy_sections()+[(path,(ROOT/path).read_text('utf8'))for path in (POLICY,EXECUTION_POLICY)]


def authenticate(policy,spec,**kwargs):
    actor=previous.authenticate(policy,spec,**kwargs)
    job=load(policy,spec['job']);instructions=policy.readref(job['instructions'],private=True).decode('utf8').replace('\r\n','\n')
    for path in (POLICY,EXECUTION_POLICY):need(instructions.count((ROOT/path).read_text('utf8'))==1,'exact successor policy exposed')
    return actor


def context_views(d,p):
    f=d.successor;gp=load_for_payload(f['sourceProof']);prior_gp=load_for_payload(gp['historicalProof']);ctx=b.dependencies(d['source'],list(CHANGED),p['semanticDependencies'])
    review=load_for_payload(f['heldPartial']['review']);oldbatch=next(r for r in d.base_plan['batches']if r['id']=='batch-8')
    inspection=held.inspect(review,plan_ref=f['basePlan'],batch=oldbatch,checks=CHECKS)
    data=dict(kind='complete-execution-context-compatibility-v14',currentPlan=p,priorPlan=f['basePlan'],priorContext=f['baseContext'],priorContextReview=load_for_payload(f['baseContext']['review']),
      unchangedBasis=dict(sourceUnchanged=True,englishUnchanged=True,ledgerUnchanged=True,inventoryUnchanged=True,bookSupplementUnchanged=True,policiesUnchanged=previous.POLICIES,boundariesUnchanged=True,possiblyChangedUnitIds=list(CHANGED)),
      previousGraphs=[b.unitmap(d.base_data,'graph')[uid]for uid in CHANGED],currentBilingualMaterial=previous.payload(d,list(CHANGED),ctx),
      sourceQualification=dict(input=f['sourceInput'],proof=f['sourceProof'],originalFindingAccounting=gp['originalFindingAccounting'],previousFindingAccounting=gp['previousFindingAccounting'],limits=gp['limits']),
      actualAffectedQa=[load_for_payload(prior_gp['affectedQa']['review']),load_for_payload(gp['affectedQa']['review'])],
      originalHeldReview=review,originalHeldInspection=inspection,heldReportRef=f['heldPartial']['review'],originalHeldBatch=oldbatch,limits=LIMITS)
    return b.compact_views(data,30000)


def qualify_context(policy,d,plan_ref,spec):
    p=load(policy,plan_ref);validate_plan(d,p)
    oldreview,oldactor=previous.qualify_context(policy,d.base_data,d.successor['basePlan'],d.successor['baseContext'])
    review=load(policy,spec['review']);closed(review,'version kind context heldScope limits'.split())
    need(type(review['version'])is int and review['version']==14 and review['kind']=='private-friday-execution-context-v14','actual held-context protocol')
    previous.validate_context(review['context'],p,plan_ref)
    actor=authenticate(policy,spec,role='structure-audit-context',input_ref=plan_ref,views=context_views(d,p),excluded=d.excluded|{oldactor['sessionId']})
    need(all(value in review['limits']for value in LIMITS),'truthful context reuse limits')
    gp=load(policy,d.foundation['sourceProof']);base=load(policy,gp['historicalProof'])
    original=sources.original_hold(policy,d.successor['heldPartial'],base)
    need(original[0]['input']==d.successor['basePlan'] and original[2].foundation_ref==d.successor['baseFoundation'],'actual old held plan/foundation')
    candidates=held.scoped_candidates(review['heldScope'],original[5],report_ref=d.successor['heldPartial']['review'],source=d['source'],semantic_dependencies=p['semanticDependencies'])
    need(candidates['affectedOwnedUnitIds']==[UNIT],'wider scoped hold requires new immutable affected plan')
    retained=held.retained_rows(original[4],candidates)
    return review,actor,oldactor,dict(original=original,candidates=candidates,retained=retained)


def local_reuse(d,batch):
    need(not set(CHANGED)&set(batch['ownedUnitIds']+batch['contextUnitIds']),'affected component cannot reuse')
    return epoch.local_reuse(d,batch)


def qualify_held_component(policy,d,p,plan_ref,ch,batch,item,scoping,sessions):
    closed(item,('held','replacement'));need(item['held']==d.successor['heldPartial'],'complete actual original HOLD')
    original=scoping['original'];oldactor=original[6]
    need(oldactor['sessionId']not in sessions|{ch['sessionId']},'one actual held actor, distinct from other audit actors')
    ids=scoping['candidates']['retainedOwnedUnitIds'];ctx=b.dependencies(d['source'],ids,p['semanticDependencies'])
    reuse_batch=dict(id='batch-8',ownedUnitIds=ids,contextUnitIds=ctx)
    transition=local_reuse(d,reuse_batch)
    need(b.relevant_ledger(d.base_data,ids+ctx)==b.relevant_ledger(d,ids+ctx),'exact retained transitive identities')
    affected=affected_batch(d,p);review=load(policy,item['replacement']['review'])
    fresh=previous.validate_partial(review,d,p,plan_ref,affected)
    for old in original[5]['heldFindings']:
        rows=[f for f in review['findings']if f['id']==old['id']]
        need(len(rows)==1 and rows[0]['unitId']==old['unitId'] and rows[0]['reportId']==old['reportId'] and rows[0]['status']=='resolved','actual fresh bilingual resolution of every original held finding')
    actor=authenticate(policy,item['replacement'],role='structure-audit-partial',input_ref=plan_ref,views=partial_views(d,affected),excluded=d.excluded|sessions|{ch['sessionId'],oldactor['sessionId']})
    findings=scoping['retained']['findings']+review['findings']
    ids_all=batch['ownedUnitIds']+batch['contextUnitIds']
    need([uid for uid in batch['ownedUnitIds']if uid in set(ids)|set(affected['ownedUnitIds'])]==batch['ownedUnitIds'] and not set(ids)&set(affected['ownedUnitIds']),'complete disjoint original owner coverage')
    scoped=dict(version=d['graph']['version'],units=[u for u in d['graph']['units']if u['id']in batch['ownedUnitIds']])
    b.h2.validate_audit(scoped,dict(verdict='pass',checkedUnitIds=[u['id']for u in scoped['units']],checks=CHECKS,findings=findings,limits=LIMITS))
    derived=dict(kind='derived-current-coverage-from-preserved-held-report-and-fresh-component-v13',unitFingerprints=b.fingerprints(d,ids_all),occurrenceKeys={kind:{uid:b.keys(b.material(d,uid),kind)for uid in batch['ownedUnitIds']}for kind in ('cue','name','formula')},coverageEvidence={uid:CHECKS for uid in ids_all},findings=findings,limits=original[4]['limits']+review['limits']+LIMITS)
    return dict(batchId=batch['id'],spec=item['held'],sessionId=oldactor['sessionId'],ownedUnitIds=batch['ownedUnitIds'],contextUnitIds=batch['contextUnitIds'],derived=derived,originalVerdict='PARTIAL_HOLD',retainedRows=scoping['retained'],retainedOwnedUnitIds=ids,sourceEpochTransition=transition,scopeDecision=scoping['candidates'],replacement=dict(spec=item['replacement'],sessionId=actor['sessionId'],ownedUnitIds=affected['ownedUnitIds'],contextUnitIds=affected['contextUnitIds'],derived=fresh))


def qualify_components(policy,d,plan_ref,context_spec,partials):
    need(getattr(d,'qualified',False),'actual current foundation')
    p=load(policy,plan_ref);cr,ch,oldch,scoping=qualify_context(policy,d,plan_ref,context_spec)
    need(type(partials)is list and len(partials)==len(p['batches']),'all ordered components')
    legacy=[load(policy,row['legacy'])for row in p['batches']if row['mode']=='historical']
    refs=[d.foundation['oldPlan']]
    for row in legacy:refs += [row['spec']['partial'],row['spec']['evidence']['host'],row['context']['review'],row['context']['evidence']['host']]
    old_policy=b.host.Policy(policy.root,policy.sessions_root,{'provider':'openai','model':'gpt-6.1-sol','reasoning':'low'})
    result=[];sessions={oldch['sessionId']}
    with b.QualificationBatch(old_policy,purpose='Exact unchanged historical bilingual reuse after one-unit dialogue repair',expected_refs=refs)as old_batch:
        old_data=b.validate_plan(old_policy,d.old_plan,batch=old_batch)
        for batch,item in zip(p['batches'],partials):
            if batch['mode']=='historical':
                need(item=={'legacy':batch['legacy']},'exact historical item')
                proof=previous.qualify_reuse(policy,d,p,plan_ref,ch,batch,old_batch,old_data)
            elif batch['id']=='batch-8':
                proof=qualify_held_component(policy,d,p,plan_ref,ch,batch,item,scoping,sessions)
                need(proof['replacement']['sessionId']not in sessions,'distinct replacement actor');sessions.add(proof['replacement']['sessionId'])
            elif type(item)is dict and set(item)=={'previous'}:
                need(batch['id']not in ('batch-6','batch-8') and not set(CHANGED)&set(batch['ownedUnitIds']+batch['contextUnitIds']),'changed unit cannot reuse previous partial')
                before=next(row for row in d.base_plan['batches']if row['id']==batch['id'])
                need(batch['mode']=='previous' and before['mode']=='fresh','explicit qualified previous execution')
                need({k:v for k,v in batch.items()if k not in ('semanticViewBytes','mode')}=={k:v for k,v in before.items()if k not in ('semanticViewBytes','mode')},'exact previous boundary')
                epoch=local_reuse(d,batch)
                need(b.relevant_ledger(d.base_data,batch['ownedUnitIds']+batch['contextUnitIds'])==b.relevant_ledger(d,batch['ownedUnitIds']+batch['contextUnitIds']),'complete current identity closure')
                proof=previous._qualify_partial(policy,d.base_data,d.base_plan,d.successor['basePlan'],oldch,item['previous'],batch['id'],sessions|{ch['sessionId']})
                need(proof['sessionId']not in d.excluded,'source/English actor cannot be reused as audit')
                proof={**proof,'previousPlan':d.successor['basePlan'],'sourceEpochTransition':epoch,'derived':{**proof['derived'],'kind':'exact-current-reuse-of-authentic-v11-component-v12','limits':proof['derived']['limits']+LIMITS}}
            else:
                need(batch['id']=='batch-6','only affected fresh current batch in this narrow successor')
                review=load(policy,item['review']);derived=previous.validate_partial(review,d,p,plan_ref,batch)
                actor=authenticate(policy,item,role='structure-audit-partial',input_ref=plan_ref,views=partial_views(d,batch),excluded=d.excluded|sessions|{ch['sessionId']})
                proof=dict(batchId=batch['id'],spec=item,sessionId=actor['sessionId'],ownedUnitIds=batch['ownedUnitIds'],contextUnitIds=batch['contextUnitIds'],derived=derived)
            need(proof['sessionId']not in sessions,'distinct batch actor');sessions.add(proof['sessionId']);result.append(proof)
    need([uid for row in result for uid in row['ownedUnitIds']]==p['unitIds'],'complete exactly once current coverage')
    findings=[f for row in result for f in row['derived']['findings']];b.finding_rows(findings,p['unitIds'])
    return dict(version=11,kind='private-current-bilingual-components-v11',plan=plan_ref,context=context_spec,contextSessionId=ch['sessionId'],components=result,findings=findings,sessionIds=sorted(sessions|{ch['sessionId']}),limits=LIMITS)


load_for_payload=previous.load_for_payload

def closure_views(d,p,components):
    value=previous.closure_payload(d,p,components);value['kind']='complete-current-execution-bilingual-closure-data-v14';value['limits']=LIMITS
    value['executionScopes']=p['executionScopes'];value['ownerModes']=[dict(batchId=row['id'],mode=row['mode'])for row in p['batches']]
    for row,proof in zip(value['partials'],components['components']):
        if 'previousPlan'in proof:row.update(mode='previous-v11-exact-local-reuse',previousPlan=proof['previousPlan'],sourceEpochTransition=proof['sourceEpochTransition'])
    for row,proof in zip(value['partials'],components['components']):
        if 'replacement'in proof:
            row.update(mode='preserved-HOLD-plus-independent-fresh-component',originalVerdict=proof['originalVerdict'],retainedRows=proof['retainedRows'],retainedOwnedUnitIds=proof['retainedOwnedUnitIds'],sourceEpochTransition=proof['sourceEpochTransition'],scopeDecision=proof['scopeDecision'],replacement={**proof['replacement'],'rawReview':load_for_payload(proof['replacement']['spec']['review'])})
    gp=load_for_payload(d.foundation['sourceProof']);value['sourceFindingHistory']=dict(current=gp['originalFindingAccounting'],previous=gp['previousFindingAccounting'])
    packed=closure_wire.pack(value)
    need(held.same(closure_wire.unpack(packed),value),'complete exact closure codec inverse')
    return b.compact_views(packed,30000)


def qualify_all(policy,foundation_ref,plan_ref,context_spec,partials,closure_input_ref,closure_spec):
    d=qualify_foundation(policy,foundation_ref);p=load(policy,plan_ref)
    components=qualify_components(policy,d,plan_ref,context_spec,partials)
    need(held.same(load(policy,closure_input_ref),dict(version=14,kind='private-friday-execution-closure-input-v14',foundation=foundation_ref,plan=plan_ref,components=components)),'actual complete closure input')
    review=load(policy,closure_spec['review']);audit=previous.validate_closure(review,d,p,closure_input_ref,components)
    need(all(value in review['limits']for value in LIMITS),'complete explicit successor disclosures')
    actor=authenticate(policy,closure_spec,role='structure-audit-closure',input_ref=closure_input_ref,views=closure_views(d,p,components),excluded=d.excluded|set(components['sessionIds']))
    return dict(version=14,kind='private-composite-bilingual-audit-proof-v14',foundation=foundation_ref,plan=plan_ref,components=components,closureInput=closure_input_ref,closure=closure_spec,closureSessionId=actor['sessionId'],audit=audit,humanReview='unreviewed',checkedUnitIds=p['unitIds'],validators=modules(),limits=LIMITS)
