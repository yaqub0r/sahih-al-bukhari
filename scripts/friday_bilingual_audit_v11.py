"""Current bilingual audit with explicit composite lineage and exact local reuse.

Packing has no admission authority. Semantic judgments and actual host exposure
remain separate from derived coverage accounting. Historical B10 is immutable.
"""
from pathlib import Path
import copy
from scripts import historical_friday_admission_v1 as historical
from scripts import source_graph_admission_v1 as sources
from scripts import translation_revision_admission_v1 as english
from scripts import review_capture_compat_v3 as capture
from scripts import isnad_review_wire_v2 as wire
from scripts import review_context_codec_v1 as context_codec
b = historical.engine()
h, j = capture.h, capture.j
ROOT = Path(__file__).resolve().parents[1]
need, closed, text = b.need, b.closed, b.text
CHECKS = b.CHECKS
POLICIES = ('AGENTS.md','docs/translation/quality-workflow.md',
 'docs/translation/bukhari-adoption.md','docs/translation/bukhari-source-decision.md',
 'docs/translation/hadith-structure.md','docs/translation/hadith-structure-v2.md',
 'docs/decisions/friday-workflow-repair-and-reference-v1.md',
 'docs/decisions/friday-current-bilingual-audit-v11.md')
LIMITS = [
 'Human scholarly review remains unreviewed; textual attribution does not establish historical personal hearing or contact.',
 'Complete independent bilingual audit uses explicitly qualified bounded reviews and fresh closure; no single worker whole-scope reread is claimed.',
 'Exact unchanged historical partials, if any, retain their actual old captures and method; current material and all local dependencies are separately compared.',
 'Current English revision and composite source-graph lineage remain separately authenticated; no old capture is rebound and no fictitious whole-graph extraction session is asserted.',
 'Text-only source and accepted source/editorial/database risks remain; the private English reference grants no redistribution rights or legal clearance.'
]

def load(policy, ref):
 return h.parse(policy.readref(ref,private=True))

def modules():
 return {key:j.ref(path) for key,path in {'audit':__file__,'english':english.__file__,
 'source':sources.__file__,'historical':historical.__file__,'wire':wire.__file__,
 'graphCodec':wire.graph_codec.__file__,'localCodec':wire.local.__file__,'contextCodec':context_codec.__file__,
 'capture':capture.__file__,'host':h.__file__,'runner':j.__file__}.items()}

def data_for(policy, foundation_ref):
 """Exact proposed data only; qualification is mandatory in qualify_foundation."""
 f=load(policy,foundation_ref)
 closed(f, 'version kind oldPlan englishInput englishProof englishCandidate sourceInput sourceProof graph policies validators legacyPartials'.split())
 need(type(f['version'])is int and f['version']==11 and f['kind']=='private-friday-audit-foundation-v11','foundation identity')
 need(f['validators']==modules() and f['policies']==[j.ref(ROOT/p)for p in POLICIES],'frozen audit code and policy')
 old=load(policy,f['oldPlan']);values={k:load(policy,r)for k,r in old['wholeInput']['artifacts'].items()}
 ep=load(policy,f['englishProof']);gp=load(policy,f['sourceProof'])
 need(ep['input']==f['englishInput'] and gp['input']==f['sourceInput'] and gp['graph']==f['graph'],'proof/input bindings')
 need(gp['source']==old['wholeInput']['artifacts']['source'] and gp['ledger']==old['wholeInput']['artifacts']['ledger'],'unchanged historical source and ledger')
 need(ep['source']==gp['source'] and ep['ledger']==gp['ledger'] and load(policy,f['sourceInput'])['oldPlan']==f['oldPlan'],'same actual English/source/ledger historical epoch')
 values['translation']=load(policy,f['englishCandidate']);values['graph']=load(policy,f['graph'])
 values['coreEvidence']=dict(kind='current-qualified-english-revision',input=f['englishInput'],proof=f['englishProof'],sessionIds=ep['sessionIds'])
 values['extractorEvidence']=dict(kind='current-qualified-composite-source-graph',input=f['sourceInput'],proof=f['sourceProof'],sessionIds=gp['freshSourceSessionIds'],inheritedActorCount=len(gp['sessionIds']))
 d=b.Artifacts(values);d.book=gp['historicalBook'];need(d.book['compiled']['units']==[],'only empty historical book compatibility')
 # Historical classification decisions are unchanged review data, not current graph approval.
 historical_book=d.book['book'];d.bookSourceReview=load(policy,historical_book['sourceReview']['review'])
 d.classifications={r['id'].split(':',1)[1]:r for r in d.bookSourceReview['decisions']if r['id'].startswith('classification:')}
 d.foundation=f;d.foundation_ref=foundation_ref;d.old_plan=old;d.excluded=set(ep['sessionIds'])|set(gp['sessionIds'])
 need([u['id']for u in d['source']['units']]==[u['id']for u in d['translation']['units']]==[u['id']for u in d['graph']['units']],'exact ordered current scope')
 b.h2.validate(d['source'],d['graph'],d['ledger'])
 return d

