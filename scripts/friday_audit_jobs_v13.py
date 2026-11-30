"""Prepare immutable Friday audit jobs with explicit hold-preservation wording."""
from pathlib import Path
from scripts import friday_bilingual_audit_v12 as a
j,h=a.j,a.h
ROOT=a.ROOT
PYTHON='C:/Users/yaqub/AppData/Local/Python/bin/python3.14.exe'
COMMON="""Fresh independent bilingual ordered-isnad audit; Arabic is authority. Apply all nine checks and exact supplied policies. No input edits, other agents, old chats/logs, web, later steering, Git or publication. Prior judgments are data, never forced outcomes.
Preserve every actionable finding and held dimension in agentFixableHolds with HOLD verdict; empty lists mean no defects, never a template requirement. Save honest HOLD normally. Explicit means express textual source attribution in its reporting frame, not personal hearing. Missing a hearing formula alone is insufficient for a hold; assess speaker/source/predicate ownership and retain real gaps, suspended/implicit or uncertain relations.
Read metadata, every instruction chunk, then every view in order without rereads. LosslessParts are JSON-pointer container/value pieces: value restores its full subtree; container precedes children; new empty pointer starts a root; ~0/~1 mean ~ and /.
Context-wire-v1 replaces exact {cs:N} by strings[N], then decodes exact-context-record-table-v1 [schemaIndex,values] using schemas columns. Identity columns: id,canonicalEnglish,ArabicForms,additionalEnglishLabels,renderingPairs. Pairs index ArabicForms and [canonicalEnglish]+additionalEnglishLabels. Graph codec replaces exact {s:N} in graphTable from strings and restores unitColumns/rowColumns, all extras.
Bilingual-wire-v2: graphRow indexes complete decoded graph; sameAsSourceArabic:true restores source.arabic. Names schema/values use nameSchemas; local:true is the full name-bearing subtree at that exact material pointer, retaining repetitions. Identity decoding is above. Inspect every restored field.
Author once with functions.store('review',YOUR_OBJECT) and supplied pure sender plan(load('review'),JOB_RAWREF,WRITER_PATH). Bounded sender chunks only; no arbitrary Python/large shell/stdin/PTY writes. Final only successful commit manifest; no tools afterward. Stop/preserve actual new permission rejection. Caps unchanged:55000report,60000generated,2000diagnostic,84000ancillary including16384recovery,384000actor,65536outputreserve,48000view,96000partialsemantic.
"""
CONTEXT="""Fresh independent context compatibility review after one dialogue repair. The authentic prior full-context review is retained; this review does not reread unchanged whole-scope source. Inspect the COMPLETE current plan and every prior boundary judgment, mechanically qualified unchanged basis, complete affected bilingual packet and governing context, old graph, actual affected source QA and all three finding resolutions. Assess whether the repair affects chapter/batch boundaries, dependencies, critical selection, empty historical supplement or any other batch. No inference of historical hearing. A newly required dependency or unresolved issue is HOLD; do not force compatibility.
Output exactly {version:11,kind:'private-friday-audit-context-v11',plan:EXACT_CURRENT_PLAN_RAWREF,batchDecisions:[{batchId,ownedUnitIds,contextUnitIds,governingDependenciesComplete:BOOLEAN,reason:SPECIFIC_REASON,addedDependencies:[...]}],criticalCasesReviewed:ALL_ORDERED_CRITICAL_IDS,findings:[...],agentFixableHolds:[...],verdict:'CONTEXT_PASS'|'CONTEXT_HOLD',limits:[...]}. Every boundary requires an explicit independent decision in supplied order. PASS requires no added dependencies/findings/actionable holds. Retain all mandatory limits verbatim and distinguish inherited context evidence, this compatibility review, pending complete partials and closure. Prior conclusions do not predetermine your decision.
"""
PARTIAL="""Review every owned AND context unit against all nine ordered CHECKS: every cue, name, formula, node, edge, segment, path, report, classification and transitive identity decision. Context defects are actionable holds, never silently reassigned to an owned unit.
Output exactly {version:11,kind:'private-friday-audit-partial-v11',plan:EXACT_PLAN_RAWREF,batchId:EXACT_BATCH_ID,ownedUnitIds:EXACT_OWNED_IDS,contextUnitIds:EXACT_CONTEXT_IDS,checks:EXACT_CHECKS,judgments:[{unitId,dimensions:[['pass'|'hold',SPECIFIC_REASON],...NINE]}],findings:[{id:UNIQUE_ID,unitId:OWNED_ID,reportId:ID_OR_NULL,status:'resolved'|'human-only'|'hold',detail:SPECIFIC_REASON}],agentFixableHolds:[...ACTIONABLE_HOLDS],verdict:'PARTIAL_PASS'|'PARTIAL_HOLD',limits:[...]}. Judgments follow owned then context order, with nine individually authored reasons; no default PASS. Every uncertain owned report needs its own human-only finding; uncertain units without an uncertain report use reportId:null. Prefix finding IDs with batch ID. Actionable defects require HOLD. Later hash/coverage derivation is mechanical, never a worker judgment.
"""
CLOSURE="""Your role is fresh independent integration of all qualified partial reviews, all findings, every cross-boundary context and every critical case. Exact raw reviews, derived coverage/occurrence commitments and actual historical/current mode are supplied. Assess consistency, missing work, incompatible conclusions, name/graph/source/formula issues and human-only uncertainty disclosures. Do not claim to reread all full source material: the bounded independent components carry that evidence. Any discrepancy or missing semantic context is a HOLD.
Output exactly {version:11,kind:'private-friday-audit-closure-v11',input:EXACT_INPUT_RAWREF,partialDecisions:[[BATCH_ID,'pass'|'hold',SPECIFIC_REASON],...],boundaryDecisions:[[BATCH_ID,'pass'|'hold',SPECIFIC_REASON],...],criticalDecisions:[[UNIT_ID,'pass'|'hold',SPECIFIC_REASON],...],findings:ALL_QUALIFIED_FINDINGS_PLUS_ANY_NEW_HOLD_FINDINGS,agentFixableHolds:[...ACTIONABLE_HOLDS],verdict:'CLOSURE_PASS'|'CLOSURE_HOLD',limits:[...]}. Each ordered partial, each boundary and every ordered critical case requires a separately authored explicit reason. Retain every supplied mandatory limitation verbatim; add honest limitations as needed. Retain every qualified finding exactly; include any new actionable findings as well and use CLOSURE_HOLD. CLOSURE_PASS requires exactly the qualified findings and no actionable holds. Never silently alter already-qualified findings or claim publication complete.
"""

