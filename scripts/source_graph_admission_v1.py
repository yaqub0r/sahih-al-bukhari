"""Composite source qualification with authentic unchanged-component reuse.

No synthetic whole-graph extraction host is produced by this adapter.
"""
import importlib.util
import re
from pathlib import Path
from scripts import review_capture_compat_v1 as capture
from scripts import historical_friday_admission_v1 as historical
from scripts import graph_delta_review_v1 as delta
from scripts import source_graph_qa_v1 as full_qa
from scripts import graph_attribution_revision_v1 as attribution
from scripts import graph_attribution_qa_v1 as affected_qa
from scripts import reference_comparison_indexed_v1 as indexed
h,j = capture.h,capture.j
ROOT = Path(__file__).resolve().parents[1]
POLICIES = ('AGENTS.md','docs/translation/quality-workflow.md','docs/translation/bukhari-adoption.md','docs/translation/bukhari-source-decision.md','docs/translation/hadith-structure.md','docs/translation/hadith-structure-v2.md','docs/decisions/friday-workflow-repair-and-reference-v1.md')
CODEC_SHA = '1f70641524b4f09ba5b67de274c7430d6ac53416bc3d097743ca9f11ca176439'
FULL_QA_SHA = '363fe3026c9fe95ef2bfaa680ef376a8de001f254025196da5654c43c3fc3f43'
BASE_GRAPH_SHA = '71128dd108f8d660a1cb7c0bb128cc62e290991bb9f3b7942ee0517791eba265'
TRANSITIONS = (('bukhari-l005564','edges','e17','mode','uncertain','explicit'),('bukhari-l005564','paths','p7','status','uncertain','complete'))

def load(policy,ref): return h.parse(policy.readref(ref,private=True))

def authenticate(policy,spec,stage,source_ref,ledger_ref,excluded):
    h.closed(spec,('job','host','exposure','review'))
    for ref in spec.values(): policy.readref(ref,private=True)
    job = load(policy,spec['job']); inp = load(policy,job['input'])
    h.need(inp['source'] == source_ref and inp['ledger'] == ledger_ref, 'immutable source and identity ledger')
    paths = POLICIES + (('docs/decisions/friday-graph-delta-and-evidence-reuse-v1.md',) if stage in ('delta','full') else ('docs/decisions/friday-source-qa-attribution-repair-v1.md',))
    if stage == 'full': paths += ('docs/decisions/friday-preserved-extraction-lineage-v1.md',)
    h.need(inp['policies'] == [j.ref(ROOT/p) for p in paths], 'exact source-stage policies')
    instructions = policy.readref(job['instructions'],private=True).decode('utf8').replace('\r\n','\n')
    for path,ref in zip(paths,inp['policies']):
        original = policy.readref(ref).decode('utf8').replace('\r\n','\n')
        if path.endswith('quality-workflow.md'): ranges = [('## Source and scope','## Autonomous stages'),('## Completion, correction, and publication',None)]
        elif path.endswith('bukhari-adoption.md'): ranges = [('## Text authority and alignment','## Execution methods and evidence')]
        elif path.endswith('bukhari-source-decision.md'): ranges = [('## Identity','## Rights rationale and residual risk')]
        else: ranges = [(None,None)]
        for first,last in ranges:
            a = 0 if first is None else original.index(first); z = len(original) if last is None else original.index(last,a)
            h.need(instructions.count(original[a:z]) == 1, 'complete exact source-policy section exposure')
    actual = capture.validate_exposure(policy,spec['host']['path'],spec['job']['path'],spec['job']['sha256'],Path(spec['job']['path']).with_name('task.txt'))
    h.need(actual == load(policy,spec['exposure']), 'actual source-stage exposure')
    host = h.validate(policy,spec['host']['path']); role = 'source-graph-correction' if stage in ('delta','attribution') else 'source-supplement-review'
    h.need(host['role'] == role and host['input'] == job['input'] and host['sessionId'] not in excluded, 'fresh independent source role/input')
    h.need(len(host['outputs']) == 1 and {k:host['outputs'][0][k] for k in ('path','sha256','bytes')} == spec['review'], 'exact actual source-stage output')
    export = load(policy,job['export']); records=[]
    for ref in export['views']:
        view=load(policy,ref); h.closed(view,('kind','records'));h.need(view['kind']=='grouped-evidence','source evidence shape');records.extend(view['records'])
    return job,inp,host,records