def qualify_foundation(policy, foundation_ref):
 d=data_for(policy,foundation_ref);f=d.foundation
 candidate,proof=english.qualify_final(policy,f['englishInput'])
 need(candidate==d['translation'] and proof==load(policy,f['englishProof']),'authentic current English admission')
 graph_proof=sources.qualify(policy,f['sourceInput'])
 need(graph_proof==load(policy,f['sourceProof']),'authentic current composite source admission')
 d.qualified=True
 return d

def payload(d,owned,ctx):
 packet=b.packet(d,owned,ctx);book=b.codebook(d,owned+ctx)
 return wire.pack(packet,book,graph_version=d['graph']['version'])

def partial_views(d,batch):
 return b.compact_views(payload(d,batch['ownedUnitIds'],batch['contextUnitIds']),11000)

def measure(views):
 return sum(len(j.marker(raw).encode('utf8'))+j.marker(raw).count('\n')for raw in views)

def plan(d):
 ids=[u['id']for u in d['source']['units']];old=d.old_plan;legacy=d.foundation['legacyPartials'];batches=[];used=[]
 need(type(legacy)is list and len(legacy)<=len(old['batches']),'legacy prefix list')
 for i,ref in enumerate(legacy):
  receipt=h.parse(j.checked(ref));need(receipt['verdict']=='PASS','held historical partial in plan')
  ob=old['batches'][i];need(receipt['ownedUnitIds']==ob['ownedUnitIds'] and receipt['contextUnitIds']==ob['contextUnitIds'],'exact historical prefix')
  batches.append(dict(id=ob['id'],mode='historical',ownedUnitIds=ob['ownedUnitIds'],contextUnitIds=ob['contextUnitIds'],legacy=ref))
  used+=ob['ownedUnitIds']
 pending=ids[len(used):];need(used==ids[:len(used)],'source-ordered historical prefix')
 def make(owned):
  ctx=b.dependencies(d['source'],owned,old['semanticDependencies'])
  row=dict(id='batch-'+str(len(batches)+1),mode='fresh',ownedUnitIds=list(owned),contextUnitIds=ctx)
  row['semanticViewBytes']=measure(partial_views(d,row));return row
 def fits(owned):return make(owned)['semanticViewBytes']<=96000
 def add(owned):
  row=make(owned);need(row['semanticViewBytes']<=96000,'complete semantic batch too large');batches.append(row)
 groups=[]
 for uid in pending:
  if not groups or old['chapters'][groups[-1][-1]]!=old['chapters'][uid]:groups.append([])
  groups[-1].append(uid)
 current=[]
 for group in groups:
  if not fits(group):
   if current:add(current);current=[]
   part=[]
   for uid in group:
    if part and not fits(part+[uid]):add(part);part=[]
    part.append(uid)
   if part:add(part)
  elif current and not fits(current+group):add(current);current=list(group)
  else:current+=group
 if current:add(current)
 need([uid for row in batches for uid in row['ownedUnitIds']]==ids,'exactly once ownership')
 old_graph={u['id']:u for u in h.parse(j.checked(old['wholeInput']['artifacts']['graph']))['units']}
 changed=[u['id']for u in d['graph']['units']if u!=old_graph[u['id']]]
 critical=set(old['criticalUnitIds'])|set(changed)|set(d['translation']['revisedUnitIds'])
 critical|={u['id']for u in d['graph']['units']if u['status']=='uncertain' or u.get('reciprocalCommunications')}
 reasons=copy.deepcopy(old['criticalSelectionReasons'])
 for uid in changed:reasons.setdefault(uid,[]).append('Current graph has independently reviewed changes; check exact current bilingual structure.')
 for uid in d['translation']['revisedUnitIds']:reasons.setdefault(uid,[]).append('Current English has an independently audited bounded revision.')
 return dict(version=11,kind='private-friday-bilingual-plan-v11',foundation=d.foundation_ref,contract=b.h2.contract_hash(),unitIds=ids,
  criticalUnitIds=[uid for uid in ids if uid in critical],criticalSelectionReasons=reasons,
  chapters=old['chapters'],semanticDependencies=old['semanticDependencies'],changedGraphUnitIds=changed,
  contextGraphEvidence=old['contextGraphEvidence'],checks=CHECKS,batches=batches,limits=LIMITS)