def prepare(policy,d,p,plan_ref,run,*,role,agent_path,batch_id=None,closure_input_ref=None,components=None,extra_excluded=()):
 run=j.private(run);run.mkdir(exist_ok=False)
 def save(name,value):
  path=run/name
  with path.open('xb')as f:f.write(j.encoded(value))
  return j.ref(path)
 if role=='structure-audit-context':
  views=a.context_views(d,p);contract=CONTEXT;input_ref=plan_ref
 elif role=='structure-audit-partial':
  rows=[row for row in p['batches']if row['id']==batch_id and row['mode']=='fresh'];a.need(len(rows)==1,'exact fresh batch')
  views=a.partial_views(d,rows[0]);contract=PARTIAL;input_ref=plan_ref
  a.need(a.measure(views)<=96000,'complete partial semantic cap')
 elif role=='structure-audit-closure':
  a.need(components is not None and closure_input_ref is not None,'complete qualified closure input')
  views=a.closure_views(d,p,components);contract=CLOSURE;input_ref=closure_input_ref
 else:raise ValueError('unsupported audit role')
 scope=dict(role=role,input=input_ref,batchId=batch_id,checks=a.CHECKS,mandatoryLimits=a.LIMITS)
 if role=='structure-audit-partial':scope.update({key:rows[0][key]for key in ('ownedUnitIds','contextUnitIds')})
 # Scope is instructions, not additional evidence; semantic views retain all exact data.
 instructions=COMMON+'\n'+contract+'\nExact stage scope:\n'+j.encoded(scope).decode('utf8')
 instructions+='\n'.join('POLICY '+path+' exact semantic section\n'+section for path,section in a.policy_sections())
 instructions+='\nDeterministic sender:\n'+(ROOT/'scripts/review_sender_v1.js').read_text('utf8')
 ip=run/'instructions.txt'
 with ip.open('x',encoding='utf8',newline='\n')as f:f.write(instructions)
 view_refs=[]
 for i,raw in enumerate(views):
  path=run/f'view-{i:02}.json'
  with path.open('xb')as f:f.write(raw)
  view_refs.append(j.ref(path))
 export=save('export.json',dict(version=1,role=role,plan=input_ref,batchId=batch_id,views=view_refs,hostAdapter=j.ref(h.__file__),captureAdapter=j.ref(a.capture.__file__)))
 launch=save('launch.json',dict(provider='openai',model='gpt-6.1-sol',reasoning='low',forkTurns='none'))
 excluded=save('excluded-sessions.json',sorted(d.excluded|set(extra_excluded)))
 job=save('job.json',dict(agentPath=agent_path,batchId=batch_id,export=export,input=input_ref,instructions=j.ref(ip),ioHelper=j.ref(j.__file__),output=str(run/'review.json'),role=role,excludedSessions=excluded))
 count=len(j.instruction_parts(ip.read_bytes()))
 task=f"""Read and verify this private job JSON (raw SHA256 {job['sha256']}): {job['path']}.
Fresh independent {role}; gpt-6.1-sol/low/forknone. Use canonical D:/Codex/Bukhari and require_escalated access; OneDrive cwd stale. Stop/preserve rejection.
{h.encoded(dict(role=role,input=input_ref,launch=launch))}
Read metadata FIRST, all instruction chunks0through{count-1} SECOND, then views0through{len(views)-1} in order. One functions.exec perread, first-line pragma // @exec: {{"max_output_tokens":24000}}, then text(await tools.exec_command(...)), workdir D:/Codex/Bukhari,sandbox_permissions require_escalated,max_output_tokens22000. Exact reader (complete views up to30000bytes):
& '{PYTHON}' -X utf8 'D:/Codex/Bukhari/scripts/review_job_v3.py' read --job '{job['path']}' --sha256 {job['sha256']} --selector metadata
Then --selector instructions --index N and --selector view --index N. No rereads/batched dumps. Inspect complete logical values; supplied instructions define codecs and output. Independently judge; preserve holds.
Author report with functions.store; pure sender job {h.encoded(job)},writer D:/Codex/Bukhari/scripts/review_job_v3.py. FinalONLYcommitmanifest; no toolsafterfinal.
"""
 tp=run/'task.txt'
 with tp.open('x',encoding='utf8',newline='\n')as f:f.write(task)
 budget=j.preflight(run/'job.json',job['sha256'],tp)
 raws=[(run/'job.json').read_bytes(),*j.instruction_parts(ip.read_bytes()),*views]
 extra=sum(j.marker(raw,i==0).count('\n')for i,raw in enumerate(raws))
 a.need(budget['recoveryBytes']-extra>=16384 and budget['actorReservedBytes']+extra<=384000,'physical CRLF complete aggregate cap')
 budget['windowsPhysicalExtraBytes']=extra;save('preflight.json',budget)
 h.validate_dag(policy,[Path(input_ref['path'])],[])
 return dict(job=job,task=j.ref(tp),views=len(views),instructionChunks=count,budget=budget)
