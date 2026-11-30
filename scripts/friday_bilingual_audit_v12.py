"""Current dialogue-repair audit, composing frozen v11 semantics without rebinding evidence."""
from pathlib import Path
from scripts import friday_bilingual_audit_v11 as previous
from scripts import source_graph_admission_v2 as sources
b,h,j,capture=previous.b,previous.h,previous.j,previous.capture
need,closed,text,load=previous.need,previous.closed,previous.text,previous.load
ROOT=previous.ROOT
CHECKS=previous.CHECKS
UNIT=sources.UNIT
POLICY='docs/decisions/friday-dialogue-audit-reuse-v1.md'
LIMITS=previous.LIMITS+['The dialogue repair inherits unchanged semantic components through exact dependency comparison. Source-provenance epochs and their derived codebook hashes are separately qualified, not falsely claimed identical. Fresh context compatibility and corrected bilingual review cover changed material; original holds remain preserved.']


def modules():
    return dict(previous=previous.modules(),audit=j.ref(__file__),source=sources.modules(),policy=j.ref(ROOT/POLICY))


def data_for(policy,foundation_ref):
    f=load(policy,foundation_ref)
    closed(f,'version kind baseFoundation basePlan baseContext sourceInput sourceProof graph validators policies'.split())
    need(type(f['version'])is int and f['version']==12 and f['kind']=='private-friday-dialogue-foundation-v12','successor foundation identity')
    need(f['validators']==modules() and f['policies']==[j.ref(ROOT/POLICY)],'exact successor code/policy')
    base=previous.data_for(policy,f['baseFoundation']);oldplan=load(policy,f['basePlan'])
    need(oldplan['foundation']==f['baseFoundation'],'actual old plan/foundation');previous.validate_plan(base,oldplan)
    gp=load(policy,f['sourceProof']);si=load(policy,f['sourceInput'])
    need(gp['input']==f['sourceInput'] and gp['graph']==f['graph'] and si['oldInput']==base.foundation['sourceInput'] and si['oldProof']==base.foundation['sourceProof'],'exact source successor lineage')
    need(gp['source']==base.old_plan['wholeInput']['artifacts']['source'] and gp['ledger']==base.old_plan['wholeInput']['artifacts']['ledger'],'unchanged source/ledger')
    values={**dict(base),'graph':load(policy,f['graph']),'extractorEvidence':dict(kind='current-qualified-dialogue-source-graph',input=f['sourceInput'],proof=f['sourceProof'],sessionIds=gp['freshSourceSessionIds'],inheritedActorCount=len(gp['sessionIds']))}
    # Construct fresh indexes/material cache: mutating base['graph'] would leave stale indexes.
    d=b.Artifacts(values)
    for key in ('book','bookSourceReview','classifications','old_plan'):setattr(d,key,getattr(base,key))
    need(d.book==gp['historicalBook'] and d.book['compiled']['units']==[],'same empty historical book')
    d.foundation={**base.foundation,'sourceInput':f['sourceInput'],'sourceProof':f['sourceProof'],'graph':f['graph']}
    d.foundation_ref=foundation_ref;d.successor=f;d.base_data=base;d.base_plan=oldplan
    d.excluded=base.excluded|set(gp['sessionIds'])
    need([u['id']for u in d['graph']['units']]==[u['id']for u in base['graph']['units']],'unchanged graph inventory')
    need([u['id']for u,v in zip(d['graph']['units'],base['graph']['units'])if u!=v]==[UNIT],'one current changed graph unit')
    for key in ('source','translation','inventory','ledger'):need(d[key]==base[key],'unchanged non-graph material')
    need({k:v for k,v in d['graph'].items()if k!='units'}=={k:v for k,v in base['graph'].items()if k!='units'},'unchanged graph contract/header')
    b.h2.validate(d['source'],d['graph'],d['ledger'])
    return d


