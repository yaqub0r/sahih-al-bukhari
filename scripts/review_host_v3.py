"""Reusable authentic review capture, derived from frozen bounded_isnad_host_v6.
Only repository location and the explicit additive role allowlist differ.

Isolated derived bounded-isnad host parser v1; NOT production qualified.
Derived from reviewed noncore v2 SHA256 6cf90b87317a8188a22fd1cfa3f55bd9bc19561037ef062fab87f42dc2b2935c.
Explicit bounded roles plus typed validated-host-sidecar DAG traversal; original helper remains immutable.

API: capture(policy, *, role, input_path, launch_path, task_path, worker_log,
worker_session, worker_turn, coordinator_log, coordinator_turn, snapshot_path,
sidecar_path) creates exclusive snapshot/sidecar. validate(policy, sidecar_path)
rederives everything from trusted raw authority. validate_coverage(...) combines
split roles with exactly-once coverage and distinct worker sessions.

Policy(root, sessions_root, coordinator_method) is trusted CALLER configuration,
never derived from a sidecar. sessions_root must be actual host session storage.
Synthetic tests deliberately use isolated synthetic authority storage: they prove
parser behavior only. No signatures/authenticity or semantic truth are inferred.
Task UTF8 text must contain exactly one canonical JSON line of shape
{role,input:{path,sha256,bytes},launch:{path,sha256,bytes}}. Other instruction
lines are permitted. Payload/transitive JSON artifact references are objects with
path+sha256 (optional bytes); all such references are recursively rechecked.
Record hashes exclude line endings; log/prefix hashes include line endings.
"""
from __future__ import annotations
import argparse
from dataclasses import dataclass
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import math

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location('_noncore_frozen_workflow', ROOT / 'scripts/translation_workflow.py')
workflow = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(workflow)
APPROVED = {'provider': 'openai', 'model': 'gpt-6.1-sol', 'reasoning': 'low'}
ROLES = {'structure-audit-context': {'context-review'}, 'structure-audit-partial': {'audit-partial'}, 'structure-audit-closure': {'audit-closure'}, 'source-supplement-review': {'source-supplement-review'}, 'names-supplement-review': {'names-supplement-review'}}
# Additive roles; frozen historical captures continue to use their original host.
ROLES.update({'source-graph-correction': {'graph-correction'}, 'english-reference-comparison': {'reference-comparison'}, 'reference-adjudication': {'reference-adjudication'}})
# Version 2 adds explicit, independently captured bounded English-revision stages.
ROLES.update({'translation-revision-review': {'revision-review'}, 'translation-revision-names': {'revision-names'}, 'translation-revision-audit': {'revision-audit'}})
TOP = 'version role input launch task workerLog sessionId turnId coordinator submissionRecord outputs observedMethod spawnReceipt workerTaskRecord contextRecords taskTransport'.split()

class EvidenceError(ValueError):
    """Unsupported, stale, untrusted or inconsistent provenance; preserve evidence."""

def need(condition, message):
    if not condition:
        raise EvidenceError(message)

def closed(value, keys):
    need(type(value) is dict and set(value) == set(keys), 'closed object shape mismatch')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def parse(data):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    try:
        return json.loads(data, object_pairs_hook=pairs, parse_constant=lambda x: (_ for _ in ()).throw(EvidenceError('nonfinite JSON')))
    except (ValueError, UnicodeError) as exc:
        raise EvidenceError('invalid JSON') from exc

def canonical(value):
    return workflow.digest(value)

def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))

