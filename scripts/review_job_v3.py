"""Bounded, append-only JSON data transport for independent review workers.

Mechanical input/output only. A committed file is not semantic admission.
Historical jobs and their host adapters remain immutable.
"""
from pathlib import Path
import argparse
import contextlib
import re
import base64
import hashlib
import json
import os
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import review_host_v3 as host

ANCILLARY_MAX = 84000
ACTOR_MAX = 384000
OUTPUT_RESERVE = 65536
RECOVERY_RESERVE = 16384
DRAFT_MAX = 55000
OUTPUT_MAX = 60000
VIEW_MAX = 48000


def require(value, message):
    if not value:
        raise ValueError(message)


def raw_hash(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(',', ':'), allow_nan=False) + '\n').encode('utf8')


def private(path, root=ROOT):
    path = Path(path).absolute()
    resolved = path.resolve()
    boundary = (root / '.runtime').resolve()
    require(resolved.is_relative_to(boundary), 'private runtime boundary')
    for part in [path, *path.parents]:
        require(not part.is_symlink() and not part.is_junction(), 'reparse path')
    return resolved


def ref(path):
    raw = Path(path).read_bytes()
    return dict(path=str(Path(path).resolve()), sha256=raw_hash(raw), bytes=len(raw))


def checked(value, root=ROOT):
    require(type(value) is dict and set(value) == {'path', 'sha256', 'bytes'}, 'raw reference shape')
    path = private(value['path'], root)
    raw = path.read_bytes()
    require(type(value['bytes']) is int and len(raw) == value['bytes']
            and raw_hash(raw) == value['sha256'], 'raw reference drift')
    return raw


def job(path, digest, root=ROOT, check_helper=True):
    path = private(path, root)
    raw = path.read_bytes()
    require(raw_hash(raw) == digest, 'job digest drift')
    value = host.parse(raw)
    fields = {'agentPath', 'batchId', 'export', 'input', 'instructions', 'ioHelper', 'output', 'role'}
    require(type(value) is dict and fields <= set(value) <= fields | {'excludedSessions'}, 'job shape')
    require(value['role'] in host.ROLES and len(host.ROLES[value['role']]) == 1, 'unsupported role')
    require(type(value['agentPath']) is str and re.fullmatch(r'/root/[a-z0-9_]+', value['agentPath']), 'exact direct worker route')
    for key in ('input', 'instructions', 'export'):
        checked(value[key], root)
    helper = value['ioHelper']
    require(type(helper) is dict and set(helper) == {'path', 'sha256', 'bytes'}, 'helper reference')
    if check_helper:
        require(Path(helper['path']).resolve() == Path(__file__).resolve()
                and helper == ref(__file__), 'reviewed helper drift')
    export = host.parse(checked(value['export'], root))
    require(export['role'] == value['role'] and export['plan'] == value['input']
            and export['batchId'] == value['batchId'], 'export binding')
    require(type(export['views']) is list and export['views'], 'complete views required')
    require(len({v['path'] for v in export['views']}) == len(export['views']), 'duplicate view path')
    if check_helper:
        require(export.get('hostAdapter') == ref(host.__file__), 'reviewed host adapter drift')
    for view in export['views']:
        require(len(checked(view, root)) <= VIEW_MAX, 'view exceeds 48000 bytes')
    output = private(value['output'], root)
    require(output.parent == path.parent and output.name == 'review.json', 'exact job-owned output')
    forbidden = {Path(value[k]['path']).resolve() for k in ('input', 'instructions', 'export', 'ioHelper')}
    forbidden |= {Path(v['path']).resolve() for v in export['views']}
    require(output not in forbidden and output != path, 'input/output alias')
    return value, export


def marker(raw, metadata=False):
    kind = 'METADATA' if metadata else 'VIEW'
    return ('BEGIN-BOUNDED-' + kind + ' ' + raw_hash(raw) + '\n'
            + raw.decode('utf8') + 'END-BOUNDED-' + kind + ' ' + raw_hash(raw) + '\n')


