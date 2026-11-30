"""Validate explicit source-grounded graph corrections; never qualify a full audit.

The caller must authenticate the fresh worker and independently qualify any
allowed uncertainty transition. This module cannot grant that authority.
"""
import copy
from scripts.reference_comparison_v1 import closed, need, text
from scripts import hadith_structure as h1, hadith_structure_v2 as h2

FIELDS = {'edges': {'start', 'end', 'mode', 'note'}, 'paths': {'status', 'note'}}


def validate(review, source, graph, ledger, targets, *, input_sha256, allowed_transitions=()):
    structural = h2 if graph.get("version") == 2 else h1
    structural.validate(source, graph, ledger)
    need(type(targets) is list and targets, "explicit graph target inventory")
    originals = {u["id"]: u for u in graph["units"]}
    for target in targets:
        closed(target, "unitId edgeId pathIds")
        need(target["unitId"] in originals, "known declared target unit")
        unit = originals[target["unitId"]]
        need(sum(e["id"] == target["edgeId"] for e in unit["edges"]) == 1, "known declared edge target")
        paths = target["pathIds"]
        need(type(paths) is list and len(paths) == len(set(paths)), "unique declared path targets")
        for pid in paths:
            matches = [p for p in unit["paths"] if p["id"] == pid]
            need(len(matches) == 1 and target["edgeId"] in matches[0]["edgeIds"], "path must contain selected edge")
    closed(review, 'version kind inputSha256 decisions verdict limits')
    need(type(review['version']) is int and review['version'] == 1 and
         review['kind'] == 'private-source-graph-delta-v1', 'graph delta version')
    need(review['inputSha256'] == input_sha256, 'exact graph delta input')
    expected = [(t['unitId'], t['edgeId']) for t in targets]
    need(len(expected) == len(set(expected)), 'unique correction targets')
    need(type(review['decisions']) is list and
         [(d['unitId'], d['edgeId']) for d in review['decisions']] == expected,
         'all ordered graph targets require a decision')
    src = {u['id']: u for u in source['units']}
    original = {u['id']: u for u in graph['units']}
    candidate = copy.deepcopy(graph)
    by = {u['id']: u for u in candidate['units']}
    changes, holds, used = [], [], set()
    for target, decision in zip(targets, review['decisions']):
        closed(decision, 'unitId edgeId disposition reason sourceAnchors changes')
        uid, edge = decision['unitId'], decision['edgeId']
        need(uid in src and uid in original, 'known source/graph unit')
        need(decision['disposition'] in ('retain', 'correct', 'hold'), 'honest disposition')
        text(decision['reason'])
        anchors = decision['sourceAnchors']
        need(type(anchors) is list and anchors, 'literal source basis required')
        for a in anchors:
            closed(a, 'start end arabic')
            need(type(a['start']) is int and type(a['end']) is int and
                 0 <= a['start'] < a['end'] <= len(src[uid]['arabic']) and
                 src[uid]['arabic'][a['start']:a['end']] == a['arabic'], 'exact Arabic anchor')
        need(type(decision['changes']) is list, 'explicit graph changes')
        need(bool(decision['changes']) == (decision['disposition'] == 'correct'),
             'only concrete corrections can change fields')
        if decision['disposition'] == 'hold':
            holds.append([uid, edge])
        allowed = {('edges', edge)} | {('paths', p) for p in target.get('pathIds', [])}
        for c in decision['changes']:
            closed(c, 'collection targetId field old new reason')
            collection, key, field = c['collection'], c['targetId'], c['field']
            need((collection, key) in allowed and field in FIELDS[collection], 'exact permitted target field')
            old_rows = [r for r in original[uid][collection] if r['id'] == key]
            need(len(old_rows) == 1, 'unique original graph target')
            old = old_rows[0]
            need(field in old and type(c['old']) is type(old[field]) and c['old'] == old[field],
                 'exact old field binding')
            need(type(c['new']) is type(c['old']) and c['new'] != c['old'], 'typed actual change')
            point = (uid, collection, key, field)
            need(point not in used, 'duplicate graph change')
            used.add(point)
            text(c['reason'])
            if field in ('mode', 'status') and c['old'] in ('uncertain', 'suspended'):
                transition = (*point, c['old'], c['new'])
                need(c['new'] in ('uncertain', 'suspended') or transition in allowed_transitions,
                     'independently qualified uncertainty transition required')
            next(r for r in by[uid][collection] if r['id'] == key)[field] = copy.deepcopy(c['new'])
            changes.append(dict(unitId=uid, **copy.deepcopy(c)))
    need(review['verdict'] in ('delta-complete', 'hold'), 'honest graph delta verdict')
    need(review['verdict'] != 'delta-complete' or not holds, 'held target blocks completion')
    need(type(review['limits']) is list and review['limits'], 'graph delta limits')
    for value in review['limits']:
        text(value)
    structural.validate(source, candidate, ledger)
    return dict(candidate=candidate, changes=changes, heldTargets=holds,
                fullGraphAuditComplete=False, publicationAuthorized=False)