@dataclass(frozen=True)
class Policy:
    root: Path
    sessions_root: Path
    coordinator_method: dict

    def __post_init__(self):
        closed(self.coordinator_method, APPROVED)
        need(all(type(v) is str and v for v in self.coordinator_method.values()), 'invalid trusted coordinator method')
        object.__setattr__(self, 'root', Path(self.root).resolve(strict=True))
        object.__setattr__(self, 'sessions_root', Path(self.sessions_root).resolve(strict=True))

    def path(self, value, *, authority=False, private=False, existing=True):
        need(type(value) is str and value and '\x00' not in value, 'invalid path')
        base = self.sessions_root if authority else self.root
        path = Path(value)
        need(not any(part in ('.', '..') for part in re.split(r'[\\/]', value)), 'path traversal')
        if not path.is_absolute():
            path = base / path
        # Resolve aliases only after rejecting every reparse/symlink component.
        for item in (path, *path.parents):
            if item.exists() or item.is_symlink():
                st = item.lstat()
                need(not item.is_symlink() and not (getattr(st, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 1024)), 'reparse path')
        resolved = path.resolve(strict=existing)
        try:
            resolved.relative_to(base)
            if private:
                resolved.relative_to(self.root / '.runtime')
        except ValueError:
            raise EvidenceError('path escapes trusted storage') from None
        if existing:
            need(resolved.is_file(), 'artifact is not a file')
        return resolved

    def ref(self, path, *, authority=False, private=False):
        p = self.path(str(path), authority=authority, private=private)
        data = p.read_bytes()
        return {'path': str(p), 'sha256': sha(data), 'bytes': len(data)}

    def readref(self, ref, *, authority=False, private=False):
        closed(ref, ('path', 'sha256', 'bytes'))
        need(type(ref['bytes']) is int and ref['bytes'] >= 0 and type(ref['sha256']) is str and re.fullmatch('[0-9a-f]{64}', ref['sha256']), 'invalid reference')
        p = self.path(ref['path'], authority=authority, private=private)
        data = p.read_bytes()
        need(len(data) == ref['bytes'] and sha(data) == ref['sha256'], 'raw artifact drift')
        return data

def rows(data):
    need(data.endswith(b'\n'), 'incomplete JSONL final line')
    lines = data.splitlines(keepends=True)
    result = []
    for line in lines:
        raw = line[:-2] if line.endswith(b'\r\n') else line[:-1]
        obj = parse(raw)
        need(type(obj) is dict and type(obj.get('payload')) is dict, 'unsupported host record')
        result.append((obj, sha(raw), len(line)))
    return result

def payload(row):
    return row[0]['payload']

def attributed(p, turn):
    return p.get('internal_chat_message_metadata_passthrough', {}).get('turn_id') == turn

def observe(path, records, session, turn, fresh):
    try:
        observed = workflow.observe_session(path, session, turn, fresh)
    except (workflow.WorkflowError, OSError, ValueError, TypeError):
        raise EvidenceError('host metadata rejected') from None
    metas = [payload(r) for r in records if r[0].get('type') == 'session_meta']
    turns = [payload(r) for r in records if r[0].get('type') == 'turn_context']
    need(len(metas) == 1, 'unique metadata required')
    if fresh:
        need({t.get('turn_id') for t in turns} == {turn}, 'single fresh worker turn required')
        need(not metas[0].get('forked_from') and not metas[0].get('forked_from_id'), 'inherited worker')
    return metas[0], {k: observed[k] for k in APPROVED}

def output_refs(policy, manifest, role, input_sha):
    closed(manifest, ('version', 'role', 'inputSha256', 'outputs'))
    need(type(manifest['version']) is int and manifest['version'] == 1 and manifest['role'] == role and manifest['inputSha256'] == input_sha, 'submission commitment mismatch')
    outputs = manifest['outputs']
    need(type(outputs) is list and len(outputs) == len(ROLES[role]), 'output coverage')
    seen, paths = set(), set()
    for out in outputs:
        closed(out, ('kind', 'path', 'sha256', 'bytes', 'canonicalSha256'))
        need(out['kind'] in ROLES[role] and out['kind'] not in seen, 'duplicate/unsupported output kind')
        seen.add(out['kind'])
        p = policy.path(out['path'], private=True)
        need(p not in paths, 'duplicate output path')
        paths.add(p)
        raw = policy.readref({k: out[k] for k in ('path', 'sha256', 'bytes')}, private=True)
        need(canonical(parse(raw)) == out['canonicalSha256'], 'canonical output drift')
    return outputs

def artifact_json(raw, *, expected=False):
    """Classify using the same byte decoding grammar as json.loads.

    UTF-8/16/32, including BOM and no-BOM forms, are recognized by Python's
    JSON decoder. Valid JSON is always scanned regardless of filename. A JSON
    suffix, Unicode BOM, or decoded object/array opener requires strict JSON;
    other non-JSON text/binary leaves remain raw-pinned source artifacts.
    """
    bom = raw.startswith((b'\xef\xbb\xbf', b'\xff\xfe', b'\xfe\xff',
                          b'\x00\x00\xfe\xff'))
    try:
        text = raw.decode(json.detect_encoding(raw))
    except UnicodeError as exc:
        prefix = raw[:exc.start].decode(json.detect_encoding(raw), errors='ignore')
        need(not (expected or bom or prefix.lstrip().startswith(('{', '['))),
             'invalid JSON encoding')
        return False, None
    try:
        return True, parse(raw)
    except EvidenceError:
        need(not (expected or bom or text.lstrip().startswith(('{', '['))),
             'invalid JSON artifact')
        return False, None