def validate_plan(d,p):
 need(p==plan(d),'canonical current plan and complete batch ownership')

def context_views(d,p):
 meta={k:v for k,v in p.items()if k!='batches'}
 meta['batches']=[{k:v for k,v in row.items()if k!='legacy'}for row in p['batches']]
 governing=dict(governingSource=d['source'],governingHeadingEnglish=[u for u in d['translation']['units']if b.unitmap(d,'source')[u['id']]['kind']=='heading'])
 historical_data=dict(bookSupplement=d.book['compiled'],historicalSourceDecisions=b.encode_context_source_decisions(d.bookSourceReview['decisions']),sourceLimits=d.book['sourceProof']['limits'],namesLimits=d.book['namesProof']['limits'])
 ids=p['changedGraphUnitIds'];graphs=[u for u in d['graph']['units']if u['id']in ids]
 current=dict(changedGraph=wire.graph_codec.pack_graph(dict(version=d['graph']['version'],units=graphs)),contextGraphExcerpts=b.graph_excerpts(p,d),relevantLedger=b.relevant_ledger(d,list(dict.fromkeys(ids+[r['unitId']for r in p['contextGraphEvidence']]))))
 result=[]
 for value in (meta,governing,historical_data,current):
  packed=context_codec.pack(value);need(context_codec.unpack(packed)==value,'complete exact context inverse')
  result.extend(b.compact_views(packed,30000))
 return result

def policy_sections():
 result=[]
 for p in POLICIES:
  original=(ROOT/p).read_text('utf8')
  if p=='AGENTS.md':ranges=[(None,'## Distribution preparation and publication')]
  elif p.endswith('quality-workflow.md'):ranges=[('## Source and scope','## Autonomous stages'),('## Completion, correction, and publication',None)]
  elif p.endswith('bukhari-adoption.md'):ranges=[('## Text authority and alignment','## Execution methods and evidence')]
  elif p.endswith('bukhari-source-decision.md'):ranges=[('## Identity','## Rights rationale and residual risk')]
  else:ranges=[(None,None)]
  for first,last in ranges:
   start=0 if first is None else original.index(first);end=len(original)if last is None else original.index(last,start)
   result.append((p,original[start:end]))
 return result

