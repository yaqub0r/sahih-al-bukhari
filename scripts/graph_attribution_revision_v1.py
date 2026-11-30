"""Bounded addition of omitted textual attributions; no uncertainty clearance."""
import copy
from scripts.reference_comparison_v1 import closed, need, text
from scripts import hadith_structure as h1, hadith_structure_v2 as h2

def propose(review, source, graph, ledger, *, input_sha256, target_ids):
    validator = h2 if graph.get('version') == 2 else h1
    validator.validate(source, graph, ledger)
    closed(review, 'version kind inputSha256 decisions verdict limits')
    need(type(review['version']) is int and review['version'] == 1 and review['kind'] == 'private-graph-attribution-revision-v1', 'attribution revision schema')
    need(review['inputSha256'] == input_sha256, 'exact correction input')
    need(type(review['decisions']) is list and [d['unitId'] for d in review['decisions']] == target_ids and len(set(target_ids)) == len(target_ids), 'exact ordered held units')
    result = copy.deepcopy(graph); old = {u['id']:u for u in graph['units']}; new = {u['id']:u for u in result['units']}; sb = {u['id']:u for u in source['units']}
    held = []; changed = []
    for d in review['decisions']:
        closed(d, 'unitId disposition reason sourceAnchors addNodes addEdges extensions unitNote')
        uid = d['unitId']; need(uid in old, 'declared target exists'); text(d['reason'])
        need(d['disposition'] in ('retain','extend','hold'), 'honest correction decision')
        need(type(d['sourceAnchors']) is list and d['sourceAnchors'], 'source grounded decision')
        for a in d['sourceAnchors']:
            closed(a, 'start end arabic'); need(type(a['start']) is int and type(a['end']) is int and 0 <= a['start'] < a['end'] <= len(sb[uid]['arabic']) and sb[uid]['arabic'][a['start']:a['end']] == a['arabic'], 'exact source anchor')
        for key in ('addNodes','addEdges','extensions'): need(type(d[key]) is list, 'explicit bounded changes')
        if d['disposition'] != 'extend':
            need(not d['addNodes'] and not d['addEdges'] and not d['extensions'] and d['unitNote'] is None, 'non-extension cannot alter graph')
            if d['disposition'] == 'hold': held.append(uid)
            continue
        need(len(d['addNodes']) <= 1 and len(d['addEdges']) == 1 and d['extensions'], 'one omitted attribution only')
        u = new[uid]; existing_nodes = {n['id'] for n in u['nodes']}; existing_edges = {e['id'] for e in u['edges']}
        for n in d['addNodes']:
            need(n['id'] not in existing_nodes and n['kind'] == 'narrator' and n['status'] == 'resolved', 'new resolved source occurrence only')
            need(not any(old_node['kind'] == 'narrator' and (old_node['start'], old_node['end']) == (n['start'], n['end']) for old_node in u['nodes']), 'reuse existing physical narrator occurrence')
            existing_nodes.add(n['id']); u['nodes'].append(copy.deepcopy(n))
        edge = d['addEdges'][0]
        need(edge['id'] not in existing_edges and edge['from'] in existing_nodes and edge['to'] in existing_nodes, 'new edge with actual endpoints')
        need(edge['from'] in {n['id'] for n in old[uid]['nodes']} and edge['mode'] == 'explicit', 'omitted explicit textual attribution only')
        node_by_id = {n['id']: n for n in u['nodes']}
        need(all(node_by_id[edge[key]]['kind'] == 'narrator' and node_by_id[edge[key]]['status'] == 'resolved' and node_by_id[edge[key]]['nameId'] is not None for key in ('from','to')), 'resolved registered narrator endpoints only')
        need(not any((e['from'], e['to'], e['start'], e['end']) == (edge['from'], edge['to'], edge['start'], edge['end']) for e in u['edges']), 'cannot duplicate or strengthen an existing relation')
        u['edges'].append(copy.deepcopy(edge)); paths = {p['id']:p for p in u['paths']}; seen = set()
        for ext in d['extensions']:
            closed(ext, 'pathId nodeIds edgeIds note'); pid = ext['pathId']
            need(pid in paths and pid not in seen, 'unique existing path extension'); seen.add(pid); p = paths[pid]
            need(ext['nodeIds'] == [edge['to']] and ext['edgeIds'] == [edge['id']] and p['nodeIds'][-1] == edge['from'], 'one exact shared suffix extension')
            text(ext['note']); p['nodeIds'].extend(ext['nodeIds']); p['edgeIds'].extend(ext['edgeIds']); p['note'] = ext['note']
        if d['unitNote'] is not None: text(d['unitNote']); u['note'] = d['unitNote']
        changed.append(uid)
    need(review['verdict'] in ('revision-complete','hold') and (review['verdict'] != 'revision-complete' or not held), 'held graph correction cannot complete')
    need(type(review['limits']) is list and review['limits'], 'honest correction limits')
    for limit in review['limits']: text(limit)
    validator.validate(source, result, ledger)
    return result, dict(changedUnitIds=changed,heldUnitIds=held,sourceQaComplete=False,bilingualAuditComplete=False,publicationAuthorized=False)