def validate_dag(policy, roots, forbidden):
    """Recheck all recursively embedded artifact references, rejecting cycles.

    Reference-bearing objects have exactly path/sha256 and optional bytes. Every
    nested JSON object is scanned; unsupported non-JSON leaf artifacts are raw
    pinned. Referenced JSON must parse strictly. Path identity uses resolved paths.
    """
    active, done = set(), set()
    banned = {policy.path(str(p), existing=False) for p in forbidden}
    def visit(path):
        p = policy.path(str(path))
        need(p not in banned, 'downstream/self reference in upstream DAG')
        need(p not in active, 'artifact reference cycle')
        if p in done:
            return
        active.add(p)
        raw = p.read_bytes()
        is_json, value = artifact_json(raw, expected=p.suffix.lower() == '.json')
        if is_json:
            # Host sidecars contain raw JSONL authority, not arbitrary JSON
            # artifact leaves. Reconstruct their closed authority first, then
            # traverse only their already-qualified semantic input/outputs.
            if type(value) is dict and set(value)==set(TOP) and value.get('role') in ROLES:
                historical_method={'provider':'openai','model':'gpt-6.1-sol','reasoning':'low'}
                if value['coordinator']['observedMethod']==historical_method and policy.coordinator_method!=historical_method:
                    # This claim only selects a validator. Frozen H6 reconstructs
                    # the actual method, parent, first task and complete captures;
                    # an untrue claim fails. Top-level validate remains strict.
                    from scripts import historical_friday_admission_v1 as historical
                    legacy=historical.engine().host
                    historical_policy=legacy.Policy(policy.root,policy.sessions_root,historical_method)
                    verified=legacy.validate(historical_policy,p)
                else:
                    verified=validate(policy,p)
                visit(verified['input']['path'])
                for output in verified['outputs']:visit(output['path'])
            else:
                scan(value, {})
        active.remove(p)
        done.add(p)
    def scan(value, siblings):
        if type(value) is dict:
            if 'path' in value and 'sha256' in value:
                need(set(value) in ({'path', 'sha256'}, {'path', 'sha256', 'bytes'}), 'unsupported transitive reference')
                p = policy.path(value['path'])
                need(p not in siblings or siblings[p]==value, 'conflicting or aliased duplicate normalized input path')
                siblings[p]=dict(value)
                raw = p.read_bytes()
                need(type(value['sha256']) is str and sha(raw) == value['sha256'], 'transitive artifact drift')
                if 'bytes' in value:
                    need(type(value['bytes']) is int and len(raw) == value['bytes'], 'transitive byte count')
                visit(p)
            else:
                for child in value.values():
                    scan(child, siblings)
        elif type(value) is list:
            for child in value:
                scan(child, siblings)
    for root in roots:
        visit(root)
    return sorted(str(p) for p in done)

def completed_metadata_output(obj):
    """Only independently inspected completed transport grammars; never normalize bytes."""
    output=obj.get('output')
    if obj.get('type')=='custom_tool_call_output':
        need(type(output) is list and len(output)==2 and all(type(x) is dict and set(x)=={'type','text'} and x['type']=='input_text' and type(x['text']) is str for x in output),'unsupported custom output blocks')
        need(re.fullmatch(r'Script completed\nWall time (?:0|[1-9][0-9]*)(?:\.[0-9]+)? seconds\nOutput:\n',output[0]['text']) is not None,'unsupported custom completion header')
        output=output[1]['text']
    elif type(output) is list:
        need(output and all(type(x) is dict and set(x)=={'type','text'} and x['type'] in ('input_text','output_text','text') and type(x['text']) is str for x in output),'unsupported nested content blocks')
        output=''.join(x['text'] for x in output)
    need(type(output) is str,'unsupported tool output')
    if output.startswith('{'):
        envelope=parse(output)
        need(type(envelope) is dict and set(envelope)<=set(('output','exit_code','wall_time_seconds','chunk_id','original_token_count','session_id')) and {'output','exit_code','wall_time_seconds'}<=set(envelope),'unsupported nested output envelope')
        need(type(envelope['exit_code']) is int and envelope['exit_code']==0 and envelope.get('session_id') is None,'running/error output')
        need(type(envelope['wall_time_seconds']) in (int,float) and math.isfinite(envelope['wall_time_seconds']) and envelope['wall_time_seconds']>=0,'invalid elapsed time')
        if 'chunk_id' in envelope:need(type(envelope['chunk_id']) is str and bool(envelope['chunk_id']),'invalid chunk id')
        if 'original_token_count' in envelope:need(type(envelope['original_token_count']) is int and envelope['original_token_count']>=0,'invalid token count')
        output=envelope['output']
    need(type(output) is str,'unsupported body')
    return output