def authenticate(policy,spec,*,role,input_ref,views,excluded):
 closed(spec,('job','host','exposure','review'))
 for ref in spec.values():policy.readref(ref,private=True)
 job=load(policy,spec['job']);need(job['input']==input_ref and job['role']==role,'actual stage role and input')
 actual=capture.validate_exposure(policy,spec['host']['path'],spec['job']['path'],spec['job']['sha256'],Path(spec['job']['path']).with_name('task.txt'))
 need(actual==load(policy,spec['exposure']),'actual complete stage exposure')
 host=h.validate(policy,spec['host']['path']);need(host['sessionId']not in excluded and host['sessionId']!=host['coordinator']['sessionId'],'independent fresh stage actor')
 need(host['role']==role and host['input']==input_ref and len(host['outputs'])==1 and {k:host['outputs'][0][k]for k in ('path','sha256','bytes')}==spec['review'],'actual complete stage output')
 export=load(policy,job['export']);need([policy.readref(ref,private=True)for ref in export['views']]==views,'every exact current semantic view exposed')
 instructions=policy.readref(job['instructions'],private=True).decode('utf8').replace('\r\n','\n')
 for path,section in policy_sections():need(instructions.count(section)==1,'complete exact audit policy section')
 return host

def validate_context(review,p,plan_ref):
 closed(review,'version kind plan batchDecisions criticalCasesReviewed findings agentFixableHolds verdict limits'.split())
 need(type(review['version'])is int and review['version']==11 and review['kind']=='private-friday-audit-context-v11' and review['plan']==plan_ref,'current context identity')
 need(review['criticalCasesReviewed']==p['criticalUnitIds'],'all critical selections reviewed')
 need(review['verdict']=='CONTEXT_PASS' and review['findings']==[] and review['agentFixableHolds']==[],'context hold')
 need(type(review['batchDecisions'])is list and len(review['batchDecisions'])==len(p['batches']),'every batch boundary')
 for row,batch in zip(review['batchDecisions'],p['batches']):
  closed(row,('batchId','ownedUnitIds','contextUnitIds','governingDependenciesComplete','reason','addedDependencies'))
  need(row['batchId']==batch['id'] and row['ownedUnitIds']==batch['ownedUnitIds'] and row['contextUnitIds']==batch['contextUnitIds'] and row['governingDependenciesComplete']is True and row['addedDependencies']==[],'new context requirement needs immutable successor plan');text(row['reason'])
 limits(review)

def limits(review):
 need(type(review['limits'])is list and review['limits'],'honest limitations required')
 for value in review['limits']:text(value)

def qualify_context(policy,d,plan_ref,spec):
 p=load(policy,plan_ref);validate_plan(d,p);r=load(policy,spec['review']);validate_context(r,p,plan_ref)
 host=authenticate(policy,spec,role='structure-audit-context',input_ref=plan_ref,views=context_views(d,p),excluded=d.excluded)
 return r,host

def validate_partial(review,d,p,plan_ref,batch):
 closed(review,'version kind plan batchId ownedUnitIds contextUnitIds checks judgments findings agentFixableHolds verdict limits'.split())
 need(type(review['version'])is int and review['version']==11 and review['kind']=='private-friday-audit-partial-v11' and review['plan']==plan_ref,'current partial identity')
 need(review['batchId']==batch['id'] and review['ownedUnitIds']==batch['ownedUnitIds'] and review['contextUnitIds']==batch['contextUnitIds'] and review['checks']==CHECKS,'exact partial scope/dimensions')
 ids=batch['ownedUnitIds']+batch['contextUnitIds'];rows=review['judgments'];need(type(rows)is list and len(rows)==len(ids),'all owned/context units judged')
 for row,uid in zip(rows,ids):
  closed(row,('unitId','dimensions'));need(row['unitId']==uid and type(row['dimensions'])is list and len(row['dimensions'])==len(CHECKS),'all nine explicit judgments')
  for decision in row['dimensions']:
   need(type(decision)is list and len(decision)==2 and decision[0]=='pass','held dimension');text(decision[1])
 need(review['verdict']=='PARTIAL_PASS' and review['agentFixableHolds']==[],'held/incomplete partial')
 b.finding_rows(review['findings'],batch['ownedUnitIds']);limits(review)
 scoped=dict(version=d['graph']['version'],units=[u for u in d['graph']['units']if u['id']in batch['ownedUnitIds']])
 b.h2.validate_audit(scoped,dict(verdict='pass',checkedUnitIds=[u['id']for u in scoped['units']],checks=CHECKS,findings=review['findings'],limits=review['limits']))
 return dict(kind='mechanically-derived-explicit-judgment-coverage-v11',unitFingerprints=b.fingerprints(d,ids),
  occurrenceKeys={kind:{uid:b.keys(b.material(d,uid),kind)for uid in batch['ownedUnitIds']}for kind in ('cue','name','formula')},
  coverageEvidence={uid:CHECKS for uid in ids},findings=review['findings'],limits=review['limits'])