def scope(source,owned):
    by={u['id']:u for u in source['units']}; ids=set(owned);h.need(ids<=set(by),'valid owned source')
    pending=[c for uid in owned for c in by[uid]['contextIds']]
    while pending:
        uid=pending.pop();h.need(uid in by,'governing context exists')
        if uid not in ids:ids.add(uid);pending.extend(by[uid]['contextIds'])
    return [u['id']for u in source['units']if u['id']in ids]

def simple_views(records,source,graph,ledger,ids,*,exclusions):
    rows=[r for r in records if r['kind']=='source-unit']; expected=[u for u in source['units']if u['id']in ids]
    h.need([r['source']for r in rows]==expected,'complete ordered source/context exposure')
    h.need(all(r['wordSpans']==indexed.word_spans(r['source']['arabic'])for r in rows),'exact source offsets')
    gs=[u for u in graph['units']if u['id']in ids];headers=[r for r in records if r['kind']=='graph-unit-header'];collections=('segments','nodes','edges','paths','reports')
    h.need(headers==[dict(kind='graph-unit-header',unitId=u['id'],fields={k:v for k,v in u.items()if k not in collections})for u in gs],'complete graph headers')
    h.need([r for r in records if r['kind']=='graph-unit-collection']==[dict(kind='graph-unit-collection',unitId=u['id'],collection=key,rows=u[key])for u in gs for key in collections],'complete graph collection exposure')
    names={n['nameId']for u in gs for n in u['nodes']if n['nameId']is not None}
    if exclusions:names.add('prophet-muhammad')
    h.need([r['identity']for r in records if r['kind']=='registered-identity']==[n for n in ledger['identities']if n['id']in names],'complete exact registered identities')
    if exclusions:h.need([r['exclusion']for r in records if r['kind']=='source-exclusion']==source['exclusions'],'complete source exclusions')

def full_views(policy,records,inp,source,graph,ledger):
    h.need(inp['graphCodec']['sha256']==CODEC_SHA,'reviewed immutable graph codec')
    path=policy.path(inp['graphCodec']['path'],private=True);policy.readref(inp['graphCodec'],private=True)
    spec=importlib.util.spec_from_file_location('_source_qa_frozen_codec',path);codec=importlib.util.module_from_spec(spec);spec.loader.exec_module(codec)
    meta=records[0]
    # Original metadata binds its input separately in qualify; decode every row.
    def rows(kind):return [r for obj in records if obj['kind']==kind for r in obj['rows']]
    def ordered(kind):
        values=rows(kind);h.need([r[0]for r in values]==list(range(len(values))),'complete table indices');return [r[1]for r in values]
    reconstructed=dict(units=ordered('source-units'))
    for key in source:
        if key!='units':reconstructed[key]=ordered('source-header-'+key) if type(source[key])is list else next(r['value']for r in records if r['kind']=='source-header-value'and r['key']==key)
    h.need(reconstructed==source,'complete original source exposure')
    packed={**meta['graphHeader'],'strings':ordered('graph-string-table'),'graphTable':{**meta['graphTableHeader'],'units':ordered('graph-unit-table')}}
    h.need(codec.unpack_graph(packed)==graph,'complete current graph exposure')
    needed={n['nameId']for u in graph['units']for n in u['nodes']if n['nameId']is not None}
    h.need(codec.unpack_identities(rows('registered-identities'))==[n for n in ledger['identities']if n['id']in needed],'complete identity exposure')
    h.need(meta['identityColumns']==codec.IDENTITY_COLUMNS and meta['renderingColumns']==codec.RENDERING_COLUMNS,'exact identity table schema')