def qualify_foundation(policy,foundation_ref):
    d=data_for(policy,foundation_ref);f=d.foundation
    candidate,proof=previous.english.qualify_final(policy,f['englishInput'])
    need(candidate==d['translation'] and proof==load(policy,f['englishProof']),'authentic unchanged English admission')
    gp=sources.qualify(policy,f['sourceInput']);need(gp==load(policy,f['sourceProof']),'authentic current dialogue source admission')
    # sources.qualify requalifies the exact historical source proof too.
    d.qualified=True;d.base_data.qualified=True
    return d


def plan(d):
    p=previous.plan(d)
    p.update(version=12,kind='private-friday-dialogue-plan-v12',limits=LIMITS)
    old=d.base_plan
    for key in ('unitIds','criticalUnitIds','chapters','semanticDependencies','contextGraphEvidence','checks','contract'):need(p[key]==old[key],'unchanged governing plan dependency: '+key)
    need(len(p['batches'])==len(old['batches']),'same qualified boundaries')
    for row,before in zip(p['batches'],old['batches']):
        for key in ('id','mode','ownedUnitIds','contextUnitIds'):need(row[key]==before[key],'changed boundary requires separately reviewed repartition')
        if row['id']!='batch-6':need(UNIT not in row['ownedUnitIds']+row['contextUnitIds'] and {k:v for k,v in row.items()if k!='semanticViewBytes'}=={k:v for k,v in before.items()if k!='semanticViewBytes'},'only provenance byte counts may change in unaffected batches')
    need(UNIT in p['batches'][5]['ownedUnitIds'] and p['batches'][5]['mode']=='fresh','fresh affected owner')
    return p


def validate_plan(d,p):need(p==plan(d),'exact current successor plan')
partial_views=previous.partial_views
measure=previous.measure


def policy_sections():return previous.policy_sections()+[(POLICY,(ROOT/POLICY).read_text('utf8'))]


def authenticate(policy,spec,**kwargs):
    actor=previous.authenticate(policy,spec,**kwargs)
    job=load(policy,spec['job']);instructions=policy.readref(job['instructions'],private=True).decode('utf8').replace('\r\n','\n')
    need(instructions.count((ROOT/POLICY).read_text('utf8'))==1,'exact successor reuse policy exposed')
    return actor


def context_views(d,p):
    f=d.successor;gp=load_for_payload(f['sourceProof']);ctx=b.dependencies(d['source'],[UNIT],p['semanticDependencies'])
    data=dict(kind='complete-dialogue-context-compatibility-v12',currentPlan=p,priorPlan=f['basePlan'],priorContext=f['baseContext'],priorContextReview=load_for_payload(f['baseContext']['review']),
      unchangedBasis=dict(sourceUnchanged=True,englishUnchanged=True,ledgerUnchanged=True,inventoryUnchanged=True,bookSupplementUnchanged=True,policiesUnchanged=previous.POLICIES,boundariesUnchanged=True,criticalUnitIdsUnchanged=True,changedUnitIds=[UNIT]),
      previousGraph=b.unitmap(d.base_data,'graph')[UNIT],currentBilingualMaterial=previous.payload(d,[UNIT],ctx),
      sourceQualification=dict(input=f['sourceInput'],proof=f['sourceProof'],originalFindingAccounting=gp['originalFindingAccounting'],retainedUnitIds=gp['retainedSourceQaUnitIds'],revisedUnitIds=gp['revisedSourceQaUnitIds'],limits=gp['limits']),
      actualAffectedQa=load_for_payload(gp['affectedQa']['review']),limits=LIMITS)
    return b.compact_views(data,30000)


def qualify_context(policy,d,plan_ref,spec):
    p=load(policy,plan_ref);validate_plan(d,p)
    oldreview,oldactor=previous.qualify_context(policy,d.base_data,d.successor['basePlan'],d.successor['baseContext'])
    review=load(policy,spec['review']);previous.validate_context(review,p,plan_ref)
    actor=authenticate(policy,spec,role='structure-audit-context',input_ref=plan_ref,views=context_views(d,p),excluded=d.excluded|{oldactor['sessionId']})
    need(all(value in review['limits']for value in LIMITS),'truthful context reuse limits')
    return review,actor,oldactor


