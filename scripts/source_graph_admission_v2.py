"""One-unit dialogue successor; old source qualifications remain historical evidence."""
from pathlib import Path
from scripts import source_graph_admission_v1 as old
from scripts import graph_dialogue_topology_v1 as topology
from scripts import graph_attribution_qa_v1 as qa
from scripts import graph_delta_review_v1 as delta
from scripts import review_capture_compat_v3 as c
h,j=c.h,c.j
need,closed,load=h.need,h.closed,old.load
ROOT=Path(__file__).resolve().parents[1]
UNIT=topology.UNIT
DISPUTE='docs/decisions/friday-disputed-finding-resolution-v1.md'
TOPOLOGY='docs/decisions/friday-dialogue-topology-repair-v1.md'
DELTA='docs/decisions/friday-graph-delta-and-evidence-reuse-v1.md'


def modules():
    return {k:j.ref(v) for k,v in dict(admission=__file__,base=old.__file__,topology=topology.__file__,qa=qa.__file__,delta=delta.__file__).items()}


def failed_attempt(policy,inp):
    status=load(policy,inp['failedAttemptStatus'])
    need(status['status']=='uncommitted-unqualified-hold' and status['completionCredit']is False and status['originalAuthoredHoldRetained']is True and status['rejectedAlteredReportSubmitted']is False,'preserved failed-attempt status')
    path=policy.path(status['workerLog'],authority=True);raw=path.read_bytes()
    need(h.sha(raw)==status['workerLogSha256']=='4609c4cf12dc8794ae0d606d5e66c431748545fcb09308d199243f661e9547cb','exact original failed worker log')
    records=h.rows(raw);turn='01a22978-ae60-7991-a87a-7acb941bd371'
    meta,method=h.observe(path,records,status['semanticWorker'],turn,True)
    need(meta['id']=='01a22978-add2-7042-b321-26f354a6292c' and meta['agent_path']=='/root/friday_bilingual_partial_006' and method=={'provider':'openai','model':'gpt-6.1-sol','reasoning':'low'},'actual fresh failed worker')
    script=policy.readref(inp['failedAttemptScript'],private=True).decode('utf8')
    authored=[r for r,_,_ in records if r.get('type')=='response_item' and r['payload'].get('type')=='custom_tool_call' and r['payload'].get('name')=='exec' and r['payload'].get('input')==script and h.attributed(r['payload'],turn)]
    need(len(authored)==1,'exact original worker-authored script')
    rejection=load(policy,inp['failedAttemptRejection'])
    need(rejection in [r for r,_,_ in records] and h.attributed(rejection['payload'],turn) and rejection['ordinal']>authored[0]['ordinal'],'actual later approval rejection')
    need('Rejected(' in h.encoded(rejection) and 'clearing an agent-fixable hold' in h.encoded(rejection),'actual suppression rejection retained')
    need(path.read_bytes()==raw,'failed worker log changed while qualifying')
    return meta['id'],script


def authenticate(policy,spec,role,source,ledger,excluded,decisions):
    closed(spec,('job','host','exposure','review'))
    for ref in spec.values():policy.readref(ref,private=True)
    job=load(policy,spec['job']);inp=load(policy,job['input'])
    need(inp['source']==source and inp['ledger']==ledger,'unchanged source/ledger')
    paths=old.POLICIES+tuple(decisions)
    need(inp['policies']==[j.ref(ROOT/p) for p in paths],'exact source policy lineage')
    instructions=policy.readref(job['instructions'],private=True).decode('utf8').replace('\r\n','\n')
    for path in paths:
        original=(ROOT/path).read_text('utf8')
        if path.endswith('quality-workflow.md'):ranges=[('## Source and scope','## Autonomous stages'),('## Completion, correction, and publication',None)]
        elif path.endswith('bukhari-adoption.md'):ranges=[('## Text authority and alignment','## Execution methods and evidence')]
        elif path.endswith('bukhari-source-decision.md'):ranges=[('## Identity','## Rights rationale and residual risk')]
        else:ranges=[(None,None)]
        for first,last in ranges:
            a=0 if first is None else original.index(first);z=len(original) if last is None else original.index(last,a)
            need(instructions.count(original[a:z])==1,'complete exact source policy exposure')
    actual=c.validate_exposure(policy,spec['host']['path'],spec['job']['path'],spec['job']['sha256'],Path(spec['job']['path']).with_name('task.txt'))
    need(actual==load(policy,spec['exposure']),'actual source exposure')
    actor=h.validate(policy,spec['host']['path'])
    need(actor['sessionId']not in excluded and actor['sessionId']!=actor['coordinator']['sessionId'],'independent fresh source actor')
    need(job['role']==actor['role']==role and actor['input']==job['input'],'actual source role/input')
    need(len(actor['outputs'])==1 and {k:actor['outputs'][0][k] for k in ('path','sha256','bytes')}==spec['review'],'actual output')
    records=[]
    for ref in load(policy,job['export'])['views']:
        view=load(policy,ref);closed(view,('kind','records'));need(view['kind']=='grouped-evidence','source view shape');records.extend(view['records'])
    excluded.update((actor['sessionId'],actor['coordinator']['sessionId']))
    return job,inp,load(policy,spec['review']),actor,records


