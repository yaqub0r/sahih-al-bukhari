"""Authenticate complete private reference comparison and Arabic adjudication.

Component reuse never changes an original overall HOLD or historical core claim.
"""
import copy
import hashlib
from pathlib import Path
from scripts import review_capture_compat_v1 as capture
from scripts import reference_comparison_v1 as comparison
from scripts import reference_comparison_indexed_v1 as indexed
from scripts import reference_adjudication_v1 as adjudication
h, j = capture.h, capture.j
ROOT = Path(__file__).resolve().parents[1]
POLICIES = ('AGENTS.md','docs/translation/quality-workflow.md','docs/translation/bukhari-adoption.md',
 'docs/translation/bukhari-source-decision.md','docs/decisions/private-english-comparison-risk-acceptance.md',
 'docs/decisions/friday-workflow-repair-and-reference-v1.md')

def load(policy, ref): return h.parse(policy.readref(ref, private=True))

def context_ids(source, owned):
    by = {u['id']:u for u in source['units']}; ids = set(owned); h.need(ids <= set(by), 'owned source scope')
    pending = [v for uid in ids for v in by[uid]['contextIds']]
    while pending:
        uid = pending.pop(); h.need(uid in by, 'missing governing context')
        if uid not in ids: ids.add(uid); pending.extend(by[uid]['contextIds'])
    return [u['id'] for u in source['units'] if u['id'] in ids]

def authenticate(policy, spec, role, base, reference_ref, registry_ref, excluded):
    h.closed(spec, ('job','host','exposure','review'))
    for ref in spec.values(): policy.readref(ref, private=True)
    job = load(policy,spec['job']); inp = load(policy,job['input'])
    h.need(inp['source'] == base['source'] and inp['candidate'] == base['candidateReference'], 'unchanged Arabic-first comparison source/candidate')
    h.need(inp['reference'] == reference_ref and inp['registry'] == registry_ref, 'exact reference identity')
    paths = POLICIES + (('docs/decisions/bukhari-friday-working-3.md',) if role == 'reference-adjudication' else ())
    h.need(inp['policies'] == [j.ref(ROOT / p) for p in paths], 'mandatory comparison policy pins')
    instructions = policy.readref(job['instructions'], private=True).decode('utf8').replace('\r\n','\n')
    for ref in inp['policies']:
        policy_text = policy.readref(ref).decode('utf8').replace('\r\n','\n')
        h.need(instructions.count(policy_text) == 1, 'mandatory complete comparison policy exposure')
    actual = capture.validate_exposure(policy,spec['host']['path'],spec['job']['path'],spec['job']['sha256'],Path(spec['job']['path']).with_name('task.txt'))
    h.need(actual == load(policy,spec['exposure']), 'actual comparison exposure drift')
    host = h.validate(policy,spec['host']['path'])
    h.need(host['role'] == role and host['input'] == job['input'] and host['sessionId'] not in excluded, 'independent exact comparison stage')
    h.need(len(host['outputs']) == 1 and {k:host['outputs'][0][k] for k in ('path','sha256','bytes')} == spec['review'], 'actual comparison output')
    export = load(policy,job['export']); records = []
    for ref in export['views']:
        value = load(policy,ref)
        if value.get('kind') == 'grouped-evidence':
            h.closed(value, ('kind','records')); records.extend(value['records'])
        else: records.append(value)
    return job,inp,host,records

def check_units(rows, source, candidate, ids, *, indexed_rows=False, legacy=False, owned=None):
    sb = {u['id']:u for u in source['units']}; tb = {u['id']:u for u in candidate['units']}
    h.need([r['source']['id'] for r in rows] == ids, 'all exact source/context records in source order')
    for row in rows:
        uid = row['source']['id']; h.need(row['source'] == sb[uid] and row['english'] == tb[uid]['english'] and row['formulaTargets'] == tb[uid]['formulaTargets'], 'source/English/formula exposure drift')
        if not legacy: h.need(row['wordSpans'] == indexed.word_spans(sb[uid]['arabic']), 'word offset exposure drift')
        if owned is not None: h.need(row['owned'] is (uid in owned), 'exact ownership exposure')
        if 'englishSha256' in row: h.need(row['englishSha256'] == hashlib.sha256(tb[uid]['english'].encode()).hexdigest(), 'old English digest')

