"""Authenticate bounded revision evidence without rebinding historical core stages."""
import copy
from pathlib import Path
from scripts import translation_workflow as w
from scripts import translation_revision_v1 as revision
from scripts import reference_comparison_indexed_v1 as indexed
from scripts import review_capture_compat_v2 as capture

ROOT = Path(__file__).resolve().parents[1]
h, j = capture.h, capture.j
POLICIES = ('AGENTS.md', 'docs/translation/quality-workflow.md',
            'docs/translation/bukhari-adoption.md', 'docs/translation/bukhari-source-decision.md',
            'docs/decisions/friday-workflow-repair-and-reference-v1.md',
            'docs/decisions/friday-bounded-english-revision-v1.md')


def load(policy, ref):
    return h.parse(policy.readref(ref, private=True))


def qualify_base(policy, directory, expected_submission):
    run = policy.path(str(Path(directory) / 'submission.json'), private=True).parent
    config = w.read(run / 'workflow-config.json')
    profile = w.load_profile(ROOT / config['profile'])
    packet = w.read(run / 'packet.json')
    inventory = w.inventory(ROOT / config['source'], profile)
    h.need(packet['units'] == inventory['units'] and packet['exclusions'] == inventory['exclusions']
           and packet['context'] == [], 'exact full Friday source/context/exclusions')
    previous = w.completed(run, packet, profile)
    candidate = load(policy, expected_submission)
    h.need(policy.ref(run / 'submission.json', private=True) == expected_submission,
           'exact historical base submission path/hash')
    h.need(candidate == w.submit(run, packet, profile, w.read(run / 'claims-submit.json')),
           'historical core must requalify unchanged')
    coverage = w.read(ROOT / config['coverage'])
    h.need(config['coverage'] in profile['policyFiles'] and
           coverage['sourceSha256'] == packet['sourceSha256'] and
           coverage['ledgerSha256'] == profile['nameLedger']['sha256'], 'base occurrence qualification binding')
    expected = {(n['nameId'], n['unitId'], n['start'], n['end']) for n in coverage['alignmentMentions']}
    actual = {(n['nameId'], n['unitId'], n['start'], n['end']) for n in candidate['names']}
    h.need(actual == expected and len(actual) == len(candidate['names']), 'complete historical name inventory')
    sessions = [w.read(run / (stage + '.json'))['host']['sessionId'] for stage in w.stages(profile)]
    h.need(len(sessions) == len(set(sessions)), 'distinct original core actors')
    return dict(candidateReference=expected_submission, candidate=candidate, packet=packet, profile=profile, previous=previous,
                source=policy.ref(ROOT / config['source'], private=True),
                ledger=policy.ref(ROOT / profile['nameLedger']['path'], private=True),
                gold=policy.ref(ROOT / config['coverage'], private=True), sessionIds=sessions)


def validate_proposal(policy, proposal_ref, base):
    proposal = load(policy, proposal_ref)
    h.closed(proposal, ('baseSubmission', 'patches', 'content'))
    h.need(proposal['baseSubmission'] == base['candidateReference'] and load(policy, proposal['baseSubmission']) == base['candidate'], 'proposal base differs')
    patches = load(policy, proposal['patches'])
    expected = revision.propose(base['candidate'], patches)
    h.need(expected == proposal['content'], 'proposal is not the exact bounded revision')
    units = [{k: u[k] for k in ('id','english','formulaTargets')} for u in expected['units']]
    w.translated_units(units, base['packet'])
    # Invoke only the established mechanical span/rendering validator. This is
    # data for validation, never a fabricated names/adjudication stage receipt.
    w.validate_output('names', {'checkedUnitIds':[u['id'] for u in units], 'names':expected['names']},
                      base['packet'], base['profile'], {'adjudication': {'units': units}})
    return proposal