def initial_opaque(records):
    tasks=[payload(r) for r in records if r[0].get('type')=='response_item' and payload(r).get('type')=='agent_message']
    need(len(tasks)==1,'unique initial opaque task required')
    content=tasks[0].get('content')
    need(type(content) is list and len(content)==2 and type(content[1]) is dict and set(content[1])=={'type','encrypted_content'} and content[1]['type']=='encrypted_content' and type(content[1]['encrypted_content']) is str and bool(content[1]['encrypted_content']),'unsupported opaque task payload')
    return content[1]['encrypted_content']


def job_metadata_binding(policy,job_ref,records,task_index,final_index,*,role,input_ref,agent,outputs,turn):
    raw=policy.readref(job_ref,private=True);job=parse(raw)
    base={'agentPath','batchId','export','input','instructions','ioHelper','output','role'}
    need(type(job) is dict and base<=set(job)<=base|{'contextReview','contextEvidence','excludedSessions'},'unsupported opaque job metadata')
    need(job['agentPath']==agent and job['role']==role and job['input']==input_ref and len(outputs)==1 and job['output']==outputs[0]['path'],'opaque job target mismatch')
    export=parse(policy.readref(job['export'],private=True))
    need(export.get('role')==role and export.get('plan')==input_ref and export.get('batchId')==job['batchId'],'opaque job export mismatch')
    policy.readref(job['instructions'],private=True);policy.readref(job['ioHelper'])
    need(type(export.get('views')) is list and export['views'],'opaque job views required')
    for ref in export['views']:policy.readref(ref,private=True)
    validate_dag(policy,[job_ref['path']],[])
    matches=[];semantic_indices=[]
    for index,row in enumerate(records):
        obj=payload(row)
        if row[0].get('type')!='response_item' or obj.get('type') not in ('function_call_output','custom_tool_call_output'):continue
        outer=obj.get('output')
        if obj['type']=='custom_tool_call_output' and type(outer) is list and len(outer)==2 and all(type(x) is dict and set(x)=={'type','text'} and x['type']=='input_text' and type(x['text']) is str for x in outer) and re.fullmatch(r'Script completed\nWall time (?:0|[1-9][0-9]*)(?:\.[0-9]+)? seconds\nOutput:\n',outer[0]['text']):outer=outer[1]['text']
        if type(outer) is str and outer.startswith('{'):
            try:candidate=parse(outer)
            except EvidenceError:candidate=None
            need(not(type(candidate) is dict and {'agentPath','ioHelper','export'}<=set(candidate)),'standalone or competing opaque job object')
        try:body=completed_metadata_output(obj)
        except EvidenceError:continue
        if body.startswith('BEGIN-BOUNDED-VIEW '):semantic_indices.append(index)
        if not task_index<index<final_index:continue
        for line in body.splitlines():
            if not line.startswith('{'):continue
            try:candidate=parse(line)
            except EvidenceError:continue
            if type(candidate) is dict and {'agentPath','ioHelper','export'}<=set(candidate):
                need(line==raw.decode('utf8').removesuffix('\n'),'competing or nonexact opaque job metadata')
        # Exact historical PowerShell hash table + exact canonical UTF8 job bytes.
        # No newline conversion, substring-only JSON scan or arbitrary header stripping.
        header='\r\nAlgorithm       Hash                                                                   Path\r\n---------       ----                                                                   ----\r\nSHA256          '+job_ref['sha256'].upper()+'       '
        variant=None
        if body.startswith(header):
            cell,sep,tail=body[len(header):].partition('\r\n')
            path_ok=cell==job_ref['path'] or (cell.endswith('…') and len(cell)>1 and job_ref['path'].startswith(cell[:-1]))
            if sep and path_ok and tail==raw.decode('utf8')+'\r\n\r\n':variant='historical-powershell-exact-job-v1'
        marker='BEGIN-BOUNDED-METADATA '+sha(raw)+'\n'+raw.decode('utf8')+'END-BOUNDED-METADATA '+sha(raw)+'\n'
        if body==marker:variant='exact-marked-job-v1'
        if variant:
            need(attributed(obj,turn),'job read turn attribution')
            expected='custom_tool_call' if obj['type']=='custom_tool_call_output' else 'function_call'
            calls=[(j,payload(r)) for j,r in enumerate(records[:index]) if r[0].get('type')=='response_item' and payload(r).get('call_id')==obj.get('call_id') and payload(r).get('type') in ('function_call','custom_tool_call')]
            need(type(obj.get('call_id')) is str and obj['call_id'] and len(calls)==1 and calls[0][1]['type']==expected and attributed(calls[0][1],turn),'job paired call attribution')
            need(calls[0][0]>task_index,'job call before initial task')
            matches.append({'recordIndex':index,'recordSha256':row[1],'variant':variant})
    need(len(matches)==1,'unique complete pinned job exposure required')
    need(all(matches[0]['recordIndex']<i for i in semantic_indices),'job exposure must precede semantic views')
    return matches[0]


