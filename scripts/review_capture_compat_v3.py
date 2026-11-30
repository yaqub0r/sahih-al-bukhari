"""Revalidate retained v1 review jobs after exact Windows stdout CRLF conversion.

This additive adapter imports the frozen implementations into private module
namespaces. It changes only a reversible, hash-proven marked-text transport
variant. Original job/code/log bytes, identity, method, first-turn, spawn and
completion gates remain unchanged. It cannot qualify incomplete semantic work.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


h = load('_review_crlf_host_v3', ROOT / 'scripts/review_host_v3.py')
j = load('_review_crlf_job_v3', ROOT / 'scripts/review_job_v3.py')
original_output = h.completed_metadata_output
original_metadata_binding = h.job_metadata_binding


def normalize_marked(body):
    if not body.startswith(('BEGIN-BOUNDED-METADATA ', 'BEGIN-BOUNDED-VIEW ')) or '\r' not in body:
        return body
    first, separator, rest = body.partition('\r\n')
    h.need(separator and re.fullmatch(r'BEGIN-BOUNDED-(METADATA|VIEW) [0-9a-f]{64}', first), 'unsupported CRLF marker')
    kind = first.split(' ')[0].removeprefix('BEGIN-BOUNDED-')
    digest = first.rsplit(' ', 1)[1]
    ending = 'END-BOUNDED-' + kind + ' ' + digest + '\r\n'
    h.need(rest.endswith(ending), 'CRLF closing marker differs')
    payload = rest[:-len(ending)]
    h.need('\r' not in payload.replace('\r\n', '') and '\n' not in payload.replace('\r\n', ''), 'mixed newline transport')
    canonical = payload.replace('\r\n', '\n')
    h.need(hashlib.sha256(canonical.encode('utf8')).hexdigest() == digest, 'CRLF reversal does not reproduce pinned bytes')
    result = first + '\n' + canonical + ending.replace('\r\n', '\n')
    h.need(result.replace('\n', '\r\n') == body, 'nonreversible newline conversion')
    return result


def completed_output(obj):
    return normalize_marked(original_output(obj))


def metadata_binding(*args, **kwargs):
    result = original_metadata_binding(*args, **kwargs)
    records = args[2]
    actual = original_output(h.payload(records[result['recordIndex']]))
    if actual != normalize_marked(actual):
        result['variant'] = 'exact-marked-job-windows-crlf-roundtrip-v1'
    return result


h.completed_metadata_output = completed_output
h.job_metadata_binding = metadata_binding
j.host = h


def validate_exposure(policy, host_path, job_path, job_sha256, task_path):
    evidence = h.validate(policy, host_path)
    result = j.validate_exposure(policy, host_path, job_path, job_sha256, task_path)
    value, export = j.job(job_path, job_sha256, policy.root)
    instruction_count = len(j.instruction_parts(j.checked(value['instructions'], policy.root)))
    rows = h.rows(policy.readref(evidence['workerLog'], authority=True))
    matched = {r['recordIndex']: index for index, r in enumerate(result['reads'])}
    physical = []; ancillary_extra = semantic_extra = diagnostic_extra = 0
    for index, row in enumerate(rows):
        obj = h.payload(row)
        if row[0].get('type') != 'response_item' or obj.get('type') not in ('function_call_output', 'custom_tool_call_output'):
            continue
        if not evidence['workerTaskRecord']['index'] < index <= evidence['submissionRecord']['index']:
            continue
        try: actual = original_output(obj)
        except h.EvidenceError: continue
        canonical = normalize_marked(actual)
        extra = len(actual.encode('utf8')) - len(canonical.encode('utf8'))
        h.need(extra >= 0, 'unsupported byte reduction')
        if index in matched:
            physical.append(dict(recordIndex=index, actualBytes=len(actual.encode('utf8')),
                                 canonicalBytes=len(canonical.encode('utf8')), crlfBytesAdded=extra))
            if matched[index] < 1 + instruction_count: ancillary_extra += extra
            else: semantic_extra += extra
        else:
            diagnostic_extra += extra; ancillary_extra += extra
    result['ancillaryBytes'] += ancillary_extra
    result['semanticInputBytes'] += semantic_extra
    result['diagnosticBytes'] += diagnostic_extra
    result['actorBytes'] += ancillary_extra + semantic_extra
    h.need(result['ancillaryBytes'] <= j.ANCILLARY_MAX and result['diagnosticBytes'] <= 2000
           and result['actorBytes'] <= j.ACTOR_MAX, 'physical CRLF bytes exceed unchanged allowance')
    result['physicalReadBytes'] = physical
    result['transportCompatibility'] = dict(kind='exact-windows-crlf-roundtrip-v1',
        adapter=j.ref(__file__), underlyingHost=j.ref(h.__file__), underlyingRunner=j.ref(j.__file__),
        limit='Only exact marked UTF8 payloads whose CRLF reversal reproduces their declared raw hash; all actual bytes count. No semantic completion is inferred.')
    return result