def stage_records(policy, input_ref):
    inp = load(policy, input_ref)
    required = {'version','kind','stage','proposal','source','ledger','gold','adjudicationValidation',
                'ownedUnitIds','contextUnitIds','policies','validator','sender'}
    h.need(set(inp) == required | ({'stageEvidence'} if inp.get('stage') == 'audit' else set()), 'closed revision stage input')
    h.need(type(inp['version']) is int and inp['version'] == 1 and inp['kind'] == 'private-bounded-english-revision-stage-input-v1', 'revision input identity')
    h.need(inp['policies'] == [j.ref(ROOT / path) for path in POLICIES], 'exact mandatory revision policy bindings')
    stage = inp['stage']; h.need(stage in revision.CHECKS, 'known revision stage')
    proposal = load(policy, inp['proposal']); content = proposal['content']
    base = load(policy, proposal['baseSubmission']); source = load(policy, inp['source'])
    gold = load(policy, inp['gold']); ledger = load(policy, inp['ledger'])
    old = {u['id']:u for u in base['units']}; new = {u['id']:u for u in content['units']}
    sb = {u['id']:u for u in source['units']}
    h.need(inp['ownedUnitIds'] == content['changedUnitIds'], 'exact changed unit ownership')
    ids = set(inp['ownedUnitIds']); stack = [c for uid in ids for c in sb[uid]['contextIds']]
    while stack:
        uid = stack.pop(); h.need(uid in sb, 'governing source context unavailable')
        if uid not in ids: ids.add(uid); stack.extend(sb[uid]['contextIds'])
    expected_context = [u['id'] for u in source['units'] if u['id'] in ids and u['id'] not in inp['ownedUnitIds']]
    h.need(inp['contextUnitIds'] == expected_context, 'complete exact governing context')
    records = [dict(kind='revision-metadata',input=input_ref,stage=stage,checks=revision.CHECKS[stage],
                    changedUnitIds=content['changedUnitIds'],patches=load(policy,proposal['patches']),
                    retainedUnresolved=content['unresolved'])]
    names_seen = []
    for u in source['units']:
        uid = u['id']
        if uid not in ids: continue
        names = [n for n in content['names'] if n['unitId'] == uid]; names_seen += names
        records.append(dict(kind='revision-unit',owned=uid in content['changedUnitIds'],source=u,
            wordSpans=indexed.word_spans(u['arabic']),oldEnglish=old[uid]['english'],proposed=new[uid],names=names,
            baseNames=[n for n in base['names'] if n['unitId'] == uid],
            goldAlignmentMentions=[n for n in gold['alignmentMentions'] if n['unitId'] == uid],
            goldMentions=[n for n in gold['mentions'] if n['unitId'] == uid]))
    needed = {n['nameId'] for n in names_seen}
    records.extend(dict(kind='registered-identity',identity=n) for n in ledger['identities'] if n['id'] in needed)
    if stage == 'audit':
        adjudication = load(policy, load(policy, inp['adjudicationValidation'])['review'])
        decisions = [d for d in adjudication['decisions'] if any(a['unitId'] in inp['ownedUnitIds'] for a in d['sourceAnchors'])]
        h.need([patch for d in decisions for patch in d['patches']] == load(policy, proposal['patches']), 'exact adjudicated revision finding accounting')
        records.extend(dict(kind='adjudicated-revision-finding', decision=d) for d in decisions)
        h.closed(inp['stageEvidence'], ('review','names'))
        for name in ('review','names'):
            spec = inp['stageEvidence'][name]
            records.append(dict(kind='prior-independent-revision-stage',stage=name,review=load(policy,spec['review'])))
    return records


def unpack_records(records):
    result = []; by_id = {}; counts = {}
    fields = ('names','baseNames','goldAlignmentMentions','goldMentions')
    for row in records:
        if row.get('kind') == 'revision-unit-occurrences':
            h.closed(row, ('kind','unitId','category','rows'))
            uid, key = row['unitId'], row['category']
            h.need(uid in by_id and key in fields and type(row['rows']) is list, 'exact occurrence array transport')
            by_id[uid][key].extend(copy.deepcopy(row['rows'])); counts[uid,key] = counts.get((uid,key),0) + 1
        elif row.get('kind') == 'revision-unit':
            uid = row['source']['id']; h.need(uid not in by_id and not set(fields) & set(row), 'unique split unit record')
            v = copy.deepcopy(row); v.update({k:[] for k in fields}); by_id[uid] = v; result.append(v)
        else: result.append(copy.deepcopy(row))
    h.need(all(counts.get((uid,key),0) for uid in by_id for key in fields), 'missing occurrence category')
    return result