def qualify(policy,input_ref):
    inp=load(policy,input_ref)
    closed(inp,('version','kind','oldInput','oldProof','oldPlan','source','ledger','graph','junction','heldQa','correction','finalQa','failedAttemptStatus','failedAttemptScript','failedAttemptRejection','validators'))
    need(type(inp['version'])is int and inp['version']==2 and inp['kind']=='private-source-graph-dialogue-input-v2','source successor identity')
    need(inp['validators']==modules(),'frozen successor validators')
    base=old.qualify(policy,inp['oldInput']);need(base==load(policy,inp['oldProof']),'authentic historical source qualification')
    oi=load(policy,inp['oldInput']);need(oi['oldPlan']==inp['oldPlan'] and inp['source']==base['source'] and inp['ledger']==base['ledger'],'unchanged base/source/ledger')
    source=load(policy,inp['source']);ledger=load(policy,inp['ledger']);graph=load(policy,base['graph'])
    ids=old.scope(source,[UNIT]);ctx=[uid for uid in ids if uid!=UNIT]
    failed_actor,failed_script=failed_attempt(policy,inp)
    excluded=set(base['sessionIds'])|{failed_actor,'01a22232-ea37-7fd3-a523-65c3bb196325'};actors=[];stages={}
    for key,role,policies in [('junction','source-graph-correction',(DELTA,)),('heldQa','source-supplement-review',(DISPUTE,)),('correction','source-graph-correction',(TOPOLOGY,)),('finalQa','source-supplement-review',(DISPUTE,TOPOLOGY))]:
        stages[key]=authenticate(policy,inp[key],role,inp['source'],inp['ledger'],excluded,policies)
        actors.append(stages[key][3]['sessionId'])
        job,si,sr,sa,records=stages[key]
        common={'source-unit','graph-unit-header','graph-unit-collection','registered-identity'}
        extra={'graph-delta-metadata','historical-interpretation-data','prior-case-data','unqualified-conflicting-finding'} if key=='junction' else {'source-exclusion','attribution-revision-metadata','finding-and-criterion-data'}|({'actual-affected-qa-data','actual-adjudication-data'} if key=='correction' else {'actual-correction-data'})
        need(all(r['kind']in common|extra for r in records),'closed source record namespace')
        shapes={'source-unit':'kind source wordSpans','graph-unit-header':'kind unitId fields','graph-unit-collection':'kind unitId collection rows','registered-identity':'kind identity','source-exclusion':'kind exclusion','historical-interpretation-data':'kind criterion','prior-case-data':'kind case','unqualified-conflicting-finding':'kind data','finding-and-criterion-data':'kind data','actual-correction-data':'kind review','actual-affected-qa-data':'kind review','actual-adjudication-data':'kind review','graph-delta-metadata':'kind input targets','attribution-revision-metadata':'kind input ownedUnitIds'}
        for record in records:closed(record,shapes[record['kind']].split())
        metadata=dict(kind='graph-delta-metadata',input=job['input'],targets=si['targets']) if key=='junction' else dict(kind='attribution-revision-metadata',input=job['input'],ownedUnitIds=[UNIT])
        need([r for r in records if r['kind']==metadata['kind']]==[metadata],'exact single source metadata')
    dj,di,dr,dh,dv=stages['junction']
    need(inp['junction']['review']['sha256']=='429fa9f5a7cf77746356ab064d60a04b116982685e1307b4acf002be76cdd35e','exact preserved adjudication')
    need(di['graph']==base['graph'] and di['validator']==j.ref(delta.__file__) and di['targets']==[dict(unitId=UNIT,edgeId='e4',pathIds=['p1'])] and di['contextUnitIds']==ids,'exact bounded original allegation')
    old.simple_views(dv,source,graph,ledger,ids,exclusions=False)
    preparation=load(policy,di['preparationData']);conflict=load(policy,preparation['conflictData'])
    need(preparation['originRawSha256']=='47fa2059d2b5690746672ade23dffd56b4c3a0b8d0edb1218d10b11a9b3eec61' and h.sha(policy.path(preparation['origin'],private=True).read_bytes())==preparation['originRawSha256'],'actual historical criterion origin')
    origin=h.parse(policy.path(preparation['origin'],private=True).read_bytes())
    need(preparation['criterion']==origin['criterion'] and preparation['cases']==[r for r in origin['caseDecisions']if r['unitId']==UNIT],'exact historical criterion/case')
    need(conflict['sourceScript']==inp['failedAttemptScript'] and conflict['completionCredit']is False,'exact failed script linkage')
    for key in ('actionableFindingScript','originalHoldListScript','originalVerdictScript','unitJudgmentScript'):need(failed_script.count(conflict[key])==1,'original authored field retained verbatim')
    need([r for r in dv if r['kind']=='historical-interpretation-data']==[dict(kind='historical-interpretation-data',criterion=preparation['criterion'])] and [r for r in dv if r['kind']=='prior-case-data']==[dict(kind='prior-case-data',case=case)for case in preparation['cases']] and [r for r in dv if r['kind']=='unqualified-conflicting-finding']==[dict(kind='unqualified-conflicting-finding',data=conflict)],'complete exact junction history exposure')
    result=delta.validate(dr,source,graph,ledger,di['targets'],input_sha256=dj['input']['sha256'])
    need(dr['verdict']=='delta-complete' and result['candidate']==graph and not result['changes'] and not result['heldTargets'],'actual unchanged adjudication')
    qj,qi,qr,qh,qv=stages['heldQa'];qd=load(policy,qi['findingData'])
    need(inp['heldQa']['review']['sha256']=='130779cdb4be142c35a58327eb7979b8f3f87e6fea85ff76ed2413a396ae8711','exact original QA HOLD')
    need(qi['graph']==base['graph'] and qi['validator']==j.ref(qa.__file__) and qi['ownedUnitIds']==[UNIT] and qi['contextUnitIds']==ctx,'held QA exact scope')
    need(qi['correctionReview']==inp['junction']['review'] and qi['correctionHost']==inp['junction']['host'] and qi['correctionExposure']==inp['junction']['exposure'],'actual original adjudication lineage')
    need(qi['findingData']['sha256']=='2dc08e7297ffe1247148df52d454b856dfd915b45875ae760d7d058836a3ea4d','preserved original uncommitted finding data')
    need(qd['originalAuthoredFields']==conflict and qd['originalAllegation']==preparation['conflictData'] and qd['criterion']==preparation['criterion'] and qd['priorCase']==preparation['cases'],'original failed finding/criterion linkage')
    old.simple_views(qv,source,graph,ledger,ids,exclusions=True)
    need([r['data']for r in qv if r['kind']=='finding-and-criterion-data']==[qd] and [r['review']for r in qv if r['kind']=='actual-correction-data']==[dr],'exact original history exposure')
    held_result=qa.validate(qr,source,graph,ledger,owned_ids=[UNIT],context_ids=ctx,original_findings=qd['findings'],input_sha256=qj['input']['sha256'])
    need(held_result['verdict']=='AFFECTED_QA_HOLD' and held_result['unresolvedOriginalFindings']==[],'preserved original HOLD and resolved attribution allegation')
    findings=[f for f in qr['qa']['findings']if f['status']=='hold'];need([f['id']for f in findings]==list(topology.FINDINGS),'exact two dialogue holds')
    cj,ci,cr,ch,cv=stages['correction'];cd=load(policy,ci['findingData'])
    need(ci['graph']==base['graph'] and ci['validator']==j.ref(topology.__file__) and ci['ownedUnitIds']==[UNIT] and ci['contextUnitIds']==ctx,'exact bounded correction input')
    for key,spec_key in [('sourceQaReview','review'),('sourceQaHost','host'),('sourceQaExposure','exposure')]:need(ci[key]==inp['heldQa'][spec_key],'actual held QA lineage')
    need(cd['findings']==findings and cd['currentQa']==qr and cd['originalFinding']==qd['findings'] and cd['originalAuthoredFields']==qd['originalAuthoredFields'] and cd['originalAllegation']==qd['originalAllegation'] and cd['priorCriterion']==qd['criterion'] and cd['priorCase']==qd['priorCase'] and cd['originalResolution']==qr['resolutions'] and cd['adjudicationReview']==inp['junction']['review'],'complete correction finding history')
    old.simple_views(cv,source,graph,ledger,ids,exclusions=True)
    need([r['data']for r in cv if r['kind']=='finding-and-criterion-data']==[cd] and [r['review']for r in cv if r['kind']=='actual-affected-qa-data']==[qr] and [r['review']for r in cv if r['kind']=='actual-adjudication-data']==[dr],'complete correction history exposure')
    candidate,proposed=topology.propose(cr,source,graph,ledger,input_sha256=cj['input']['sha256'],original_findings=findings)
    need(cr['verdict']=='revision-complete' and not proposed['held'] and proposed['changedUnitIds']==[UNIT] and candidate==load(policy,inp['graph']),'exact supported immutable candidate')
    fj,fi,fr,fh,fv=stages['finalQa'];fd=load(policy,fi['findingData']);all_findings=qd['findings']+findings
    need(fi['graph']==inp['graph'] and fi['validator']==j.ref(qa.__file__) and fi['ownedUnitIds']==[UNIT] and fi['contextUnitIds']==ctx,'complete final QA scope')
    for key,spec_key in [('correctionReview','review'),('correctionHost','host'),('correctionExposure','exposure')]:need(fi[key]==inp['correction'][spec_key],'actual correction lineage')
    for key,spec_key in [('sourceQaReview','review'),('sourceQaHost','host'),('sourceQaExposure','exposure')]:need(fi[key]==inp['heldQa'][spec_key],'actual final QA prior hold')
    need(fd['findings']==all_findings and fd['actualHeldQa']==qr and fd['actualAdjudication']==dr and fd['originalAuthoredFields']==qd['originalAuthoredFields'] and fd['originalAllegation']==qd['originalAllegation'] and fd['criterion']==qd['criterion'] and fd['priorCase']==qd['priorCase'] and fd['originalResolution']==qr['resolutions'],'all original findings/history retained')
    old.simple_views(fv,source,candidate,ledger,ids,exclusions=True)
    need([r['data']for r in fv if r['kind']=='finding-and-criterion-data']==[fd] and [r['review']for r in fv if r['kind']=='actual-correction-data']==[cr],'complete final QA evidence exposure')
    final=qa.validate(fr,source,candidate,ledger,owned_ids=[UNIT],context_ids=ctx,original_findings=all_findings,input_sha256=fj['input']['sha256'])
    need(final['verdict']=='AFFECTED_QA_PASS','remaining current source hold')
    before={u['id']:u for u in graph['units']};after={u['id']:u for u in candidate['units']};retained=[]
    for u in source['units']:
        if u['id']==UNIT:continue
        need(all(before[uid]==after[uid]for uid in old.scope(source,[u['id']])),'changed governing dependency prevents source reuse');retained.append(u['id'])
    return dict(version=2,kind='private-qualified-source-graph-dialogue-v2',input=input_ref,source=inp['source'],ledger=inp['ledger'],graph=inp['graph'],historicalInput=inp['oldInput'],historicalProof=inp['oldProof'],retainedSourceQaUnitIds=retained,revisedSourceQaUnitIds=[UNIT],sourceQaCheckedUnitIds=[u['id']for u in source['units']],currentEdges=sum(len(u['edges'])for u in candidate['units']),originalFailedPilotCompletionCredit=False,originalFailedAttempt=dict(status=inp['failedAttemptStatus'],script=inp['failedAttemptScript'],rejection=inp['failedAttemptRejection'],sessionId=failed_actor),originalHeldQa=inp['heldQa'],correction=inp['correction'],affectedQa=inp['finalQa'],sourceQaResult=final,originalFindingAccounting=fr['resolutions'],sessionIds=sorted(excluded),freshSourceSessionIds=base['freshSourceSessionIds']+actors,historicalBook=base['historicalBook'],humanReview='unreviewed',bilingualAuditComplete=False,publicationAuthorized=False,limits=['Original uncommitted pilot has zero completion credit; its allegation and the two later authenticated holds retain explicit independent resolution.','107 exact unchanged source components are inherited; one corrected source component has fresh complete affected QA.','Prior source qualification remains historical; no prior capture is rebound to this graph. Current bilingual audit and publication gates remain mandatory.'])