def derive(policy, *, role, input_ref, launch_ref, task_ref, worker_ref, worker_session, worker_turn, coordinator_path, coordinator_turn, snapshot_ref, sidecar_path, job_ref=None):
    need(role in ROLES, 'unsupported role')
    input_raw = policy.readref(input_ref, private=True)
    parse(input_raw)
    launch = parse(policy.readref(launch_ref, private=True))
    closed(launch, (*APPROVED, 'forkTurns'))
    need(launch == {**APPROVED, 'forkTurns': 'none'}, 'unapproved launch')
    task_raw = policy.readref(task_ref, private=True)
    task = task_raw.decode('utf-8')
    commitment = encoded({'role': role, 'input': input_ref, 'launch': launch_ref})
    need(task.splitlines().count(commitment) == 1, 'unique exact task commitment required')
    # Reject additional competing structured role/input/launch instructions.
    for line in task.splitlines():
        if line.startswith('{'):
            obj = parse(line)
            if type(obj) is dict and set(obj) & {'role', 'input', 'launch'}:
                need(line == commitment, 'contradictory task commitment')
    worker_raw = policy.readref(worker_ref, authority=True)
    wr = rows(worker_raw)
    meta, method = observe(policy.path(worker_ref['path'], authority=True), wr, worker_session, worker_turn, True)
    need(method == APPROVED, 'unapproved worker method')
    worker_turns = [payload(r) for r in wr if r[0].get('type') == 'turn_context']
    need(all(t.get('root_turn_id') == coordinator_turn for t in worker_turns), 'worker root turn mismatch')
    spawn = meta.get('source', {}).get('subagent', {}).get('thread_spawn', {})
    agent = meta.get('agent_path')
    need(type(agent) is str and re.fullmatch(r'/root/[a-z0-9_]+', agent) and spawn.get('agent_path') == agent and type(spawn.get('depth')) is int and spawn['depth'] == 1, 'depth/routing mismatch')
    parent = meta.get('parent_thread_id')
    need(type(parent) is str and parent != worker_session and meta.get('session_id') == parent and spawn.get('parent_thread_id') == parent, 'parent identity mismatch')
    contexts, tasks, finals, completes = [], [], [], []
    for index, row in enumerate(wr):
        p = payload(row)
        if row[0].get('type') == 'response_item':
            if p.get('type') == 'message' and p.get('role') in ('system', 'developer'):
                need(not tasks, 'later instruction steering')
            if p.get('type') == 'message' and p.get('role') == 'user':
                need(not tasks, 'later user steering')
                need(type(p.get('content')) is list and p['content'] and all(type(c) is dict and set(c) == {'type', 'text'} and c['type'] == 'input_text' and type(c['text']) is str for c in p['content']), 'unsupported guidance')
                contexts.append({'index': index, 'sha256': row[1]})
            if p.get('type') == 'agent_message':
                tasks.append(index)
                need(len(tasks) == 1 and p.get('author') == '/root' and p.get('recipient') == agent and attributed(p, worker_turn), 'initial task routing/steering')
                c = p.get('content')
                header = f'Message Type: NEW_TASK\nTask name: {agent}\nSender: /root\nPayload:\n'
                need(type(c) is list and len(c) == 2 and c[0] == {'type': 'input_text', 'text': header} and type(c[1]) is dict and set(c[1]) == {'type', 'encrypted_content'} and c[1]['type'] == 'encrypted_content' and type(c[1]['encrypted_content']) is str and bool(c[1]['encrypted_content']), 'unsupported opaque task shape')
            if p.get('type') == 'message' and p.get('role') == 'assistant' and p.get('phase') == 'final_answer':
                need(tasks and attributed(p, worker_turn), 'final turn attribution')
                c = p.get('content')
                need(type(c) is list and len(c) == 1 and type(c[0]) is dict and (set(c[0]) == {'type', 'text'} or (set(c[0]) == {'type','text','annotations','logprobs'} and type(c[0]['annotations']) is list and c[0]['annotations']==[] and type(c[0]['logprobs']) is list and c[0]['logprobs']==[])) and c[0]['type'] == 'output_text' and type(c[0]['text']) is str, 'unsupported final shape')
                finals.append((index, c[0]['text']))
        if row[0].get('type') == 'event_msg' and p.get('type') in ('user_message', 'agent_message'):
            need(not tasks, 'later event steering')
        if row[0].get('type') == 'event_msg' and p.get('type') == 'task_complete':
            completes.append((index, p))
    need(contexts and len(tasks) == len(finals) == len(completes) == 1, 'unique task/final/completion required')
    fi, final = finals[0]
    ci, complete = completes[0]
    need(tasks[0] < fi < ci and complete.get('turn_id') == worker_turn and complete.get('root_turn_id') == coordinator_turn and complete.get('last_agent_message') == final, 'completion inconsistency')
    need(not any(r[0].get('type') in ('response_item', 'turn_context') or (r[0].get('type') == 'event_msg' and payload(r).get('type') not in ('token_count',)) for r in wr[ci+1:]), 'semantic record after completion')
    outputs = output_refs(policy, parse(final), role, input_ref['sha256'])
    # Authority may grow: only the exact selected complete-line prefix is bound.
    cp = policy.path(str(coordinator_path), authority=True)
    snapshot = policy.readref(snapshot_ref, private=True)
    need(cp.read_bytes()[:len(snapshot)] == snapshot, 'coordinator authority prefix changed')
    cr = rows(snapshot)
    cm, coordinator_method = observe(policy.path(snapshot_ref['path'], private=True), cr, parent, coordinator_turn, False)
    need(coordinator_method == policy.coordinator_method and cm.get('id') == parent, 'coordinator method/identity mismatch')
    calls = [(i, payload(r)) for i, r in enumerate(cr) if r[0].get('type') == 'response_item' and payload(r).get('type') == 'function_call' and payload(r).get('name') == 'spawn_agent']
    selected = []
    opaque=initial_opaque(wr)
    for i, call in calls:
        args = parse(call.get('arguments', ''))
        if args.get('message') == task or args.get('task_name') == agent.rsplit('/', 1)[-1]:
            closed(args, ('message', 'task_name', 'fork_turns', 'model', 'reasoning_effort'))
            need(type(args['message']) is str and args['message'] in (task,opaque) and args == {'message': args['message'], 'task_name': agent.rsplit('/', 1)[-1], 'fork_turns': 'none', 'model': APPROVED['model'], 'reasoning_effort': APPROVED['reasoning']} and attributed(call, coordinator_turn), 'spawn task/settings/turn mismatch')
            selected.append((i, call))
    need(len(selected) == 1, 'unique selected spawn required')
    call_i, call = selected[0]
    def current_turn(index):
        before = [payload(r).get('turn_id') for r in cr[:index] if r[0].get('type') == 'turn_context']
        return before[-1] if before else None
    need(current_turn(call_i) == coordinator_turn, 'spawn not in selected coordinator turn')
    results = [(i, payload(r)) for i, r in enumerate(cr) if r[0].get('type') == 'response_item' and payload(r).get('type') == 'function_call_output' and payload(r).get('call_id') == call.get('call_id')]
    need(len(results) == 1, 'unique spawn receipt required')
    result_i, result = results[0]
    need(type(call.get('call_id')) is str and bool(call['call_id']) and call_i < result_i == len(cr)-1 and attributed(result, coordinator_turn), 'spawn receipt attribution/prefix endpoint')
    need(current_turn(result_i) == coordinator_turn, 'receipt not in selected coordinator turn')
    decoded = parse(result.get('output', '')) if type(result.get('output')) is str else None
    closed(decoded, ('task_name',))
    need(decoded['task_name'] == agent, 'spawn result routing mismatch')
    # No reused receipt routes the same worker under a different call ID.
    for i, r in enumerate(cr):
        p = payload(r)
        if r[0].get('type') == 'response_item' and p.get('type') == 'function_call_output' and i != result_i and type(p.get('output')) is str:
            try:
                decoded = parse(p['output'])
            except EvidenceError:
                continue
            need(not (type(decoded) is dict and decoded.get('task_name') == agent), 'contradictory spawn receipt')
    args=parse(call['arguments']);is_opaque=args['message']!=task
    if is_opaque:
        need(job_ref is not None,'opaque relay requires pinned job metadata exposure')
        need(task.startswith('Read and verify this private job JSON (raw SHA256 '+job_ref['sha256']+'): '+job_ref['path']+'.'),'local task must pin the visible opaque job')
        exposure=job_metadata_binding(policy,job_ref,wr,tasks[0],fi,role=role,input_ref=input_ref,agent=agent,outputs=outputs,turn=worker_turn)
        transport={'variant':'exact-opaque-host-relay-v1','opaqueSha256':sha(opaque.encode('utf8')),'job':job_ref,'jobExposure':exposure,'plaintextTaskEqualityProven':False,'limit':'Host-authored matching opaque relay and visible pinned job bind routing/input; local task plaintext is not decrypted or proven equal to ciphertext.'}
    else:
        need(job_ref is None,'plaintext relay must not add opaque job metadata')
        transport={'variant':'exact-plaintext-root-argument-v1','plaintextTaskEqualityProven':True,'workerCiphertextDecrypted':False}
    forbidden = [sidecar_path, task_ref['path'], launch_ref['path'], snapshot_ref['path']]
    # Outputs may reference upstream artifacts, never each other in combined role.
    output_paths = [o['path'] for o in outputs]
    validate_dag(policy, [input_ref['path']], forbidden + output_paths)
    for out in outputs:
        validate_dag(policy, [out['path']], forbidden + [p for p in output_paths if p != out['path']])
    return {'version': 4, 'role': role, 'input': input_ref, 'launch': launch_ref, 'task': task_ref, 'workerLog': worker_ref, 'sessionId': worker_session, 'turnId': worker_turn,
            'coordinator': {'log': {'authorityPath': str(cp), 'snapshot': snapshot_ref, 'prefixBytes': len(snapshot), 'sha256': sha(snapshot)}, 'sessionId': parent, 'turnId': coordinator_turn, 'observedMethod': coordinator_method},
            'submissionRecord': {'index': fi, 'sha256': sha(final.encode('utf-8'))}, 'outputs': outputs, 'observedMethod': method,
            'spawnReceipt': {'callRecordIndex': call_i, 'resultRecordIndex': result_i, 'callId': call['call_id'], 'taskName': agent, 'callRecordSha256': cr[call_i][1], 'resultRecordSha256': cr[result_i][1]},
            'workerTaskRecord': {'index': tasks[0], 'sha256': wr[tasks[0]][1]}, 'contextRecords': contexts,'taskTransport':transport}

