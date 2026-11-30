"""Independent complete affected-unit QA and original-finding accounting."""
from scripts import source_graph_qa_v1 as qa
from scripts.reference_comparison_v1 import closed, need, text

def validate(review, source, graph, ledger, *, owned_ids, context_ids, original_findings, input_sha256):
    closed(review, 'version kind inputSha256 qa resolutions limits')
    need(type(review['version']) is int and review['version'] == 1 and review['kind'] == 'private-affected-source-qa-v1' and review['inputSha256'] == input_sha256, 'exact affected QA input')
    need(len(set(owned_ids + context_ids)) == len(owned_ids + context_ids), 'distinct ownership/context')
    by_id = {u['id']:u for u in source['units']}
    need(owned_ids == [u['id'] for u in source['units'] if u['id'] in {f['unitId'] for f in original_findings}], 'exact ordered held unit ownership')
    closure = set(owned_ids); pending = [c for uid in owned_ids for c in by_id[uid]['contextIds']]
    while pending:
        uid = pending.pop(); need(uid in by_id, 'governing context exists')
        if uid not in closure: closure.add(uid); pending.extend(by_id[uid]['contextIds'])
    need(context_ids == [u['id'] for u in source['units'] if u['id'] in closure and u['id'] not in owned_ids], 'complete exact governing context')
    ids = set(owned_ids + context_ids)
    scoped_source = {**source, 'units':[u for u in source['units'] if u['id'] in ids]}
    scoped_graph = {**graph, 'units':[u for u in graph['units'] if u['id'] in ids]}
    need(len(scoped_source['units']) == len(ids), 'exact scoped source inventory')
    result = qa.validate(review['qa'],scoped_source,scoped_graph,ledger,input_sha256=input_sha256)
    need(type(review['resolutions']) is list and len(review['resolutions']) == len(original_findings), 'every original held finding accounted')
    unresolved = []
    for row, old in zip(review['resolutions'],original_findings):
        closed(row, 'findingId unitId disposition reason')
        need(row['findingId'] == old['id'] and row['unitId'] == old['unitId'] and row['unitId'] in owned_ids, 'exact original held finding')
        need(row['disposition'] in ('resolved','hold'), 'honest resolution'); text(row['reason'])
        if row['disposition'] == 'hold': unresolved.append(row['findingId'])
    need(type(review['limits']) is list and review['limits'], 'affected QA limits')
    for value in review['limits']: text(value)
    return dict(**result,unresolvedOriginalFindings=unresolved,verdict='AFFECTED_QA_PASS' if review['qa']['verdict']=='SOURCE_QA_PASS' and not result['heldTargets'] and not unresolved and not review['qa']['agentFixableHolds'] else 'AFFECTED_QA_HOLD')