def _qualify_partial(policy,d,p,plan_ref,ch,spec,batch_id,prior_sessions):
 matches=[row for row in p['batches']if row['id']==batch_id and row['mode']=='fresh'];need(len(matches)==1,'unique fresh owner')
 batch=matches[0];review=load(policy,spec['review']);derived=validate_partial(review,d,p,plan_ref,batch)
 host=authenticate(policy,spec,role='structure-audit-partial',input_ref=plan_ref,views=partial_views(d,batch),excluded=d.excluded|{ch['sessionId']}|set(prior_sessions))
 return dict(batchId=batch_id,spec=spec,sessionId=host['sessionId'],ownedUnitIds=batch['ownedUnitIds'],contextUnitIds=batch['contextUnitIds'],derived=derived)


def qualify_reuse(policy,d,p,plan_ref,ch,batch,old_batch,old_data):
 receipt=load(policy,batch['legacy']);closed(receipt,'version kind verdict spec context primaryExcludedSessions sessionId ownedUnitIds contextUnitIds findings validator hostValidator historicalMethod'.split())
 need(receipt['kind']=='private-requalified-b10-partial-v1' and receipt['verdict']=='PASS' and receipt['validator']==j.ref(b.__file__) and receipt['hostValidator']==j.ref(b.host.__file__),'actual legacy validator lineage')
 ctx=receipt['context'];spec=receipt['spec'];old_policy=old_batch.policy
 need(receipt['historicalMethod']==old_policy.coordinator_method and ctx['input']==d.foundation['oldPlan'],'actual historical policy and plan')
 excluded=b.semantic_sessions(old_data);need(receipt['primaryExcludedSessions']==sorted(excluded),'complete historical exclusions')
 review,actor=b.validate_partial(old_policy,ctx['input'],ctx['review'],ctx['evidence'],spec['partial'],spec['evidence'],excluded,batch=old_batch)
 need(actor['sessionId']==receipt['sessionId'] and actor['sessionId']not in d.excluded|{ch['sessionId']},'independent historical partial')
 need(review['ownedUnitIds']==batch['ownedUnitIds']==receipt['ownedUnitIds'] and review['contextUnitIds']==batch['contextUnitIds']==receipt['contextUnitIds'] and review['findings']==receipt['findings'],'immutable original ownership and findings')
 ids=batch['ownedUnitIds']+batch['contextUnitIds'];need(d.old_plan['contract']==p['contract'] and d.old_plan['semanticDependencies']==p['semanticDependencies'] and d.old_plan['chapters']==p['chapters'],'unchanged governing semantic contract/dependencies')
 need(b.dependencies(d['source'],batch['ownedUnitIds'],p['semanticDependencies'])==batch['contextUnitIds'],'complete current governing context')
 for uid in ids:need(b.material(old_data,uid)==b.material(d,uid),'changed material cannot reuse old review: '+uid)
 for kind in ('cue','name','formula'):
  for uid in ids:need(b.keys(b.material(old_data,uid),kind)==b.keys(b.material(d,uid),kind),'changed occurrence cannot reuse')
 need(b.relevant_ledger(old_data,ids)==b.relevant_ledger(d,ids),'complete transitive identity closure unchanged')
 for key in ('source','graph','inventory'):
  need({k:v for k,v in old_data[key].items()if k not in ('units','names','exclusions','candidates')}=={k:v for k,v in d[key].items()if k not in ('units','names','exclusions','candidates')},'governing metadata changed')
 scoped=dict(version=d['graph']['version'],units=[u for u in d['graph']['units']if u['id']in batch['ownedUnitIds']])
 b.h2.validate_audit(scoped,dict(verdict='pass',checkedUnitIds=[u['id']for u in scoped['units']],checks=CHECKS,findings=review['findings'],limits=review['limits']))
 derived=dict(kind='exact-current-reuse-of-authentic-b10-component-v11',unitFingerprints=b.fingerprints(d,ids),
  occurrenceKeys={kind:{uid:b.keys(b.material(d,uid),kind)for uid in batch['ownedUnitIds']}for kind in ('cue','name','formula')},
  coverageEvidence={uid:CHECKS for uid in ids},findings=review['findings'],limits=review['limits']+LIMITS)
 return dict(batchId=batch['id'],spec=spec,legacy=batch['legacy'],sessionId=actor['sessionId'],ownedUnitIds=batch['ownedUnitIds'],contextUnitIds=batch['contextUnitIds'],derived=derived)