def validate(policy, sidecar_path):
    """Independently reconstruct closed sidecar; never trust its observed fields."""
    side_path = policy.path(str(sidecar_path), private=True)
    side = parse(side_path.read_bytes())
    closed(side, TOP)
    c = side['coordinator']
    closed(c, ('log', 'sessionId', 'turnId', 'observedMethod'))
    closed(c['log'], ('authorityPath', 'snapshot', 'prefixBytes', 'sha256'))
    result = derive(policy, role=side['role'], input_ref=side['input'], launch_ref=side['launch'], task_ref=side['task'], worker_ref=side['workerLog'], worker_session=side['sessionId'], worker_turn=side['turnId'], coordinator_path=c['log']['authorityPath'], coordinator_turn=c['turnId'], snapshot_ref=c['log']['snapshot'], sidecar_path=side_path,job_ref=side['taskTransport'].get('job') if type(side['taskTransport']) is dict else None)
    need(type(side['version']) is int and encoded(result) == encoded(side), 'sidecar does not match raw authority')
    return result

def write_new(path, data):
    with path.open('xb') as handle:
        handle.write(data)

def capture(policy, *, role, input_path, launch_path, task_path, worker_log, worker_session, worker_turn, coordinator_log, coordinator_turn, snapshot_path, sidecar_path, job_path=None):
    """Capture after actual worker finish; exclusive writes, no raw log fabrication.

    Snapshot/sidecar may remain held on failure. Nothing existing is overwritten.
    Coordinator snapshot is selected through the exact spawn receipt and safely
    ignores later root work. Revalidation rereads authority before returning.
    """
    snapshot_path = policy.path(str(snapshot_path), private=True, existing=False)
    sidecar_path = policy.path(str(sidecar_path), private=True, existing=False)
    need(snapshot_path != sidecar_path and not snapshot_path.exists() and not sidecar_path.exists(), 'exclusive evidence paths required')
    task = policy.path(str(task_path), private=True).read_bytes().decode('utf-8')
    cp = policy.path(str(coordinator_log), authority=True)
    raw = cp.read_bytes()
    # A live coordinator can currently be appending its last record. Ignore only
    # that incomplete tail; selected receipt must already be a complete line.
    complete_end = raw.rfind(b'\n') + 1
    cr = rows(raw[:complete_end])
    opaque=initial_opaque(rows(policy.path(str(worker_log),authority=True).read_bytes()))
    ids = [payload(r).get('call_id') for r in cr if r[0].get('type') == 'response_item' and payload(r).get('type') == 'function_call' and payload(r).get('name') == 'spawn_agent' and parse(payload(r).get('arguments', '')).get('message') in (task,opaque)]
    need(len(ids) == 1, 'unique task spawn required')
    receipts = [i for i, r in enumerate(cr) if r[0].get('type') == 'response_item' and payload(r).get('type') == 'function_call_output' and payload(r).get('call_id') == ids[0]]
    need(len(receipts) == 1, 'unique spawn result required')
    prefix = raw[:sum(r[2] for r in cr[:receipts[0]+1])]
    write_new(snapshot_path, prefix)
    evidence = derive(policy, role=role, input_ref=policy.ref(input_path, private=True), launch_ref=policy.ref(launch_path, private=True), task_ref=policy.ref(task_path, private=True), worker_ref=policy.ref(worker_log, authority=True), worker_session=worker_session, worker_turn=worker_turn, coordinator_path=cp, coordinator_turn=coordinator_turn, snapshot_ref=policy.ref(snapshot_path, private=True), sidecar_path=sidecar_path,job_ref=policy.ref(job_path,private=True) if job_path is not None else None)
    write_new(sidecar_path, (encoded(evidence)+'\n').encode('utf-8'))
    return validate(policy, sidecar_path)