def qualify(policy, bundle_ref, base):
    bundle = load(policy,bundle_ref)
    h.closed(bundle, ('version','kind','reference','registry','comparisons','component','adjudications'))
    h.need(bundle['version'] == 1 and bundle['kind'] == 'private-reference-completion-input-v1', 'reference bundle identity')
    reference = policy.readref(bundle['reference'],private=True).decode('utf8')
    registry = comparison.validate_registry(load(policy,bundle['registry']),bundle['reference']['path'],ROOT/'docs/decisions/private-english-comparison-risk-acceptance.md')
    source = load(policy,base['source']); candidate = base['candidate']; all_ids = [u['id'] for u in source['units']]
    excluded = set(base['sessionIds']); actors = []; compared = []; original_findings = {}; components = {}; qualifications = []
    h.need(type(bundle['comparisons']) is list and bundle['comparisons'], 'comparison stages required')
    stages = [(spec,None) for spec in bundle['comparisons']]
    h.closed(bundle['component'], ('spec','unitIds'))
    stages.append((bundle['component']['spec'],bundle['component']['unitIds']))
    for spec,component_ids in stages:
        job,inp,host,records = authenticate(policy,spec,'english-reference-comparison',base,bundle['reference'],bundle['registry'],excluded)
        excluded.add(host['sessionId']); actors.append(host['sessionId']); review = load(policy,spec['review'])
        full_ids = context_ids(source,inp['ownedUnitIds']); context = [uid for uid in full_ids if uid not in inp['ownedUnitIds']]
        h.need(inp['contextUnitIds'] == context, 'complete comparison context')
        metadata = [r for r in records if r['kind'] == 'comparison-metadata']; h.need(len(metadata) == 1, 'single comparison metadata')
        meta = metadata[0]; h.need(meta['input'] == job['input'] and meta['ownedUnitIds'] == inp['ownedUnitIds'] and len(meta['contextUnitIds']) == len(context) and set(meta['contextUnitIds']) == set(context) and meta['witness'] == registry and meta['referenceCodepoints'] == len(reference), 'comparison metadata exposure drift')
        legacy = component_ids is not None
        if legacy:
            h.need(review['kind'] == 'private-english-reference-comparison-v1' and review['verdict'] == 'hold', 'explicit original held component only')
            h.need(set(component_ids) <= set(inp['ownedUnitIds']) and len(component_ids) == len(set(component_ids)), 'unique complete component scope')
            rows = [r for rec in records if rec['kind'] == 'source-english-units' for r in rec['units']]
            allowed_kinds = {'comparison-metadata','source-english-units','reference-text'}
        else:
            h.need(inp['indexedAdapter'] == j.ref(indexed.__file__) and review['verdict'] == 'comparison-complete', 'completed indexed comparison')
            h.need(meta['referenceBlocks'] == indexed.reference_blocks(reference), 'reference blocks exact')
            rows = [r for r in records if r['kind'] == 'indexed-source-unit']; allowed_kinds = {'comparison-metadata','indexed-source-unit','reference-text'}
        h.need(all(r['kind'] in allowed_kinds for r in records), 'unrecognized comparison evidence')
        check_units(rows,source,candidate,full_ids,legacy=legacy,owned=inp['ownedUnitIds'])
        cursor = 0
        for r in [r for r in records if r['kind'] == 'reference-text']:
            h.need(r['start'] == cursor and r['end'] > cursor and r['text'] == reference[cursor:r['end']], 'complete exact reference read')
            cursor = r['end']
        h.need(cursor == len(reference), 'reference suffix omitted')
        ids = component_ids if legacy else inp['ownedUnitIds']
        scoped_source = {**source,'units':[u for u in source['units'] if u['id'] in ids]}
        scoped_candidate = {**candidate,'units':[u for u in candidate['units'] if u['id'] in ids]}
        if legacy:
            expanded = {**review,'sourceUnitIds':ids,'units':[u for u in review['units'] if u['unitId'] in ids],'findings':[f for f in review['findings'] if f['unitId'] in ids]}
            result = comparison.validate_review(expanded,scoped_source,scoped_candidate,reference,input_sha256=job['input']['sha256'],witness_id=registry['witnessId'])
            h.need(not any(c['status'] == 'unavailable' for u in expanded['units'] for c in u['clauses']), 'held incomplete component cannot reuse')
        else:
            expanded,result = indexed.validate(review,scoped_source,scoped_candidate,reference,input_sha256=job['input']['sha256'],witness_id=registry['witnessId'])
        sha = spec['review']['sha256']; h.need(sha not in components and not set(ids)&set(compared), 'single comparison ownership')
        compared.extend(ids); components[sha] = expanded
        for f in expanded['findings']: original_findings[sha,f['id']] = f
        qualifications.append(dict(spec=spec,unitIds=ids,originalOverallVerdict=review['verdict'],componentOnly=legacy,result=result))
    h.need(set(compared) == set(all_ids) and len(compared) == len(all_ids), 'whole Friday comparison coverage')
    accounted = set(); patches = {}; adjudicated = []
    for spec in bundle['adjudications']:
        job,inp,host,records = authenticate(policy,spec,'reference-adjudication',base,bundle['reference'],bundle['registry'],excluded)
        excluded.add(host['sessionId']); actors.append(host['sessionId']); review = load(policy,spec['review'])
        h.need(inp['adjudicationAdapter'] == j.ref(adjudication.__file__), 'adjudication validator drift')
        if 'comparisonExpanded' in inp:
            prior = load(policy,inp['comparisonExpanded']); matches = [key for key,value in components.items() if value == prior]
            h.need(len(matches) == 1, 'expanded comparison must requalify exactly'); sha = matches[0]
            findings = prior['findings']; origins = [(sha,f['id']) for f in findings]; component_shas = [sha]
        else:
            findings = load(policy,inp['findings']); mapping = load(policy,inp['findingOrigins'])
            h.closed(mapping, ('findings','reviews')); refs = {r['id']:r['review'] for r in mapping['reviews']}
            h.need(len(refs) == len(mapping['reviews']) and all(key == ref['sha256'] and key in components for key,ref in refs.items()), 'authentic comparison origin registry')
            for ref in refs.values(): policy.readref(ref,private=True)
            h.need([r['findingId'] for r in mapping['findings']] == [f['id'] for f in findings], 'ordered complete origin mapping')
            origins = [(r['reviewId'],r['originalFindingId']) for r in mapping['findings']]; component_shas = list(refs)
            h.need({key[0] for key in origins} == set(refs), 'finding origins must equal exposed comparison registry')
            for f,key in zip(findings,origins): h.need(key in original_findings and {**f,'id':key[1]} == original_findings[key], 'finding namespace changed semantics')
        h.need(not set(origins)&accounted and len(origins) == len(set(origins)), 'finding adjudicated exactly once'); accounted.update(origins)
        ids = context_ids(source,list(dict.fromkeys(uid for sha in component_shas for uid in components[sha]['sourceUnitIds'])))
        h.need(inp['ownedUnitIds'] == ids, 'complete adjudication source and context')
        h.need(all(r['kind'] in {'adjudication-metadata','finding-data','arabic-english-unit','actual-reference-location'} for r in records), 'closed adjudication evidence record types')
        meta = [r for r in records if r['kind'] == 'adjudication-metadata']; h.need(len(meta) == 1 and meta[0]['input'] == job['input'] and meta[0]['ownedUnitIds'] == ids, 'adjudication metadata')
        if 'orderedFindingIds' in meta[0]: h.need(meta[0]['orderedFindingIds'] == [f['id'] for f in findings], 'exact ordered finding metadata')
        exposed_findings = meta[0].get('findings',[r['finding'] for r in records if r['kind'] == 'finding-data'])
        h.need(exposed_findings == findings, 'all original findings actually exposed')
        rows = [r for r in records if r['kind'] == 'arabic-english-unit']; check_units(rows,source,candidate,ids)
        spans = sorted({(cl['referenceStart'],cl['referenceEnd']) for sha in component_shas for u in components[sha]['units'] for cl in u['clauses'] if cl['referenceStart'] is not None})
        excerpts = [r for r in records if r['kind'] == 'actual-reference-location']
        h.need(excerpts == [dict(kind='actual-reference-location',start=a,end=z,text=reference[a:z]) for a,z in spans], 'complete comparison reference excerpts')
        scoped_source = {**source,'units':[u for u in source['units'] if u['id'] in ids]}; scoped_candidate = {**candidate,'units':[u for u in candidate['units'] if u['id'] in ids]}
        result = adjudication.validate(review,findings,scoped_source,scoped_candidate,input_sha256=job['input']['sha256'])
        h.need(review['verdict'] == 'adjudicated' and not result['heldFindingIds'] and not result['humanOnlyFindingIds'], 'unresolved new comparison findings need separate resolution')
        for patch in result['proposedPatches']:
            uid=patch['unitId']; h.need(uid not in patches or patches[uid] == patch, 'conflicting independently adjudicated edits'); patches[uid]=patch
        adjudicated.append(dict(spec=spec,result=result))
    h.need(accounted == set(original_findings), 'every original comparison finding accounted')
    return dict(version=1,kind='private-qualified-reference-completion-v1',input=bundle_ref,source=base['source'],baseSubmission=base['candidateReference'],reference=bundle['reference'],registry=bundle['registry'],comparedUnitIds=all_ids,findings=len(accounted),comparisons=qualifications,adjudications=adjudicated,proposedPatches=[patches[uid] for uid in all_ids if uid in patches],sessionIds=actors,humanReview='unreviewed',publicationAuthorized=False)