def qualify_components(policy,d,plan_ref,context_spec,partials):
 need(getattr(d,'qualified',False),'actual qualified foundation required')
 p=load(policy,plan_ref);cr,ch=qualify_context(policy,d,plan_ref,context_spec)
 need(type(partials)is list and len(partials)==len(p['batches']),'every ordered batch supplied')
 legacy=[load(policy,row['legacy'])for row in p['batches']if row['mode']=='historical']
 refs=[d.foundation['oldPlan']]
 for row in legacy:refs += [row['spec']['partial'],row['spec']['evidence']['host'],row['context']['review'],row['context']['evidence']['host']]
 old_policy=b.host.Policy(policy.root,policy.sessions_root,{'provider':'openai','model':'gpt-6.1-sol','reasoning':'low'})
 result=[];sessions=set()
 with b.QualificationBatch(old_policy,purpose='Exact current reuse of completed historical bilingual partials',expected_refs=refs)as old_batch:
  old_data=b.validate_plan(old_policy,d.old_plan,batch=old_batch)
  for batch,item in zip(p['batches'],partials):
   if batch['mode']=='historical':
    need(item=={'legacy':batch['legacy']},'exact legacy component item')
    proof=qualify_reuse(policy,d,p,plan_ref,ch,batch,old_batch,old_data)
   else:proof=_qualify_partial(policy,d,p,plan_ref,ch,item,batch['id'],sessions)
   need(proof['sessionId']not in sessions,'one independent actor per owned batch');sessions.add(proof['sessionId']);result.append(proof)
 need([uid for proof in result for uid in proof['ownedUnitIds']]==p['unitIds'],'complete exactly once qualified coverage')
 findings=[row for proof in result for row in proof['derived']['findings']];b.finding_rows(findings,p['unitIds'])
 return dict(version=11,kind='private-current-bilingual-components-v11',plan=plan_ref,context=context_spec,contextSessionId=ch['sessionId'],components=result,findings=findings,sessionIds=sorted(sessions|{ch['sessionId']}),limits=LIMITS)