def instruction_parts(raw):
    """Keep complete UTF8 lines below the outer tool display ceiling."""
    raw.decode('utf8')
    parts = []; current = b''
    for line in raw.splitlines(keepends=True):
        require(len(line) <= 12000, 'instruction line exceeds bounded reader size')
        if current and len(current) + len(line) > 12000:
            parts.append(current); current = b''
        current += line
    if current: parts.append(current)
    require(parts and b''.join(parts) == raw, 'complete instruction partition')
    return parts


def preflight(path, digest, task_path, root=ROOT):
    value, export = job(path, digest, root)
    task = private(task_path, root).read_bytes()
    ancillary = len(task) + len(marker(Path(path).read_bytes(), True).encode('utf8'))
    ancillary += sum(len(marker(part).encode('utf8')) for part in instruction_parts(checked(value['instructions'], root)))
    ancillary += value['ioHelper']['bytes']
    semantic = sum(len(marker(checked(v, root)).encode('utf8')) for v in export['views'])
    require(ancillary + RECOVERY_RESERVE <= ANCILLARY_MAX, '84000 input allowance/recovery reserve')
    require(semantic + ANCILLARY_MAX + OUTPUT_RESERVE <= ACTOR_MAX, '384000 aggregate allowance')
    return dict(ancillaryBytes=ancillary, semanticViewBytes=semantic,
                recoveryBytes=ANCILLARY_MAX-ancillary, actorReservedBytes=semantic+ANCILLARY_MAX+OUTPUT_RESERVE,
                actorLimit=ACTOR_MAX, outputLimit=OUTPUT_MAX)


@contextlib.contextmanager
def stream_lock(output):
    """OS ownership releases after a crash; no polling or stale lock deletion."""
    if os.name == 'nt':
        import ctypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
        kernel.CreateMutexW.restype = ctypes.c_void_p
        kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        kernel.ReleaseMutex.argtypes = [ctypes.c_void_p]
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        handle = kernel.CreateMutexW(None, False, 'Local\\BukhariReview-' + raw_hash(str(output).lower().encode('utf8')))
        require(handle, 'mutex creation')
        acquired = False
        try:
            acquired = kernel.WaitForSingleObject(handle, 0) in (0, 128)
            require(acquired, 'stream is owned by another writer')
            yield
        finally:
            if acquired: kernel.ReleaseMutex(handle)
            kernel.CloseHandle(handle)
    else:
        import fcntl
        lock_path = output.with_suffix('.lock')
        require(not lock_path.is_symlink(), 'lock symlink')
        with lock_path.open('a+b') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError('stream is owned by another writer')
            try: yield
            finally: fcntl.flock(lock, fcntl.LOCK_UN)


def saved_state(state, digest):
    require(state.is_file() and not state.is_symlink(), 'stream state required')
    value = host.parse(state.read_bytes())
    require(type(value) is dict and set(value) == {'jobSha256', 'totalBytes', 'sha256'}, 'stream state shape')
    require(value['jobSha256'] == digest and type(value['totalBytes']) is int
            and 0 < value['totalBytes'] <= DRAFT_MAX
            and type(value['sha256']) is str and re.fullmatch('[0-9a-f]{64}', value['sha256']), 'stream state binding')
    return value


def complete_bytes(output, state, digest):
    saved = saved_state(state, digest)
    require(not output.is_symlink() and not output.is_junction(), 'output reparse')
    raw = output.read_bytes()
    require(len(raw) == saved['totalBytes'] and raw_hash(raw) == saved['sha256'], 'committed output/state conflict')
    host.parse(raw)
    return raw


