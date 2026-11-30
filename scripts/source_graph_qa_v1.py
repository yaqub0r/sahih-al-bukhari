"""Validate complete independent source-only QA; bilingual audit stays separate."""
from scripts.reference_comparison_v1 import closed, need, text
from scripts import hadith_structure as h1, hadith_structure_v2 as h2


def validate(review, source, graph, ledger, *, input_sha256):
    (h2 if graph.get('version') == 2 else h1).validate(source, graph, ledger)
    closed(review, 'version kind inputSha256 unitDecisions edgeDecisions uncertainties findings agentFixableHolds verdict limits')
    need(type(review['version']) is int and review['version'] == 1 and
         review['kind'] == 'private-complete-source-graph-qa-v1', 'source QA version')
    need(review['inputSha256'] == input_sha256, 'exact source QA input')
    units = graph['units']; ids = [u['id'] for u in units]
    need(ids == [u['id'] for u in source['units']], 'exact full source order')
    need(type(review['unitDecisions']) is list and len(review['unitDecisions']) == len(ids), 'all source units require QA')
    held = []
    for i, row in enumerate(review['unitDecisions']):
        need(type(row) is list and len(row) == 3 and type(row[0]) is int and row[0] == i,
             'ordered unit judgment [index, disposition, reason]')
        need(row[1] in ('pass', 'hold'), 'honest unit disposition'); text(row[2])
        if row[1] == 'hold': held.append([ids[i], None])
    edges = [(i, e['id']) for i, u in enumerate(units) for e in u['edges']]
    need(type(review['edgeDecisions']) is list and len(review['edgeDecisions']) == len(edges), 'all current edges require QA')
    for row, expected in zip(review['edgeDecisions'], edges):
        need(type(row) is list and len(row) == 4 and type(row[0]) is int and (row[0], row[1]) == expected,
             'ordered current edge judgment')
        need(row[2] in ('pass', 'hold'), 'honest edge disposition'); text(row[3])
        if row[2] == 'hold': held.append([ids[row[0]], row[1]])
    uncertain = []
    for i, u in enumerate(units):
        reports = [r for r in u['reports'] if r['status'] == 'uncertain']
        uncertain.extend((i, r['id']) for r in reports)
        if u['status'] == 'uncertain' and not reports: uncertain.append((i, None))
    need(type(review['uncertainties']) is list and len(review['uncertainties']) == len(uncertain), 'complete genuine uncertainty inventory')
    for row, expected in zip(review['uncertainties'], uncertain):
        need(type(row) is list and len(row) == 3 and type(row[0]) is int and (row[0], row[1]) == expected,
             'ordered actual uncertainty judgment'); text(row[2])
    need(type(review['findings']) is list and type(review['agentFixableHolds']) is list, 'explicit QA findings/holds')
    seen = set()
    for f in review['findings']:
        closed(f, 'id unitId edgeId status detail')
        text(f['id']); text(f['detail'])
        need(f['id'] not in seen and f['unitId'] in ids, 'unique scoped QA finding'); seen.add(f['id'])
        need(f['edgeId'] is None or f['edgeId'] in [e['id'] for e in units[ids.index(f['unitId'])]['edges']], 'finding edge scope')
        need(f['status'] in ('hold', 'human-only'), 'honest finding status')
        if f['status'] == 'hold': held.append([f['unitId'], f['edgeId']])
    for hold in review['agentFixableHolds']: text(hold)
    need(review['verdict'] in ('SOURCE_QA_PASS', 'SOURCE_QA_HOLD'), 'source QA verdict')
    need(review['verdict'] != 'SOURCE_QA_PASS' or not held and not review['agentFixableHolds'], 'source QA holds cannot pass')
    need(type(review['limits']) is list and review['limits'], 'QA limits')
    for value in review['limits']: text(value)
    return dict(checkedUnits=len(ids), checkedEdges=len(edges), retainedUncertainties=len(uncertain),
                heldTargets=held, bilingualAuditComplete=False, publicationAuthorized=False)
