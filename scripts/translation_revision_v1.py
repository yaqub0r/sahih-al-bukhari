"""Bounded English revision data and review checks; no historical stage rewriting.

Authentic independent captures and original-core requalification are mandatory
caller responsibilities. Neither proposal construction nor a schema pass admits
or publishes a translation.
"""
import copy
from array import array
from functools import lru_cache
import hashlib
from scripts.reference_comparison_v1 import closed, need, text

CHECKS = {
 'review': ['meaning', 'completeness', 'attribution', 'negation_and_modality', 'unwarranted_additions', 'context_and_repetition'],
 'names': ['proper_name_identity', 'occurrence_coverage', 'source_spans', 'english_spans', 'formula_occurrences', 'formula_referents_and_agreement'],
 'audit': ['meaning', 'completeness', 'attribution', 'negation_and_modality', 'unwarranted_additions', 'context_and_repetition', 'proper_names', 'formulas', 'public_eligibility'],
}


@lru_cache(maxsize=16)
def _unique_alignment(old, new):
    """Keep only matches shared by every optimal subsequence alignment.

    Multiple possible destinations or an optimal path that deletes a source
    character make that character unmappable. No tie is silently selected.
    """
    n, m = len(old), len(new)
    need(n < 65536 and m < 65536 and n * m <= 4000000, 'alignment requires bounded explicit edit evidence')
    prefix = [array('H', [0]) * (m + 1) for _ in range(n + 1)]
    suffix = [array('H', [0]) * (m + 1) for _ in range(n + 1)]
    for i in range(n):
        for k in range(m):
            prefix[i+1][k+1] = prefix[i][k] + 1 if old[i] == new[k] else max(prefix[i][k+1], prefix[i+1][k])
    for i in range(n-1, -1, -1):
        for k in range(m-1, -1, -1):
            suffix[i][k] = suffix[i+1][k+1] + 1 if old[i] == new[k] else max(suffix[i+1][k], suffix[i][k+1])
    optimum = prefix[n][m]; result = []
    for i in range(n):
        can_delete = any(prefix[i][k] + suffix[i+1][k] == optimum for k in range(m+1))
        possible = [k for k in range(m) if old[i] == new[k] and prefix[i][k] + 1 + suffix[i+1][k+1] == optimum]
        result.append(possible[0] if not can_delete and len(possible) == 1 else None)
    return tuple(result)


def _span(old, new, start, end):
    need(type(start) is int and type(end) is int and 0 <= start < end <= len(old), 'valid original English span')
    points = list(_unique_alignment(old, new)[start:end])
    need(all(type(i) is int for i in points) and points == list(range(points[0], points[0] + end - start)),
         'ambiguous, changed or discontinuous name/formula needs explicit new alignment')
    a, z = points[0], points[-1] + 1
    need(old[start:end] == new[a:z], 'literal English span changed')
    return a, z


def propose(base, patches):
    need(base.get('status') == 'agent_complete' and base.get('humanReview') == 'unreviewed', 'qualified immutable base required')
    need(type(patches) is list and patches, 'explicit revision patches required')
    units = {u['id']: u for u in base['units']}
    need(len(units) == len(base['units']), 'unique base units')
    revised = copy.deepcopy(base['units']); by = {u['id']: u for u in revised}
    names = copy.deepcopy(base['names']); seen = set(); remapping = []
    for patch in patches:
        closed(patch, 'unitId oldEnglishSha256 newEnglish reason')
        uid = patch['unitId']; need(uid in units and uid not in seen, 'unique existing correction unit'); seen.add(uid)
        old, new = units[uid]['english'], patch['newEnglish']
        text(new); text(patch['reason'])
        need(hashlib.sha256(old.encode('utf8')).hexdigest() == patch['oldEnglishSha256'] and new != old, 'actual exact-old English edit')
        by[uid]['english'] = new
        for i, target in enumerate(by[uid]['formulaTargets']):
            old_span = [target['start'], target['end']]
            a, z = _span(old, new, *old_span); target.update(start=a, end=z)
            remapping.append(dict(unitId=uid,kind='formula',index=i,old=old_span,new=[a,z],literal=new[a:z]))
        for i, row in enumerate(names):
            if row['unitId'] != uid: continue
            old_span = [row['targetStart'], row['targetEnd']]
            need(old[old_span[0]:old_span[1]] == row['english'], 'original name literal mismatch')
            a, z = _span(old, new, *old_span); row.update(targetStart=a,targetEnd=z)
            need(new[a:z] == row['english'], 'revised name literal mismatch')
            remapping.append(dict(unitId=uid,kind='name',index=i,old=old_span,new=[a,z],literal=row['english']))
    return dict(version=1,kind='private-bounded-english-revision-content-v1',sourceSha256=base['sourceSha256'],
                changedUnitIds=[u['id'] for u in base['units'] if u['id'] in seen],
                units=revised,names=names,unresolved=copy.deepcopy(base['unresolved']),
                unresolvedFindingIds=copy.deepcopy(base['unresolvedFindingIds']),alignmentRemapping=remapping,
                status='proposed',humanReview='unreviewed')


def validate_review(review, proposed, *, stage, input_sha256):
    need(stage in CHECKS, 'known revision stage')
    closed(review, 'version kind inputSha256 stage decisions findings verdict limits')
    need(type(review['version']) is int and review['version'] == 1 and
         review['kind'] == 'private-bounded-english-revision-review-v1' and review['stage'] == stage,
         'exact independent revision stage')
    need(review['inputSha256'] == input_sha256, 'revision stage input binding')
    ids = proposed['changedUnitIds']
    need(type(review['decisions']) is list and [d['unitId'] for d in review['decisions']] == ids, 'every changed unit independently reviewed')
    held = []
    for d in review['decisions']:
        closed(d, 'unitId checks')
        need(type(d['checks']) is list and len(d['checks']) == len(CHECKS[stage]), 'all stage dimensions')
        for row, check in zip(d['checks'], CHECKS[stage]):
            need(type(row) is list and len(row) == 3 and row[0] == check and row[1] in ('pass','hold'), 'explicit ordered semantic judgment')
            text(row[2])
            if row[1] == 'hold': held.append([d['unitId'], check])
    need(type(review['findings']) is list, 'revision findings array')
    seen = set()
    for f in review['findings']:
        closed(f, 'id unitId status detail')
        text(f['id']); text(f['detail'])
        need(f['id'] not in seen and f['unitId'] in ids and f['status'] in ('hold','human-only'), 'scoped unique finding')
        seen.add(f['id'])
        if f['status'] == 'hold': held.append([f['unitId'],f['id']])
    need(review['verdict'] in ('REVISION_PASS','REVISION_HOLD'), 'revision stage verdict')
    need(review['verdict'] != 'REVISION_PASS' or not held, 'held revised content cannot pass')
    need(type(review['limits']) is list and review['limits'], 'revision stage limits')
    for value in review['limits']: text(value)
    return dict(stage=stage,checkedUnitIds=ids,heldChecks=held,publicationAuthorized=False)