def qualify_stage(policy, spec, *, stage, proposal_ref, base, excluded_sessions):
    h.closed(spec, ('job','host','exposure','review'))
    for ref in spec.values(): policy.readref(ref, private=True)
    job = load(policy,spec['job']); inp = load(policy,job['input'])
    validate_proposal(policy,proposal_ref,base)
    expected_records = stage_records(policy,job['input'])
    instructions = policy.readref(job['instructions'], private=True).decode('utf8').replace('\r\n','\n')
    for reference in inp['policies']:
        text = policy.readref(reference).decode('utf8').replace('\r\n','\n')
        h.need(instructions.count(text) == 1, 'mandatory full policy missing or duplicated in actual instructions')
    for key in ('source','ledger','gold'):
        h.need(inp[key] == base[key], 'unchanged revision ' + key + ' binding')
    h.need(set(base['sessionIds']) <= set(excluded_sessions), 'original core actor exclusions omitted')
    h.need(inp['validator'] == j.ref(revision.__file__), 'revision validator code drift')
    h.need(inp['stage'] == stage and inp['proposal'] == proposal_ref, 'stage/proposal binding')
    actual = capture.validate_exposure(policy, spec['host']['path'], spec['job']['path'],
                                      spec['job']['sha256'], Path(spec['job']['path']).with_name('task.txt'))
    h.need(actual == load(policy,spec['exposure']), 'actual exposure receipt drift')
    host = h.validate(policy,spec['host']['path'])
    h.need(host['role'] == 'translation-revision-'+stage and host['input'] == job['input'], 'actual stage role/input')
    h.need(host['sessionId'] not in set(excluded_sessions), 'revision actor reused')
    h.need(len(host['outputs']) == 1 and {k:host['outputs'][0][k] for k in ('path','sha256','bytes')} == spec['review'], 'exact actual output')
    exported = load(policy,job['export'])
    records = []
    for ref in exported['views']:
        value = load(policy,ref); h.closed(value,('kind','records'))
        h.need(value['kind'] == 'grouped-evidence' and type(value['records']) is list, 'exact stage view shape')
        records.extend(value['records'])
    h.need(unpack_records(records) == expected_records, 'source/context/name/formula exposure omitted or altered')
    proposal = load(policy,proposal_ref); review = load(policy,spec['review'])
    result = revision.validate_review(review,proposal['content'],stage=stage,input_sha256=job['input']['sha256'])
    h.need(review['verdict'] == 'REVISION_PASS' and not review['findings'] and not result['heldChecks'], 'new revision finding/hold must be resolved')
    return dict(version=1,kind='private-qualified-revision-stage-v1',stage=stage,input=job['input'],
                proposal=proposal_ref,review=spec['review'],host=spec['host'],exposure=spec['exposure'],
                sessionId=host['sessionId'],rootSessionId=host['coordinator']['sessionId'],
                method=host['observedMethod'],checkedUnitIds=result['checkedUnitIds'],limits=review['limits'])


CURRENT_LIMITS = (
    'Text-only transcript; no scan verification.',
    'Friday Prayer source division only; not complete collection.',
    'Three English units receive new independent revision checks; the other 105 retain their original qualified core evidence.',
    'Private online English comparison is supplementary; it does not establish narrator identity or full chain accuracy.',
    'The full current independent bilingual ordered-isnad companion remains mandatory before public release.',
    'Source spellings, literal formulas and all retained human-only disclosures remain unchanged.',
    'Human scholarly review remains unreviewed. Textual chains do not certify historical contact.',
    'Original project English and structure use CC BY 4.0 under owner authorization. Accepted disclosed source/editorial/database risks remain; no commercial OpenITI grant or legal clearance is asserted.',
)