def append_data(path, digest, *, total, final_sha, offset, prefix_sha, data, root=ROOT):
    value, _ = job(path, digest, root)
    require(type(total) is int and 0 < total <= DRAFT_MAX, '55000 draft cap')
    require(type(offset) is int and offset >= 0, 'offset')
    require(type(final_sha) is str and re.fullmatch('[0-9a-f]{64}', final_sha), 'final SHA256')
    require(type(prefix_sha) is str and re.fullmatch('[0-9a-f]{64}', prefix_sha), 'prefix SHA256')
    chunk = base64.b64decode(data, validate=True)
    require(base64.b64encode(chunk).decode('ascii') == data and 0 < len(chunk) <= 3072, 'canonical bounded data chunk')
    output = private(value['output'], root)
    pending, state = output.with_suffix('.pending'), output.with_suffix('.state.json')
    expected = encoded(dict(jobSha256=digest, totalBytes=total, sha256=final_sha))
    require(len(expected) <= 512, 'state cap')
    with stream_lock(output):
        job(path, digest, root)
        require(not pending.is_symlink() and not state.is_symlink(), 'stream reparse')
        if output.exists():
            complete = complete_bytes(output, state, digest)
            require(state.read_bytes() == expected, 'committed stream declaration differs')
            require(offset + len(chunk) <= total and raw_hash(complete[:offset]) == prefix_sha
                    and complete[offset:offset+len(chunk)] == chunk, 'committed retry differs')
            if pending.exists(): require(pending.read_bytes() == complete, 'pending output conflict')
            return 'already-committed'
        if not state.exists():
            require(offset == 0 and not pending.exists(), 'orphan partial preserved')
            with state.open('xb') as f:
                f.write(expected); f.flush(); os.fsync(f.fileno())
        require(state.read_bytes() == expected, 'stream ownership')
        if not pending.exists():
            require(offset == 0, 'missing pending stream')
            with pending.open('xb') as f: f.flush(); os.fsync(f.fileno())
        current = pending.read_bytes()
        require(offset <= len(current) and raw_hash(current[:offset]) == prefix_sha, 'prefix mismatch')
        tail = current[offset:]
        require(len(tail) <= len(chunk) and chunk.startswith(tail), 'conflicting retry preserved')
        require(offset + len(chunk) <= total, 'draft overrun')
        rest = chunk[len(tail):]
        if rest:
            with pending.open('ab') as f:
                f.write(rest); f.flush(); os.fsync(f.fileno())
        return 'appended'


def commit_data(path, digest, root=ROOT):
    value, _ = job(path, digest, root)
    output = private(value['output'], root)
    pending, state = output.with_suffix('.pending'), output.with_suffix('.state.json')
    with stream_lock(output):
        job(path, digest, root)
        if output.exists():
            raw = complete_bytes(output, state, digest)
            if pending.exists():
                require(pending.read_bytes() == raw, 'pending/committed conflict')
                pending.unlink()
        else:
            raw = complete_bytes(pending, state, digest)
            job(path, digest, root)
            # Same-directory hard link is atomic and never replaces a target.
            # Retained state proves length/hash after an interrupted commit.
            os.link(pending, output)
            require(complete_bytes(output, state, digest) == raw, 'published bytes differ')
            pending.unlink()
        obj = host.parse(raw)
        return dict(version=1, role=value['role'], inputSha256=value['input']['sha256'],
                    outputs=[dict(kind=next(iter(host.ROLES[value['role']])), **ref(output),
                                  canonicalSha256=host.canonical(obj))])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['read', 'preflight', 'append', 'commit'])
    p.add_argument('--job', required=True); p.add_argument('--sha256', required=True)
    p.add_argument('--selector', choices=['metadata', 'instructions', 'view'])
    p.add_argument('--index', type=int); p.add_argument('--task')
    p.add_argument('--total', type=int); p.add_argument('--final-sha'); p.add_argument('--offset', type=int)
    p.add_argument('--prefix-sha'); p.add_argument('--data')
    a = p.parse_args()
    try:
        if a.action == 'read':
            v, export = job(a.job, a.sha256)
            if a.selector == 'metadata': raw = Path(a.job).read_bytes()
            elif a.selector == 'instructions':
                parts = instruction_parts(checked(v['instructions']))
                require(type(a.index) is int and 0 <= a.index < len(parts), 'instruction chunk selector')
                raw = parts[a.index]
            else:
                require(a.selector == 'view' and type(a.index) is int and 0 <= a.index < len(export['views']), 'view selector')
                raw = checked(export['views'][a.index])
            sys.stdout.write(marker(raw, a.selector == 'metadata'))
            return 0
        if a.action == 'preflight': result = preflight(a.job, a.sha256, a.task)
        elif a.action == 'append': result = {'transport': append_data(a.job, a.sha256, total=a.total, final_sha=a.final_sha, offset=a.offset, prefix_sha=a.prefix_sha, data=a.data)}
        else: result = commit_data(a.job, a.sha256)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(',', ':')))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(json.dumps({'status': 'HOLD', 'error': str(exc)}))
        return 1


