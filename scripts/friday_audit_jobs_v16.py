"""Prepare immutable Friday audit jobs with silent in-memory reconstruction."""
from pathlib import Path
from scripts import friday_bilingual_audit_v14 as a
j,h=a.j,a.h
ROOT=a.ROOT
PYTHON='C:/Users/yaqub/AppData/Local/Python/bin/python3.14.exe'
COMMON="""Arabic governs; apply all nine checks/policies within this role. Keep actionable HOLDs; prior reports dictate no verdict. Attribution is not hearing; missing hearing formulas alone are no defect. Check ownership/gaps. No edits, agents, old logs/chats, web, steering, Git or publication.
Read metadata, instructions and all views once in order. LosslessParts: JSON-pointer containers precede children; values restore complete subtrees; empty pointer starts root; ~0/~1 decode ~ and /.
After required reads, reconstruct/check silently in functions.store. Never print decoded data, findings, ID lists, drafts or debug tables. No authored diagnostics; only the sender commit manifest may be emitted. All extra tool returns, including errors and the manifest, count toward the unchanged 2000-byte diagnostic cap. Do not reread views to debug.
Store once: functions.store('review',OBJECT); supplied pure sender plan(load('review'),JOB_RAWREF,WRITER_PATH). Bounded chunks only; no arbitrary Python/large shell/stdin/PTY writes. Caps:55000report,60000generated,2000diagnostic,84000ancillary with16384recovery,384000actor,65536outputreserve,48000view,96000partialsemantic.
"""
BILINGUAL_CODEC='Identity columns: id,canonicalEnglish,ArabicForms,additionalEnglishLabels,renderingPairs; pairs index ArabicForms and [canonicalEnglish]+additionalEnglishLabels. Graph codec: exact {s:N}->strings[N], restoring graphTable unitColumns/rowColumns and all extras.\nBilingual-wire-v2: graphRow indexes full decoded graph; sameAsSourceArabic:true restores source.arabic. Names schema/values use nameSchemas; local:true restores the full name-bearing subtree at its exact pointer, including repetitions. Inspect every restored field.'
CLOSURE_CODEC='Closure transport: restore exact {cs:N} from outer strings first. Its value has kind exact-closure-object-tables-v1, schemas and shared. Decode shared rows in order: exact {cv:N} restores the earlier decoded shared[N]; then restore cv in value. Recursively replace exact {ct:[schemaIndex,values]} by the object with schemas[index] columns and recursively restored values; other values are literal. Outer LosslessParts restore the full wire first. No fields are omitted.'
CONTEXT="""Fresh independent current-context compatibility and global-hold scoping. Inspect the complete current plan, prior14boundary judgments, unchanged basis, complete affected bilingual packets/context, old graphs, actual source QA/resolutions and ENTIRE original batch8 HOLD. Assess declared executionScopes/modes as well as boundaries, dependencies, critical selection, empty supplement and wider impact; no unchanged whole-scope reread is claimed.
Output exactly {version:14,kind:'private-friday-execution-context-v14',context:{version:11,kind:'private-friday-audit-context-v11',plan:EXACT_CURRENT_PLAN_RAWREF,batchDecisions:[{batchId,ownedUnitIds,contextUnitIds,governingDependenciesComplete:BOOLEAN,reason,addedDependencies:[...]}],criticalCasesReviewed:ALL_ORDERED_CRITICAL_IDS,findings:[...],agentFixableHolds:[...],verdict:'CONTEXT_PASS'|'CONTEXT_HOLD',limits:[...]},heldScope:{report:EXACT_ORIGINAL_HELD_REPORT_RAWREF,heldDimensions:ALL_ORIGINAL_HELD_COORDINATES,holdFindingIds:ALL_ORIGINAL_HELD_FINDING_IDS,globalHoldMappings:[{index,unitIds,reason}],disposition:'scoped'|'hold',reason},limits:[...]}. Author every boundary and scope reason independently. Acknowledge every original held dimension/finding exactly; dimension indices are zero-based. Map EVERY global hold by its original index to direct affected IDs in original owned+context order; code propagates transitive impact. Unscoped/global issues or impact beyond proposed5411recheck require HOLD and a new plan. Context PASS requires no added dependencies/findings/actionable holds. Retain all mandatory outer limits verbatim. This scopes evidence; it does not admit retained or fresh partials. Prior decisions never force outcomes.
"""
PARTIAL="""Review every owned AND context unit against all nine ordered CHECKS: every cue, name, formula, node, edge, segment, path, report, classification and transitive identity decision. Context defects are actionable holds, never silently reassigned to an owned unit.
Output exactly {version:11,kind:'private-friday-audit-partial-v11',plan:EXACT_PLAN_RAWREF,batchId:EXACT_BATCH_ID,ownedUnitIds:EXACT_OWNED_IDS,contextUnitIds:EXACT_CONTEXT_IDS,checks:EXACT_CHECKS,judgments:[{unitId,dimensions:[['pass'|'hold',SPECIFIC_REASON],...NINE]}],findings:[{id:UNIQUE_ID,unitId:OWNED_ID,reportId:ID_OR_NULL,status:'resolved'|'human-only'|'hold',detail:SPECIFIC_REASON}],agentFixableHolds:[...ACTIONABLE_HOLDS],verdict:'PARTIAL_PASS'|'PARTIAL_HOLD',limits:[...]}. Judgments follow owned then context order, with nine individually authored reasons; no default PASS. Every uncertain owned report needs its own human-only finding; uncertain units without an uncertain report use reportId:null. Prefix finding IDs with batch ID. Actionable defects require HOLD. Later hash/coverage derivation is mechanical, never a worker judgment.
"""
CLOSURE="""Fresh independent integration of every qualified partial, finding, cross-boundary context and critical case. Inspect exact raw reviews, coverage/occurrence commitments and actual historical/current modes. Assess consistency, missing work, incompatible conclusions, names/graph/source/formulas and human-only uncertainty. Bounded components supply source review; claim no new whole-source reread. Any discrepancy or missing context requires HOLD.
Output exactly {version:11,kind:'private-friday-audit-closure-v11',input:EXACT_INPUT_RAWREF,partialDecisions:[[BATCH_ID,'pass'|'hold',SPECIFIC_REASON],...],boundaryDecisions:[[BATCH_ID,'pass'|'hold',SPECIFIC_REASON],...],criticalDecisions:[[UNIT_ID,'pass'|'hold',SPECIFIC_REASON],...],findings:ALL_QUALIFIED_FINDINGS_PLUS_ANY_NEW_HOLD_FINDINGS,agentFixableHolds:[...ACTIONABLE_HOLDS],verdict:'CLOSURE_PASS'|'CLOSURE_HOLD',limits:[...]}. Author each ordered partial, boundary and critical decision with a specific reason. Preserve every qualified finding exactly and every mandatory limitation verbatim; add honest limits as needed. New actionable findings require CLOSURE_HOLD. CLOSURE_PASS requires exactly qualified findings and no actionable holds. Never claim publication complete.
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
  rows=[row for row in p['batches']if row['id']==batch_id and row['mode']in ('fresh','held-composite')];a.need(len(rows)==1,'exact fresh batch')
  a.need((batch_id=='batch-6' and rows[0]['mode']=='fresh')or(batch_id=='batch-8' and rows[0]['mode']=='held-composite'),'only declared fresh executions')
  if batch_id=='batch-8':rows=[a.affected_batch(d,p)]
  views=a.partial_views(d,rows[0]);contract=PARTIAL;input_ref=plan_ref
  if batch_id=='batch-8':contract+='\nThis is a fresh complete recheck of5411 and governing5282/5410, with the ENTIRE original held batch report and actual source QA supplied. Explicitly resolve each original held finding in your findings using its exact original id, unitId and reportId, status resolved with your own source-grounded detail, or retain status hold and PARTIAL_HOLD. Separately include every current uncertainty as human-only. Do not change or suppress the old report. All9dimensions and every current field need independent review; source QA does not dictate your conclusion.\n'
  a.need(a.measure(views)<=96000,'complete partial semantic cap')
 elif role=='structure-audit-closure':
  a.need(components is not None and closure_input_ref is not None,'complete qualified closure input')
  views=a.closure_views(d,p,components);contract=CLOSURE;input_ref=closure_input_ref
 else:raise ValueError('unsupported audit role')
 scope=dict(role=role,input=input_ref,batchId=batch_id,checks=a.CHECKS,mandatoryLimits=a.LIMITS)
 if role=='structure-audit-partial':scope.update({key:rows[0][key]for key in ('ownedUnitIds','contextUnitIds')})
 # Scope is instructions, not additional evidence; semantic views retain all exact data.
 instructions=COMMON+'\n'+(CLOSURE_CODEC if role=='structure-audit-closure'else BILINGUAL_CODEC)+'\n'+contract+'\nExact stage scope:\n'+j.encoded(scope).decode('utf8')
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
Stop/preserve new rejections.
{h.encoded(dict(role=role,input=input_ref,launch=launch))}
Read metadata, instructions0through{count-1}, then views0through{len(views)-1}, once in order.
Per read: functions.exec with first-line // @exec: {{"max_output_tokens":24000}}; text(await tools.exec_command(...)); workdir D:/Codex/Bukhari,sandbox_permissions require_escalated,max_output_tokens22000.
& '{PYTHON}' -X utf8 'D:/Codex/Bukhari/scripts/review_job_v3.py' read --job '{job['path']}' --sha256 {job['sha256']} --selector metadata
Repeat --selector instructions --index N, then --selector view --index N. Decode all views silently in memory; no text()/notify(), data/ID dumps or diagnostic summaries. Only sender commit manifest after reads. Unchanged2000-byte diagnostic cap includes every extra tool return.
Sender JOB_RAWREF uses the exact first-line path/SHA and bytes={job['bytes']}; writer is the reader script.
FinalONLYsuccessfulcommitmanifest; no later tools.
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
