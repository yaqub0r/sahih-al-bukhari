"""Additive English-reference comparison of an immutable Arabic-first candidate.

This module cannot enable a frozen translation profile, clear a material finding,
or authorize publication. Authentic independent host evidence is a separate gate.
"""
from pathlib import Path
import hashlib


def need(value, message):
    if not value:
        raise ValueError(message)


def closed(value, keys):
    need(type(value) is dict and set(value) == set(keys.split()), 'closed shape: ' + keys)


def text(value):
    need(type(value) is str and bool(value.strip()), 'nonempty text')


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate_registry(registry, reference_path, decision_path):
    closed(registry, 'version witnessId translator edition url retrievedDate referenceSha256 originalHtmlSha256 decisionSha256 permissionStatus explicitRestrictionFound licenseGranted privateComparisonAllowed redistributionAllowed termsReview limitations')
    need(type(registry['version']) is int and registry['version'] == 1, 'registry version')
    for key in ('witnessId', 'translator', 'edition', 'url', 'retrievedDate', 'originalHtmlSha256'):
        text(registry[key])
    need(registry['referenceSha256'] == file_hash(reference_path), 'reference bytes changed')
    need(registry['decisionSha256'] == file_hash(decision_path), 'owner policy changed')
    need(registry['permissionStatus'] == 'permission unconfirmed; owner accepts risk', 'risk is not a license')
    need(registry['explicitRestrictionFound'] is False and registry['licenseGranted'] is False
         and registry['privateComparisonAllowed'] is True and registry['redistributionAllowed'] is False,
         'private accepted-risk use only; explicit restrictions must hold')
    for key in ('termsReview', 'limitations'):
        need(type(registry[key]) is list and registry[key], 'record terms and limits')
        for row in registry[key]:
            text(row)
    return registry


def validate_review(review, source, candidate, reference, *, input_sha256, witness_id):
    closed(review, 'version kind inputSha256 witnessId sourceUnitIds units findings verdict limits')
    need(type(review['version']) is int and review['version'] == 1
         and review['kind'] == 'private-english-reference-comparison-v1', 'comparison version')
    need(review['inputSha256'] == input_sha256 and review['witnessId'] == witness_id, 'comparison input binding')
    ids = [u['id'] for u in source['units']]
    need(len(ids) == len(set(ids)) and review['sourceUnitIds'] == ids, 'exact source order')
    need([u['id'] for u in candidate['units']] == ids, 'candidate scope drift')
    need(candidate['status'] == 'agent_complete' and candidate['humanReview'] == 'unreviewed', 'completed Arabic-first candidate required')
    need(type(review['units']) is list and [r['unitId'] for r in review['units']] == ids, 'complete comparison coverage')
    need(type(review['findings']) is list, 'findings inventory')
    findings = {}
    for f in review['findings']:
        closed(f, 'id unitId start end severity detail arabicBasis recommendedAction')
        text(f['id']); need(f['id'] not in findings and f['unitId'] in ids, 'finding identity')
        arabic = source['units'][ids.index(f['unitId'])]['arabic']
        need(type(f['start']) is int and type(f['end']) is int and 0 <= f['start'] < f['end'] <= len(arabic), 'finding span')
        need(f['severity'] in ('material', 'reference-error', 'nonmaterial'), 'finding severity')
        for k in ('detail', 'arabicBasis', 'recommendedAction'):
            text(f[k])
        findings[f['id']] = f
    used = set()
    for s, t, row in zip(source['units'], candidate['units'], review['units']):
        closed(row, 'unitId clauses')
        need(t['arabic'] == s['arabic'], 'candidate Arabic differs')
        need(type(row['clauses']) is list and row['clauses'], 'clause coverage required')
        end = 0
        for clause in row['clauses']:
            closed(clause, 'start end referenceStart referenceEnd status findingIds note')
            need(type(clause['start']) is int and type(clause['end']) is int
                 and clause['start'] == end < clause['end'] <= len(s['arabic']), 'complete contiguous Arabic coverage')
            end = clause['end']; text(clause['note'])
            need(clause['status'] in ('agreement', 'difference', 'reference-omission', 'unavailable'), 'clause status')
            a, z = clause['referenceStart'], clause['referenceEnd']
            if clause['status'] in ('reference-omission', 'unavailable'):
                need(a is None and z is None, 'omission cannot assert a reference span')
            else:
                need(type(a) is int and type(z) is int and 0 <= a < z <= len(reference), 'exact reference span')
            keys = clause['findingIds']
            need(type(keys) is list and len(keys) == len(set(keys)), 'finding links')
            need(clause['status'] != 'difference' or bool(keys), 'difference needs accounted finding')
            for key in keys:
                need(key in findings, 'unknown finding')
                f = findings[key]
                need(f['unitId'] == row['unitId'] and clause['start'] <= f['start'] < f['end'] <= clause['end'], 'finding does not belong to clause')
                used.add(key)
        need(end == len(s['arabic']), 'Arabic suffix omitted')
    need(used == set(findings), 'unlinked finding')
    need(review['verdict'] in ('comparison-complete', 'hold'), 'honest comparison verdict')
    need(review['verdict'] != 'comparison-complete' or not any(c['status'] == 'unavailable' for u in review['units'] for c in u['clauses']), 'unavailable retrieval is a hold')
    need(type(review['limits']) is list and review['limits'], 'comparison limits')
    for limit in review['limits']: text(limit)
    return {'comparedUnits': len(ids), 'materialFindingIds': [f['id'] for f in findings.values() if f['severity'] == 'material'],
            'referenceErrorIds': [f['id'] for f in findings.values() if f['severity'] == 'reference-error'],
            'candidateChanged': False, 'publicationAuthorized': False}


def unit_dependencies(source_unit, english_unit, graph_unit, ledger_facts, policy_hashes):
    """Explicit local dependency key; callers must include governing context too.

    This is a cache key, never semantic qualification or permission to reuse an
    old audit. A qualifying receipt must also bind its context and method.
    """
    import json
    value = [source_unit, english_unit, graph_unit, ledger_facts, policy_hashes]
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':'), allow_nan=False).encode('utf8')).hexdigest()