def render_revision(content, base):
    """Render admitted data directly; never construct fictitious old stage rows."""
    import html
    esc = html.escape
    profile = base['profile']
    rows = ['<!doctype html><html lang="en"><meta charset="utf-8"><title>Friday working revision</title>',
            '<style>.pair{display:grid;grid-template-columns:1fr 1fr;gap:2rem}@media(max-width:600px){.pair{display:block}}</style>',
            '<body><h1>Working translation — human review: unreviewed</h1>',
            '<p>Bounded English revision with original unchanged core evidence retained.</p>',
            '<p>Source: '+esc(profile['source']['edition']+' · '+profile['source']['attribution'])+'</p>']
    for limit in CURRENT_LIMITS: rows.append('<p>Limitation: '+esc(limit)+'</p>')
    for u in content['units']:
        rows.append('<section><h2>'+esc(u['id']+' · '+u['location'])+'</h2><div class="pair"><p>'+esc(u['english'])+'</p><p lang="ar" dir="rtl">'+esc(u['arabic'])+'</p></div></section>')
    for finding in content['unresolved']: rows.append('<p>'+esc(finding['unitId']+': '+finding['publicSummary'])+'</p>')
    rows.append('<p>Unresolved finding IDs: '+esc(', '.join(content['unresolvedFindingIds']) or 'none')+'</p></body></html>')
    return '\n'.join(rows)


def qualify_final(policy, input_ref):
    from scripts import reference_admission_v1 as references
    inp = load(policy,input_ref)
    h.closed(inp, ('version','kind','baseRun','baseSubmission','proposal','referenceInput','stages','presentation','validator','referenceValidator'))
    h.need(type(inp['version']) is int and inp['version'] == 1 and inp['kind'] == 'private-english-revision-admission-input-v1', 'revision admission identity')
    h.need(inp['validator'] == j.ref(__file__) and inp['referenceValidator'] == j.ref(references.__file__), 'frozen revision and reference admission code')
    base = qualify_base(policy,inp['baseRun'],inp['baseSubmission'])
    proposal = validate_proposal(policy,inp['proposal'],base)
    reference = references.qualify(policy,inp['referenceInput'],base)
    h.need(reference['proposedPatches'] == load(policy,proposal['patches']), 'all and only independently adjudicated corrections')
    h.closed(inp['stages'], ('review','names','audit'))
    excluded = set(base['sessionIds']) | set(reference['sessionIds']); stages = {}
    allowed_adjudications = {item['spec']['review']['sha256'] for item in reference['adjudications']}
    for stage in ('review','names','audit'):
        spec = inp['stages'][stage]; job = load(policy,spec['job']); stage_input = load(policy,job['input'])
        validation = load(policy,stage_input['adjudicationValidation'])
        h.need(validation['review']['sha256'] in allowed_adjudications and validation['proposedPatches'] == reference['proposedPatches'], 'actual adjudication revision provenance')
        if stage == 'audit': h.need(stage_input['stageEvidence'] == {key:inp['stages'][key] for key in ('review','names')}, 'final audit saw these exact independent stages')
        proof = qualify_stage(policy,spec,stage=stage,proposal_ref=inp['proposal'],base=base,excluded_sessions=excluded)
        excluded.add(proof['sessionId']); stages[stage] = proof
    presentation = render_revision(proposal['content'],base).encode('utf8')
    h.need(policy.readref(inp['presentation'],private=True) == presentation, 'current complete bilingual revision render')
    content = proposal['content']; changed = content['changedUnitIds']; inherited = [u['id'] for u in content['units'] if u['id'] not in changed]
    candidate = dict(version=1,kind='private-admitted-english-revision-v1',admissionInput=input_ref,
        workId=base['candidate']['workId'],issue=base['candidate']['issue'],sourceSha256=base['source']['sha256'],
        source=base['candidate']['source'],limitations=list(CURRENT_LIMITS),inheritedProfileLimitations=base['candidate']['limitations'],
        baseSubmission=inp['baseSubmission'],units=content['units'],names=content['names'],unresolved=content['unresolved'],
        unresolvedFindingIds=content['unresolvedFindingIds'],comparisonPerformed=True,
        comparisonInput=inp['referenceInput'],revisedUnitIds=changed,inheritedUnitIds=inherited,
        status='agent_complete',humanReview='unreviewed',remainingAgentUnits=0,presentationSha256=inp['presentation']['sha256'])
    proof = dict(version=1,kind='private-qualified-english-revision-v1',input=input_ref,
        baseSubmission=inp['baseSubmission'],proposal=inp['proposal'],referenceValidator=inp['referenceValidator'],source=base['source'],ledger=base['ledger'],gold=base['gold'],
        reference=reference,stages=stages,inheritedUnitIds=inherited,revisedUnitIds=changed,
        sessionIds=sorted(excluded),humanReview='unreviewed',bilingualIsnadAuditComplete=False,publicationAuthorized=False)
    return candidate, proof