def validate_exposure(policy, host_path, job_path, job_sha256, task_path):
    """Authenticate host first, then prove exact ordered reads and actual budgets.

    No claimed coverage field substitutes for host-written tool output. Failed or
    truncated reads do not qualify; all returned bytes still consume the budget.
    """
    evidence = host.validate(policy, host_path)
    value, export = job(job_path, job_sha256, policy.root)
    require(evidence['role'] == value['role'] and evidence['input'] == value['input'], 'host/job input binding')
    require(len(evidence['outputs']) == 1 and evidence['outputs'][0]['path'] == value['output'], 'host/job output binding')
    require(evidence['task'] == policy.ref(task_path, private=True), 'actual task binding')
    preflight(job_path, job_sha256, task_path, policy.root)
    parts = instruction_parts(checked(value['instructions'], policy.root))
    expected = [marker(Path(job_path).read_bytes(), True)] + [marker(part) for part in parts]
    expected += [marker(checked(v, policy.root)) for v in export['views']]
    raw = policy.readref(evidence['workerLog'], authority=True)
    rows = host.rows(raw)
    next_read = 0; reads = []; all_input = 0; diagnostics = 0; generated = 0
    task_index = evidence['workerTaskRecord']['index']
    final_index = evidence['submissionRecord']['index']
    for index, row in enumerate(rows):
        obj = host.payload(row)
        if row[0].get('type') != 'response_item' or not task_index < index <= final_index:
            continue
        kind = obj.get('type')
        if kind in ('function_call', 'custom_tool_call'):
            code = obj.get('arguments', obj.get('input', ''))
            require(type(code) is str, 'actual generated tool payload')
            generated += len(code.encode('utf8'))
        if kind == 'message' and obj.get('role') == 'assistant':
            for item in obj.get('content', []):
                if item.get('type') == 'output_text': generated += len(item['text'].encode('utf8'))
        if kind not in ('function_call_output', 'custom_tool_call_output'):
            continue
        try:
            body = host.completed_metadata_output(obj)
        except host.EvidenceError:
            body = json.dumps(obj.get('output'), ensure_ascii=False, separators=(',', ':'))
        size = len(body.encode('utf8')); all_input += size
        if next_read < len(expected) and body == expected[next_read]:
            require(host.attributed(obj, evidence['turnId']), 'read turn attribution')
            calls = [(i, host.payload(r)) for i, r in enumerate(rows[:index])
                     if r[0].get('type') == 'response_item' and host.payload(r).get('call_id') == obj.get('call_id')
                     and host.payload(r).get('type') in ('function_call', 'custom_tool_call')]
            require(len(calls) == 1 and task_index < calls[0][0]
                    and host.attributed(calls[0][1], evidence['turnId']), 'paired actual read call')
            reads.append(dict(recordIndex=index, recordSha256=row[1], bytes=size))
            next_read += 1
        else:
            require(body not in expected, 'duplicate or out-of-order semantic read')
            require(next_read > 0, 'metadata must be first complete read')
            diagnostics += size
    require(next_read == len(expected), 'missing complete input read')
    semantic_input = sum(len(x.encode('utf8')) for x in expected[1+len(parts):])
    task_bytes = Path(task_path).stat().st_size
    ancillary = task_bytes + all_input - semantic_input
    require(ancillary <= ANCILLARY_MAX, 'actual inclusive input allowance exceeded')
    require(diagnostics <= 2000, 'diagnostic allowance exceeded')
    require(generated <= OUTPUT_MAX, 'actual generated output allowance exceeded')
    require(task_bytes + all_input + max(generated, OUTPUT_RESERVE) <= ACTOR_MAX, 'actual actor allowance exceeded')
    return dict(version=1, job=ref(job_path), host=ref(host_path), reads=reads,
                ancillaryBytes=ancillary, semanticInputBytes=semantic_input,
                diagnosticBytes=diagnostics, generatedBytes=generated,
                actorBytes=task_bytes+all_input+max(generated, OUTPUT_RESERVE))

if __name__ == '__main__':
    raise SystemExit(main())
