"""Validate independent Arabic adjudication without applying English changes."""
import hashlib
from scripts.reference_comparison_v1 import closed,need,text


def validate(review, findings, source, candidate, *, input_sha256):
    closed(review,'version kind inputSha256 decisions verdict limits')
    need(type(review['version']) is int and review['version']==1
         and review['kind']=='private-reference-adjudication-v1','adjudication version')
    need(review['inputSha256']==input_sha256,'exact adjudication input')
    expected=[f['id']for f in findings]
    need(len(expected)==len(set(expected)),'unique scoped findings')
    need(type(review['decisions'])is list and [d['findingId']for d in review['decisions']]==expected,'all findings accounted in order')
    s={u['id']:u for u in source['units']};e={u['id']:u for u in candidate['units']}
    holds=[];patches={};human=[]
    for finding,decision in zip(findings,review['decisions']):
        closed(decision,'findingId disposition reason sourceAnchors patches publicSummary')
        need(decision['disposition']in ['retain-candidate','correct-candidate','human-only','hold'],'adjudication disposition')
        text(decision['reason']);need(type(decision['sourceAnchors'])is list and decision['sourceAnchors'],'Arabic basis required')
        for a in decision['sourceAnchors']:
            closed(a,'unitId start end arabic')
            need(a['unitId']in s,'source anchor scope')
            arabic=s[a['unitId']]['arabic']
            need(type(a['start'])is int and type(a['end'])is int and 0<=a['start']<a['end']<=len(arabic)
                 and a['arabic']==arabic[a['start']:a['end']],'literal Arabic adjudication anchor')
        need(type(decision['patches'])is list,'explicit patch list')
        if decision['disposition']=='correct-candidate':
            need(decision['patches'],'correction must be concrete')
            for p in decision['patches']:
                closed(p,'unitId oldEnglishSha256 newEnglish reason')
                need(p['unitId']==finding['unitId']and p['unitId']in e,'affected unit only')
                old=e[p['unitId']]['english'];need(p['oldEnglishSha256']==hashlib.sha256(old.encode('utf8')).hexdigest(),'old English binding')
                text(p['newEnglish']);text(p['reason']);need(p['newEnglish']!=old,'nonempty actual change')
                if p['unitId']in patches:need(patches[p['unitId']]==p,'conflicting corrections')
                patches[p['unitId']]=p
        else:need(decision['patches']==[],'no implicit correction')
        if decision['disposition']=='human-only':
            text(decision['publicSummary']);human.append(decision['findingId'])
        else:need(decision['publicSummary']is None,'public summary only for genuine human-only issue')
        if decision['disposition']=='hold':holds.append(decision['findingId'])
    need(review['verdict']in ['adjudicated','hold'],'honest verdict')
    need(review['verdict']!='adjudicated'or not holds,'held finding cannot be cleared')
    need(type(review['limits'])is list and review['limits'],'adjudication limits')
    for v in review['limits']:text(v)
    return dict(adjudicatedFindings=len(expected),heldFindingIds=holds,proposedPatches=list(patches.values()),
                humanOnlyFindingIds=human,candidateChanged=False,publicationAuthorized=False)
