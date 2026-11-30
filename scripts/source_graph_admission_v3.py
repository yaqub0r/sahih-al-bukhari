"""Anonymous-attribution successor preserving the entire actual bilingual HOLD."""
from scripts import source_graph_admission_v2 as previous
from scripts import friday_bilingual_audit_v11 as bilingual
from scripts import friday_held_component_v1 as held
from scripts import graph_anonymous_attribution_v1 as topology
from scripts import graph_attribution_qa_v1 as qa
h,j,old=previous.h,previous.j,previous.old
need,closed,load=previous.need,previous.closed,previous.load
ROOT=previous.ROOT
UNIT=topology.UNIT
POLICY='docs/decisions/friday-anonymous-attribution-finding-v1.md'


def modules():
    return dict(admission=j.ref(__file__),previous=previous.modules(),bilingual=bilingual.modules(),held=j.ref(held.__file__),topology=j.ref(topology.__file__),qa=j.ref(qa.__file__))


def original_hold(policy,spec,base):
    job=load(policy,spec['job']);p=load(policy,job['input']);d=bilingual.data_for(policy,p['foundation']);bilingual.validate_plan(d,p)
    need(d.foundation['sourceInput']==load(policy,base['input'])['oldInput'] and d.foundation['sourceProof']==load(policy,base['input'])['oldProof'],'actual original source epoch')
    batch=next(row for row in p['batches']if row['id']=='batch-8')
    review=load(policy,spec['review']);inspection=held.inspect(review,plan_ref=job['input'],batch=batch,checks=bilingual.CHECKS)
    actor=bilingual.authenticate(policy,spec,role='structure-audit-partial',input_ref=job['input'],views=bilingual.partial_views(d,batch),excluded=d.excluded|set(base['sessionIds']))
    need([f['id']for f in inspection['heldFindings']]==[topology.FINDING] and all(f['unitId']==UNIT for f in inspection['heldFindings']),'bounded actual held finding')
    need(all(row[0]==UNIT for row in inspection['heldDimensions']),'no source hold silently omitted')
    return job,p,d,batch,review,inspection,actor


def history(policy,inp,base,original):
    job,p,d,batch,review,inspection,actor=original
    source=load(policy,inp['source']);ids=old.scope(source,[UNIT])
    return dict(kind='complete-original-bilingual-HOLD-and-inherited-source',originalReview=review,originalSpec=inp['originalPartial'],originalPlan=job['input'],originalBatch=batch,findings=inspection['heldFindings'],sourceAdmissionInput=inp['oldInput'],sourceAdmissionProof=inp['oldProof'],inheritedGlobalSource=dict(source=inp['source'],exclusionsSha256=h.sha(j.encoded(source['exclusions'])),classificationReview=d.book['book']['sourceReview']['review'],classificationSha256=h.sha(j.encoded(d.classifications))),localClassifications=[d.classifications[u['id']]for u in source['units']if u['id']in ids and u['id']in d.classifications],scopedMissingHistoricalClassificationUnitIds=[u['id']for u in source['units']if u['id']in ids and u['id']not in d.classifications],attributionWindow=list(topology.ATTRIBUTION_WINDOW),limits=['The entire committed original report remains HOLD at its original plan; no component is relabeled or admitted here.','All global hold statements and held dimensions remain pending independent scope qualification and final bilingual resolution.','Whole-source exclusions/classifications are inherited unchanged from authenticated source lineage, not freshly reread. Only complete affected source/context is assessed here.','The explicit missing-classification inventory means no historical supplement classification record exists for those units; it is not a new classification judgment or PASS.'])


def validate_views(records,*,input_ref,history_data,source,graph,ledger,ids,correction=None):
    extra=[] if correction is None else [dict(kind='actual-correction-data',review=correction)]
    prefix=[dict(kind='anonymous-attribution-metadata',input=input_ref,ownedUnitIds=[UNIT]),dict(kind='complete-original-HOLD-data',data=history_data)]+extra
    need(held.same(records[:len(prefix)],prefix),'exact complete original HOLD/history exposure')
    expected=list(prefix)
    collections=('segments','nodes','edges','paths','reports');by={u['id']:u for u in graph['units']}
    for u in source['units']:
        if u['id']not in ids:continue
        expected.append(dict(kind='source-unit',source=u,wordSpans=old.indexed.word_spans(u['arabic'])))
        gu=by[u['id']];expected.append(dict(kind='graph-unit-header',unitId=u['id'],fields={k:v for k,v in gu.items()if k not in collections}))
        expected.extend(dict(kind='graph-unit-collection',unitId=u['id'],collection=k,rows=gu[k])for k in collections)
    names={n['nameId']for uid in ids for n in by[uid]['nodes']if n['nameId']is not None}
    expected.extend(dict(kind='registered-identity',identity=z)for z in ledger['identities']if z['id']in names)
    need(held.same(records,expected),'complete exact ordered bounded source/graph/identity records; no extra or hidden records')


