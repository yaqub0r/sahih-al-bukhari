"""Prepare immutable Friday audit jobs with explicit hold-preservation wording."""
from pathlib import Path
from scripts import friday_bilingual_audit_v11 as a
j,h=a.j,a.h
ROOT=a.ROOT
PYTHON='C:/Users/yaqub/AppData/Local/Python/bin/python3.14.exe'
COMMON="""Honest holds: an empty holds list means no actionable defect; it is never a fixed template value. Preserve every actionable finding and held dimension in agentFixableHolds and use the corresponding HOLD verdict. Save honest HOLD reports normally. Never clear a defect or change a verdict to satisfy a shape example.
Mode terminology: explicit means the wording expressly attributes the account or saying to that source within its reporting frame, using that relation's own attested phrase. It does not mean personal hearing. A saying introduction may be explicit textual attribution; absence of a hearing formula alone is insufficient for a hold. Independently assess the speaker, source and reporting frame. Preserve any genuinely unresolved relation, omitted route or anonymous gap. This distinction never requires a PASS.
Fresh independent bilingual ordered-isnad audit. Exact Arabic is authority. Apply all supplied semantic policies and nine checks. Textual attribution never proves historical hearing/contact. Preserve every suspended, implicit, unknown or uncertain relation unless independently qualified current evidence resolves that precise relation. Prior classifications/reviews are data, not binding current truth. Never default or force PASS. No input edits, other agents, old chats/logs, web, later steering, Git or publication.
Read metadata, all instruction chunks, then all views in order. LosslessParts are ordered JSON-pointer container/value pieces: a value is the entire subtree; a container precedes its children; a new empty-pointer declaration starts another root. Escapes ~0 and ~1 mean ~ and /. Inspect every logical value.
Context-wire-v1: recursively replace exact {cs:N} by strings[N], then decode exact-context-record-table-v1 rows [schemaIndex,values] with schemas[schemaIndex] columns, restoring source units/exclusions and heading English. Identity columns are id,canonicalEnglish,ArabicForms,additionalEnglishLabels,renderingPairs; each pair [ArabicFormIndex,EnglishLabelIndex] indexes forms and [canonicalEnglish]+additionalEnglishLabels. Graph codec: replace exact {s:N} in graphTable using its strings, then unitColumns/rowColumns restore all graph records and extras.
Bilingual-wire-v2: graphRow indexes the ordered decoded complete graph; sameAsSourceArabic:true restores exact source.arabic. Names with schema/values use nameSchemas columns. local:true means the entire name-bearing subtree at that literal local material pointer, preserving repeated occurrences. Identity tables decode as above. Every field remains complete; inspect all values.
Author your own report once with functions.store('review',YOUR_OBJECT). Use supplied pure sender plan(load('review'),JOB_RAWREF,WRITER_PATH); bounded chunks only, no arbitrary Python writes or large shell/stdin/PTY. Final only successful commit manifest; no tools afterward. No rereads. Caps:55000report,60000actualgenerated,2000diagnostics,84000ancillary including16384recovery,384000actor,65536outputreserve,48000perview,96000freshpartialsemantic. Preserve honest holds. Stop/preserve actual new permission rejection.
"""
CONTEXT="""Your role is current semantic context/partition review. Assess all 108 Arabic units and exclusions, governing heading English, all current batch boundaries, transitive context/dependencies, chapter assignments and critical selections. Complete current changed graphs and the historically selected exact graph excerpts/identity closure are supplied. Determine if every fresh or reused batch has enough local context and every difficult/uncertain/corrected case is selected. Historical empty book supplement/classification data must remain compatible with current source and graph; flag any needed additional semantic source/name supplement. Do not assume its old classification approves a changed graph. This is plan admission, not a substitute for each complete bilingual partial or final closure.
Output exactly {version:11,kind:'private-friday-audit-context-v11',plan:EXACT_PLAN_RAWREF,batchDecisions:[{batchId,ownedUnitIds,contextUnitIds,governingDependenciesComplete:BOOLEAN,reason:SPECIFIC_REASON,addedDependencies:[...NEW_DEPENDENCIES]}],criticalCasesReviewed:ALL_ORDERED_CRITICAL_IDS,findings:[...CONTEXT_FINDINGS],agentFixableHolds:[...ACTIONABLE_HOLDS],verdict:'CONTEXT_PASS'|'CONTEXT_HOLD',limits:[...]}. One explicit boundary decision for every batch, in supplied order, including historical reuse candidates. CONTEXT_PASS requires empty findings, addedDependencies and agentFixableHolds. Added dependencies or an unresolved plan issue must produce CONTEXT_HOLD and explicit findings/holds; no invented unchanged-plan PASS. Your reason must address that boundary/context. Include honest limits, inherited empty book compatibility, and pending complete bilingual partials/closure.
"""
PARTIAL="""Your role is a complete current bilingual partial for the exact owned and governing context IDs in this packet. Judge every unit against all nine CHECKS in supplied order. Inspect every cue, name, formula, node, edge, segment, path, report, source classification and relevant transitive identity decision. Context units receive all nine checks too but findings about a context unit must be signaled as an actionable hold instead of silently assigned to the wrong owner.
Output exactly {version:11,kind:'private-friday-audit-partial-v11',plan:EXACT_PLAN_RAWREF,batchId:EXACT_BATCH_ID,ownedUnitIds:EXACT_OWNED_IDS,contextUnitIds:EXACT_CONTEXT_IDS,checks:EXACT_CHECKS,judgments:[{unitId,dimensions:[['pass'|'hold',SPECIFIC_REASON],...NINE]}],findings:[{id:UNIQUE_ID,unitId:OWNED_ID,reportId:ID_OR_NULL,status:'resolved'|'human-only'|'hold',detail:SPECIFIC_REASON}],agentFixableHolds:[...ACTIONABLE_HOLDS],verdict:'PARTIAL_PASS'|'PARTIAL_HOLD',limits:[...]}. judgments follow owned then context order, each contains all nine explicitly authored reasons in CHECKS order. No default pass templates. Every uncertain owned report has its own human-only finding and every uncertain unit without an uncertain report has a human-only finding with reportId:null. Findings IDs begin with your batch ID. Use HOLD for any actionable defect. Derivation of hashes/occurrence coverage later is mechanical accounting only; your explicit full semantic judgments remain the actual report.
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