def validate_coverage(policy, sidecars, expected_outputs):
    """Validate exactly-once source/cut coverage and distinct fresh split sessions."""
    need(type(sidecars) is list and sidecars, 'evidence list required')
    results = [validate(policy, p) for p in sidecars]
    need(len({r['sessionId'] for r in results}) == len(results), 'reused review session')
    for r in results:
        forbidden = list(sidecars) + [x[k]['path'] for x in results for k in ('task', 'launch')] + [x['coordinator']['log']['snapshot']['path'] for x in results]
        validate_dag(policy, [r['input']['path']], forbidden + [o['path'] for o in r['outputs']])
        for o in r['outputs']:
            validate_dag(policy, [o['path']], forbidden)
    actual = [o for r in results for o in r['outputs']]
    need(len({o['kind'] for o in actual}) == len(actual) and len({policy.path(o['path'], private=True) for o in actual}) == len(actual), 'duplicate evidence coverage')
    need(encoded(sorted(actual, key=lambda o:o['kind'])) == encoded(sorted(expected_outputs, key=lambda o:o['kind'])) and {o['kind'] for o in actual} == {'source-review', 'cut-review'}, 'incomplete evidence coverage')
    return results

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('capture', 'validate'))
    parser.add_argument('--root', default=str(ROOT))
    parser.add_argument('--sessions-root', default=str(Path.home()/'.codex/sessions'))
    parser.add_argument('--coordinator-method', required=True, help='trusted JSON provider/model/reasoning')
    parser.add_argument('--sidecar', required=True)
    for name in ('role', 'input-path', 'launch-path', 'task-path', 'worker-log', 'worker-session', 'worker-turn', 'coordinator-log', 'coordinator-turn', 'snapshot-path'):
        parser.add_argument('--'+name)
    args = vars(parser.parse_args())
    policy = Policy(Path(args.pop('root')), Path(args.pop('sessions_root')), parse(args.pop('coordinator_method')))
    action, sidecar = args.pop('action'), args.pop('sidecar')
    try:
        result = validate(policy, sidecar) if action == 'validate' else capture(policy, sidecar_path=sidecar, **args)
        print(encoded({'status': 'parser-validated-not-production-qualified', 'sessionId': result['sessionId'], 'semanticStageCaptureClaimed': False, 'codeSourceStageCaptureClaimed': False}))
    except (EvidenceError, OSError, UnicodeError, TypeError, KeyError) as exc:
        parser.exit(1, 'HELD: '+type(exc).__name__+'\n')

if __name__ == '__main__':
    main()