def qualify(policy,input_ref):
    inp=load(policy,input_ref);closed(inp,'version kind oldInput oldProof source ledger graph originalPartial correction finalQa validators'.split())
    need(type(inp['version'])is int and inp['version']==3 and inp['kind']=='private-source-anonymous-successor-input-v3' and inp['validators']==modules(),'exact source successor protocol/code')
    base=previous.qualify(policy,inp['oldInput']);need(held.same(base,load(policy,inp['oldProof'])),'actual historical dialogue source proof')
    need(base['source']==inp['source'] and base['ledger']==inp['ledger'],'unchanged source and ledger')
    source=load(policy,inp['source']);graph=load(policy,base['graph']);ledger=load(policy,inp['ledger'])
    original=original_hold(policy,inp['originalPartial'],base);data=history(policy,inp,base,original)
    need(held.same(original[2].book,base['historicalBook']),'unchanged historical source classifications')
    need(bilingual.b.unitmap(original[2],'graph')[UNIT]==next(u for u in graph['units']if u['id']==UNIT),'original held unit exact at inherited source epoch')
    excluded=set(base['sessionIds'])|original[2].excluded|{original[6]['sessionId']};actors=[];stages={}
    for key,role in [('correction','source-graph-correction'),('finalQa','source-supplement-review')]:
        stage=previous.authenticate(policy,inp[key],role,inp['source'],inp['ledger'],excluded,(POLICY,));stages[key]=stage;actors.append(stage[3]['sessionId'])
    ids=old.scope(source,[UNIT]);ctx=[uid for uid in ids if uid!=UNIT]
    cj,ci,cr,ch,cv=stages['correction']
    closed(ci,'version kind source graph ledger originalPartial findingData sourceAdmissionInput sourceAdmissionProof ownedUnitIds contextUnitIds policies validator sender'.split())
    need(type(ci['version'])is int and ci['version']==1 and ci['kind']=='private-anonymous-attribution-input-v1' and ci['graph']==base['graph'] and ci['validator']==j.ref(topology.__file__) and ci['sender']==j.ref(ROOT/'scripts/review_sender_v1.js'),'exact bounded proposal input')
    for stage_input in (ci,stages['finalQa'][1]):
        need(stage_input['originalPartial']==inp['originalPartial'] and stage_input['sourceAdmissionInput']==inp['oldInput'] and stage_input['sourceAdmissionProof']==inp['oldProof'],'exact original held/source lineage')
        need(stage_input['ownedUnitIds']==[UNIT] and stage_input['contextUnitIds']==ctx and held.same(load(policy,stage_input['findingData']),data),'complete affected scope/history')
    validate_views(cv,input_ref=cj['input'],history_data=data,source=source,graph=graph,ledger=ledger,ids=ids)
    candidate,proposal=topology.propose(cr,source,graph,ledger,input_sha256=cj['input']['sha256'])
    need(cr['verdict']=='revision-complete' and cr['disposition']in ('retain','extend') and not proposal['held'] and held.same(candidate,load(policy,inp['graph'])),'exact independently authored supported current candidate')
    qj,qi,qr,qh,qv=stages['finalQa']
    closed(qi,'version kind source graph ledger originalPartial findingData sourceAdmissionInput sourceAdmissionProof ownedUnitIds contextUnitIds policies validator sender correctionReview correctionHost correctionExposure'.split())
    need(type(qi['version'])is int and qi['version']==1 and qi['kind']=='private-anonymous-attribution-qa-input-v1' and qi['graph']==inp['graph'] and qi['validator']==j.ref(qa.__file__) and qi['sender']==j.ref(ROOT/'scripts/review_sender_v1.js'),'exact complete affected QA input')
    for key,field in [('review','correctionReview'),('host','correctionHost'),('exposure','correctionExposure')]:need(qi[field]==inp['correction'][key],'actual correction lineage')
    validate_views(qv,input_ref=qj['input'],history_data=data,source=source,graph=candidate,ledger=ledger,ids=ids,correction=cr)
    final=qa.validate(qr,source,candidate,ledger,owned_ids=[UNIT],context_ids=ctx,original_findings=original[5]['heldFindings'],input_sha256=qj['input']['sha256'])
    need(final['verdict']=='AFFECTED_QA_PASS','unresolved current source hold')
    before={u['id']:u for u in graph['units']};after={u['id']:u for u in candidate['units']};retained=[]
    for u in source['units']:
        if u['id']==UNIT:continue
        need(all(before[uid]==after[uid]for uid in old.scope(source,[u['id']])),'changed source dependency prevents inheritance');retained.append(u['id'])
    return dict(version=3,kind='private-qualified-source-graph-anonymous-v3',input=input_ref,source=inp['source'],ledger=inp['ledger'],graph=inp['graph'],historicalInput=inp['oldInput'],historicalProof=inp['oldProof'],retainedSourceQaUnitIds=retained,revisedSourceQaUnitIds=[UNIT],sourceQaCheckedUnitIds=[u['id']for u in source['units']],currentEdges=sum(len(u['edges'])for u in candidate['units']),originalBilingualHold=inp['originalPartial'],originalBilingualVerdict='PARTIAL_HOLD',originalBilingualHoldInspection=original[5],correction=inp['correction'],affectedQa=inp['finalQa'],sourceQaResult=final,originalFindingAccounting=qr['resolutions'],previousFindingAccounting=base['originalFindingAccounting'],sessionIds=sorted(excluded),freshSourceSessionIds=base['freshSourceSessionIds']+actors,historicalBook=base['historicalBook'],humanReview='unreviewed',bilingualAuditComplete=False,publicationAuthorized=False,limits=['The complete original bilingual report remains HOLD; source resolution does not itself scope global bilingual holds or admit retained bilingual judgments.','107 exact unchanged source components are inherited; one disputed component has fresh complete independent affected source QA.','Historical source/English material remains immutable; current bilingual context, affected reviews and closure remain mandatory.'])