def qualify(policy,input_ref):
    inp=load(policy,input_ref)
    h.closed(inp,('version','kind','oldPlan','source','ledger','delta','deltaGraph','fullQa','attribution','graph','affectedQa','validators'))
    h.need(inp['version']==1 and inp['kind']=='private-source-graph-composite-input-v1','source composite input')
    modules={'admission':__file__,'historical':historical.__file__,'delta':delta.__file__,'fullQa':full_qa.__file__,'attribution':attribution.__file__,'affectedQa':affected_qa.__file__}
    h.need(inp['validators']=={k:j.ref(path)for k,path in modules.items()},'frozen composite validators')
    old=historical.qualify(policy,inp['oldPlan']);old_refs=old['plan']['wholeInput']['artifacts']
    h.need(old_refs['graph']['sha256']==BASE_GRAPH_SHA and old_refs['source']==inp['source'] and old_refs['ledger']==inp['ledger'],'exact qualified historical base')
    source=load(policy,inp['source']);ledger=load(policy,inp['ledger']);base_graph=old['data']['graph'];excluded=set(old['sessionIds']);actors=[];records={};inputs={};jobs={}
    for stage,key in [('delta','delta'),('full','fullQa'),('attribution','attribution'),('affected','affectedQa')]:
        job,stage_input,host,views=authenticate(policy,inp[key],stage,inp['source'],inp['ledger'],excluded)
        excluded.update((host['sessionId'],host['coordinator']['sessionId']));actors.append(host['sessionId']);records[stage]=views;inputs[stage]=stage_input;jobs[stage]=job
    di=inputs['delta'];h.need(di['graph']==old_refs['graph'] and di['validator']==j.ref(delta.__file__),'delta exact old graph/code')
    expected={('bukhari-l005361','e3',()),('bukhari-l005411','e5',()),('bukhari-l005429','e5',()),('bukhari-l005615','e7',()),('bukhari-l005564','e17',('p7',))}
    h.need(len(di['targets'])==5 and {(r['unitId'],r['edgeId'],tuple(r['pathIds']))for r in di['targets']}==expected,'only original five targets')
    ids=scope(source,[r['unitId']for r in di['targets']]);h.need(di['contextUnitIds']==ids,'complete original delta source/context')
    simple_views(records['delta'],source,base_graph,ledger,ids,exclusions=False)
    preparation=load(policy,di['preparationData'])
    h.need([r for r in records['delta']if r['kind']=='graph-delta-metadata']==[dict(kind='graph-delta-metadata',input=jobs['delta']['input'],targets=di['targets'])], 'exact delta metadata')
    h.need([r['criterion']for r in records['delta']if r['kind']=='historical-interpretation-data']==[preparation['criterion']] and [r['case']for r in records['delta']if r['kind']=='prior-case-data']==preparation['cases'], 'exact prior interpretation exposure')
    h.need(all(r['kind']in {'graph-delta-metadata','historical-interpretation-data','prior-case-data','source-unit','graph-unit-header','graph-unit-collection','registered-identity'}for r in records['delta']), 'closed delta record kinds')
    dr=load(policy,inp['delta']['review']);dv=delta.validate(dr,source,base_graph,ledger,di['targets'],input_sha256=jobs['delta']['input']['sha256'],allowed_transitions=TRANSITIONS)
    h.need(dr['verdict']=='delta-complete' and not dv['heldTargets'] and dv['candidate']==load(policy,inp['deltaGraph']),'exact supported five-target graph')
    middle=dv['candidate'];qi=inputs['full'];qr=load(policy,inp['fullQa']['review'])
    h.need(qi['graph']==inp['deltaGraph'] and qi['baseGraph']==old_refs['graph'] and qi['validator']==j.ref(full_qa.__file__) and qi['correctionReview']==inp['delta']['review'] and qi['correctionHost']==inp['delta']['host'],'complete QA exact delta lineage')
    h.need(records['full'][0]['kind']=='qa-metadata' and records['full'][0]['input']==jobs['full']['input'],'full QA metadata input')
    full_views(policy,records['full'],qi,source,middle,ledger)
    h.need(inp['fullQa']['review']['sha256']==FULL_QA_SHA and qr['verdict']=='SOURCE_QA_HOLD', 'this scoped repair retains the exact original full QA HOLD')
    meta=records['full'][0];names={n['nameId']for u in middle['units']for n in u['nodes']if n['nameId']is not None}
    strings=[row for r in records['full']if r['kind']=='graph-string-table'for row in r['rows']]
    h.need(meta['unitIds']==[u['id']for u in source['units']] and meta['sourceHeaderKeys']==[k for k in source if k!='units'], 'complete full QA metadata inventories')
    h.need(meta['counts']==dict(sourceUnits=len(source['units']),graphUnits=len(middle['units']),edges=sum(len(u['edges'])for u in middle['units']),strings=len(strings),identities=len(names)), 'exact full QA metadata counts')
    h.need([r['criterion']for r in records['full']if r['kind']=='operational-criterion-data']==[preparation['criterion']], 'full QA exact operational criterion exposure')
    h.need(sum(r['kind']=='qa-metadata'for r in records['full'])==1 and all(r['kind']in {'qa-metadata','operational-criterion-data','actual-correction-data','source-header-exclusions','graph-string-table','source-units','graph-unit-table','registered-identities'}for r in records['full']), 'closed complete QA record kinds')
    h.need([r['review']for r in records['full']if r['kind']=='actual-correction-data']==[dr],'full QA sees exact delta')
    qv=full_qa.validate(qr,source,middle,ledger,input_sha256=jobs['full']['input']['sha256'])
    target='bukhari-l005564';index=[u['id']for u in source['units']].index(target)
    h.need(qr['unitDecisions'][index][1]=='pass' and next(r[2]for r in qr['edgeDecisions']if r[:2]==[index,'e17'])=='pass' and not any(f['unitId']==target and f['status']=='hold'for f in qr['findings']),'independent complete source QA must support bounded5564transition')
    held=[f for f in qr['findings']if f['status']=='hold'];owned=[u['id']for u in source['units']if u['id']in {f['unitId']for f in held}]
    h.need(owned==['bukhari-l005470','bukhari-l005548','bukhari-l005556','bukhari-l005572'],'exact new held attribution scope')
    h.need(all(uid in owned for uid,edge in qv['heldTargets']),'unresolved full QA hold outside correction scope')
    h.need(len(qr['agentFixableHolds'])==len(held)==len(owned), 'every original global hold has one explicit finding')
    global_bindings=[]
    for statement in qr['agentFixableHolds']:
        matches=re.findall(r'bukhari-l[0-9]+',statement)
        h.need(len(matches)==1 and matches[0]in owned and matches[0]not in [row['unitId']for row in global_bindings], 'unique exhaustive original global hold scope')
        finding=next(f for f in held if f['unitId']==matches[0]);global_bindings.append(dict(unitId=matches[0],findingId=finding['id'],originalGlobalHold=statement))
    ai=inputs['attribution'];ar=load(policy,inp['attribution']['review'])
    h.need(ai['graph']==inp['deltaGraph'] and ai['validator']==j.ref(attribution.__file__) and ai['ownedUnitIds']==owned,'exact attribution source/graph/code/scope')
    h.need(ai['sourceQaHost']==inp['fullQa']['host'] and ai['sourceQaExposure']==inp['fullQa']['exposure'] and load(policy,ai['findingData'])['findings']==qr['findings'],'actual full QA findings')
    h.need(load(policy,ai['findingData'])['criterion']==preparation['criterion'] and load(policy,ai['findingData'])['limits']==qr['limits'],'exact attribution criterion and original QA limits')
    ids=scope(source,owned);ctx=[uid for uid in ids if uid not in owned];h.need(ai['contextUnitIds']==ctx,'complete attribution context')
    simple_views(records['attribution'],source,middle,ledger,ids,exclusions=True)
    allowed={'attribution-revision-metadata','finding-and-criterion-data','source-exclusion','source-unit','graph-unit-header','graph-unit-collection','registered-identity'}
    h.need(all(r['kind']in allowed for r in records['attribution']) and [r for r in records['attribution']if r['kind']=='attribution-revision-metadata']==[dict(kind='attribution-revision-metadata',input=jobs['attribution']['input'],ownedUnitIds=owned)], 'exact attribution metadata/record kinds')
    h.need([r['data']for r in records['attribution']if r['kind']=='finding-and-criterion-data']==[load(policy,ai['findingData'])],'attribution sees actual findings')
    graph,av=attribution.propose(ar,source,middle,ledger,input_sha256=jobs['attribution']['input']['sha256'],target_ids=owned)
    h.need(ar['verdict']=='revision-complete' and not av['heldUnitIds'] and av['changedUnitIds']==owned and graph==load(policy,inp['graph']),'exact current attribution graph')
    fi=inputs['affected'];fr=load(policy,inp['affectedQa']['review'])
    h.need(fi['graph']==inp['graph'] and fi['validator']==j.ref(affected_qa.__file__) and fi['ownedUnitIds']==owned and fi['contextUnitIds']==ctx,'exact affected QA scope/code/graph')
    h.need(fi['correctionReview']==inp['attribution']['review'] and fi['correctionHost']==inp['attribution']['host'] and fi['sourceQaHost']==inp['fullQa']['host'] and load(policy,fi['findingData'])['findings']==qr['findings'],'affected QA exact correction/original findings')
    h.need(fi['sourceQaExposure']==inp['fullQa']['exposure'] and load(policy,fi['findingData'])['criterion']==preparation['criterion'] and load(policy,fi['findingData'])['limits']==qr['limits'],'exact affected QA exposure/criterion/limits')
    simple_views(records['affected'],source,graph,ledger,ids,exclusions=True)
    h.need(all(r['kind']in allowed|{'actual-correction-data'} for r in records['affected']) and [r for r in records['affected']if r['kind']=='attribution-revision-metadata']==[dict(kind='attribution-revision-metadata',input=jobs['affected']['input'],ownedUnitIds=owned)], 'exact affected QA metadata/record kinds')
    h.need([r['review']for r in records['affected']if r['kind']=='actual-correction-data']==[ar] and [r['data']for r in records['affected']if r['kind']=='finding-and-criterion-data']==[load(policy,fi['findingData'])],'affected QA complete finding/correction exposure')
    fv=affected_qa.validate(fr,source,graph,ledger,owned_ids=owned,context_ids=ctx,original_findings=held,input_sha256=jobs['affected']['input']['sha256'])
    h.need(fv['verdict']=='AFFECTED_QA_PASS','remaining affected source issue')
    old_by={u['id']:u for u in middle['units']};new_by={u['id']:u for u in graph['units']};retained=[]
    for n,u in enumerate(source['units']):
        uid=u['id']
        if uid in owned:continue
        deps=scope(source,[uid]);h.need(all(old_by[c]==new_by[c]for c in deps),'unchanged unit/governing graph dependency required')
        h.need(qr['unitDecisions'][n][1]=='pass' and all(r[2]=='pass'for r in qr['edgeDecisions']if r[0]==n) and not any(f['unitId']==uid and f['status']=='hold'for f in qr['findings']),'only complete old source pass components reused')
        retained.append(uid)
    return dict(version=1,kind='private-qualified-source-graph-composite-v1',input=input_ref,source=inp['source'],ledger=inp['ledger'],graph=inp['graph'],baseGraph=old_refs['graph'],retainedSourceQaUnitIds=retained,revisedSourceQaUnitIds=owned,sourceQaCheckedUnitIds=[u['id']for u in source['units']],currentEdges=sum(len(u['edges'])for u in graph['units']),originalFullQaVerdict=qr['verdict'],originalFullQa=inp['fullQa'],affectedQa=inp['affectedQa'],sourceQaResult=fv,originalGlobalHoldAccounting=[{**row,'resolution':next(r for r in fr['resolutions']if r['findingId']==row['findingId'])}for row in global_bindings],delta=inp['delta'],attribution=inp['attribution'],sessionIds=sorted(excluded),freshSourceSessionIds=actors,historicalBook=old['book'],humanReview='unreviewed',bilingualAuditComplete=False,publicationAuthorized=False,limits=['Original full source QA remains HOLD;104complete unchanged components and4fresh corrected components are explicitly qualified here.','Historical extraction and every actual new correction/review remain separately bound; no synthetic whole-graph capture.','All original source/identity/policy dependencies and genuine uncertainties remain; full current bilingual audit and publication gates still required.'])