def local_reuse(d,batch):
    ids=batch['ownedUnitIds']+batch['contextUnitIds']
    need(UNIT not in ids,'changed unit cannot reuse')
    old_packet=b.packet(d.base_data,batch['ownedUnitIds'],batch['contextUnitIds']);new_packet=b.packet(d,batch['ownedUnitIds'],batch['contextUnitIds'])
    old_book=b.codebook(d.base_data,ids);new_book=b.codebook(d,ids)
    need(old_packet['sharedCodebookSha256']==b.digest(old_book) and new_packet['sharedCodebookSha256']==b.digest(new_book),'exact separately derived epoch hashes')
    need(b.encoded({k:v for k,v in old_packet.items()if k!='sharedCodebookSha256'})==b.encoded({k:v for k,v in new_packet.items()if k!='sharedCodebookSha256'}),'complete exact local semantic packet')
    need(b.encoded({k:v for k,v in old_book.items()if k!='extractorEvidence'})==b.encoded({k:v for k,v in new_book.items()if k!='extractorEvidence'}),'only separately qualified source epoch may differ')
    need(old_book['extractorEvidence']==d.base_data['extractorEvidence'] and new_book['extractorEvidence']==d['extractorEvidence'],'actual exact provenance epochs')
    return dict(kind='separately-qualified-source-epoch-transition-v12',previous=old_book['extractorEvidence'],current=new_book['extractorEvidence'],previousCodebookSha256=b.digest(old_book),currentCodebookSha256=b.digest(new_book),unchangedSemanticPacketSha256=b.digest({k:v for k,v in new_packet.items()if k!='sharedCodebookSha256'}))


def qualify_components(policy,d,plan_ref,context_spec,partials):
    need(getattr(d,'qualified',False),'actual current foundation')
    p=load(policy,plan_ref);cr,ch,oldch=qualify_context(policy,d,plan_ref,context_spec)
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
            elif type(item)is dict and set(item)=={'previous'}:
                need(batch['id']!='batch-6' and UNIT not in batch['ownedUnitIds']+batch['contextUnitIds'],'changed unit cannot reuse previous partial')
                before=next(row for row in d.base_plan['batches']if row['id']==batch['id'])
                need({k:v for k,v in batch.items()if k!='semanticViewBytes'}=={k:v for k,v in before.items()if k!='semanticViewBytes'},'exact previous boundary')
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
    value=previous.closure_payload(d,p,components);value['kind']='complete-current-dialogue-bilingual-closure-data-v12';value['limits']=LIMITS
    for row,proof in zip(value['partials'],components['components']):
        if 'previousPlan'in proof:row.update(mode='previous-v11-exact-local-reuse',previousPlan=proof['previousPlan'],sourceEpochTransition=proof['sourceEpochTransition'])
    value['sourceFindingHistory']=load_for_payload(d.foundation['sourceProof'])['originalFindingAccounting']
    return b.compact_views(value,11000)


def qualify_all(policy,foundation_ref,plan_ref,context_spec,partials,closure_input_ref,closure_spec):
    d=qualify_foundation(policy,foundation_ref);p=load(policy,plan_ref)
    components=qualify_components(policy,d,plan_ref,context_spec,partials)
    need(load(policy,closure_input_ref)==dict(version=12,kind='private-friday-dialogue-closure-input-v12',foundation=foundation_ref,plan=plan_ref,components=components),'actual complete closure input')
    review=load(policy,closure_spec['review']);audit=previous.validate_closure(review,d,p,closure_input_ref,components)
    need(all(value in review['limits']for value in LIMITS),'complete explicit successor disclosures')
    actor=authenticate(policy,closure_spec,role='structure-audit-closure',input_ref=closure_input_ref,views=closure_views(d,p,components),excluded=d.excluded|set(components['sessionIds']))
    return dict(version=12,kind='private-composite-bilingual-audit-proof-v12',foundation=foundation_ref,plan=plan_ref,components=components,closureInput=closure_input_ref,closure=closure_spec,closureSessionId=actor['sessionId'],audit=audit,humanReview='unreviewed',checkedUnitIds=p['unitIds'],validators=modules(),limits=LIMITS)