def closure_payload(d,p,components):
 closed(components,'version kind plan context contextSessionId components findings sessionIds limits'.split())
 return dict(kind='complete-current-bilingual-closure-data-v11',plan=components['plan'],checks=CHECKS,
  contextReview=load_for_payload(components['context']['review']),
  partials=[dict(batchId=item['batchId'],ownedUnitIds=item['ownedUnitIds'],contextUnitIds=item['contextUnitIds'],
   rawReview=load_for_payload(item['spec']['review'] if 'review'in item['spec']else item['spec']['partial']),
   reviewSha256=(item['spec'].get('review')or item['spec']['partial'])['sha256'],
   sessionId=item['sessionId'],mode='historical-exact-reuse'if 'legacy'in item else'fresh',derived=dict(kind=item['derived']['kind'],unitFingerprints=item['derived']['unitFingerprints'],coverageEvidence=item['derived']['coverageEvidence'],occurrenceKeyCommitments={kind:b.digest(rows)for kind,rows in item['derived']['occurrenceKeys'].items()},findings=item['derived']['findings'],limits=item['derived']['limits']))for item in components['components']],
  criticalCases=[dict(id=uid,reasons=p['criticalSelectionReasons'][uid],owner=next(row['id']for row in p['batches']if uid in row['ownedUnitIds']),materialFingerprint=b.fingerprints(d,[uid])[uid])for uid in p['criticalUnitIds']],
  crossBoundaries=[dict(batchId=row['id'],ownedUnitIds=row['ownedUnitIds'],contextUnitIds=row['contextUnitIds'])for row in p['batches']],
  findings=components['findings'],limits=LIMITS)

def load_for_payload(ref):return h.parse(j.checked(ref))

def closure_views(d,p,components):
 return b.compact_views(closure_payload(d,p,components),11000)

def validate_closure(review,d,p,input_ref,components):
 closed(review,'version kind input partialDecisions boundaryDecisions criticalDecisions findings agentFixableHolds verdict limits'.split())
 need(type(review['version'])is int and review['version']==11 and review['kind']=='private-friday-audit-closure-v11' and review['input']==input_ref,'actual closure identity')
 for key,expected in [('partialDecisions',[item['batchId']for item in components['components']]),('boundaryDecisions',[row['id']for row in p['batches']]),('criticalDecisions',p['criticalUnitIds'])]:
  rows=review[key];need(type(rows)is list and len(rows)==len(expected),'complete explicit closure decisions')
  for row,identity in zip(rows,expected):
   need(type(row)is list and len(row)==3 and row[0]==identity and row[1]=='pass','closure held/incomplete item');text(row[2])
 need(review['verdict']=='CLOSURE_PASS' and review['agentFixableHolds']==[] and review['findings']==components['findings'],'closure holds or lost findings')
 limits(review);need(all(value in review['limits']for value in LIMITS),'complete composite reuse and rights disclosures')
 audit=dict(verdict='pass',checkedUnitIds=p['unitIds'],checks=CHECKS,findings=review['findings'],limits=review['limits'])
 b.h2.validate_audit(d['graph'],audit);return audit

def qualify_all(policy,foundation_ref,plan_ref,context_spec,partials,closure_input_ref,closure_spec):
 d=qualify_foundation(policy,foundation_ref);p=load(policy,plan_ref)
 components=qualify_components(policy,d,plan_ref,context_spec,partials)
 inp=load(policy,closure_input_ref)
 need(inp==dict(version=11,kind='private-friday-audit-closure-input-v11',foundation=foundation_ref,plan=plan_ref,components=components),'exact authenticated closure input')
 review=load(policy,closure_spec['review']);audit=validate_closure(review,d,p,closure_input_ref,components)
 actor=authenticate(policy,closure_spec,role='structure-audit-closure',input_ref=closure_input_ref,views=closure_views(d,p,components),excluded=d.excluded|set(components['sessionIds']))
 return dict(version=11,kind='private-composite-bilingual-audit-proof-v11',foundation=foundation_ref,plan=plan_ref,
  components=components,closureInput=closure_input_ref,closure=closure_spec,closureSessionId=actor['sessionId'],audit=audit,
  humanReview='unreviewed',checkedUnitIds=p['unitIds'],validators=modules(),limits=LIMITS)
