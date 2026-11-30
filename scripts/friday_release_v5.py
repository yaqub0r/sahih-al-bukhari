"""Current Friday projection from authenticated composite bilingual evidence.

This successor never fabricates an old submission, extraction host or companion.
Real text stays private until separately reviewed public registration/promotion.
"""
from pathlib import Path
from types import SimpleNamespace
from scripts import friday_bilingual_audit_v14 as audit_engine
from scripts import bukhari_friday_release_adapter_v1 as adapter
from scripts import prefix_release_v1 as prefix_engine
from scripts import collection_release as collection
from scripts import release_distribution as distribution
from scripts import hadith_occurrence_checks as occurrence
from scripts import hadith_structure_v2 as structure
from scripts import hadith_structure as legacy
ROOT=Path(__file__).resolve().parents[1]
need,closed=audit_engine.need,audit_engine.closed
j=audit_engine.j

from scripts import friday_public_projection_v1 as public_projection
from scripts.friday_public_projection_v1 import project, public_limits


def validate_companion(companion,expected,policy):
 closed(companion,'version kind humanReview contractSha256 artifacts lineage semanticActors auditDerivation limits'.split())
 need(companion==expected,'exact composite companion binding')
 need(type(companion['version'])is int and companion['version']==3 and companion['kind']=='private-composite-hadith-companion-v3' and companion['humanReview']=='unreviewed','explicit composite identity')
 for ref in companion['artifacts'].values():policy.readref(ref,private=True)
 need(companion['contractSha256']==structure.contract_hash(),'unchanged semantic structure contract')
 need(companion['auditDerivation']=='Mechanically derived standard audit from complete explicit independent closure judgments; original compact report and capture retained separately.','truthful derived audit')
 need(companion['lineage']['kind']=='independently-qualified-composite-lineage','no fictitious extraction actor')
 need(len(companion['semanticActors'])==len(set(companion['semanticActors'])),'unique actual semantic actors')
 return companion

def prepare(policy,request_ref,authority_path,inventory_path,output_directory):
 request=audit_engine.load(policy,request_ref)
 closed(request,'version kind foundation plan context partials closureInput closure'.split())
 need(type(request['version'])is int and request['version']==14 and request['kind']=='private-friday-execution-admission-request-v14','exact current audit request')
 proof=audit_engine.qualify_all(policy,request['foundation'],request['plan'],request['context'],request['partials'],request['closureInput'],request['closure'])
 data=audit_engine.data_for(policy,request['foundation']);f=data.foundation
 need(data.book['compiled']['units']==[],'empty historical supplement compatibility required')
 ep=audit_engine.load(policy,f['englishProof']);gp=audit_engine.load(policy,f['sourceProof'])
 occurrence.validate_bound(gp['source']['path'],f['graph']['path'],ep['gold']['path'],gp['ledger']['path'])
 out=j.private(output_directory);need(not out.exists(),'new private output directory required');out.mkdir()
 def save(name,value):
  p=out/name
  with p.open('xb')as handle:handle.write(j.encoded(value))
  return j.ref(p)
 proof_ref=save('bilingual-audit-proof.json',proof);audit_ref=save('derived-standard-audit.json',proof['audit'])
 render=out/'structure.txt'
 with render.open('x',encoding='utf8',newline='\n')as handle:handle.write(structure.render(data['source'],data['graph']))
 artifacts=dict(source=gp['source'],translation=f['englishCandidate'],graph=f['graph'],ledger=gp['ledger'],inventory=data.old_plan['wholeInput']['artifacts']['inventory'],gold=ep['gold'],englishAdmission=f['englishProof'],sourceComposite=f['sourceProof'],auditRequest=request_ref,auditProof=proof_ref,audit=audit_ref,render=j.ref(render))
 actors=sorted(set(ep['sessionIds'])|set(gp['sessionIds'])|set(proof['components']['sessionIds'])|{proof['closureSessionId']})
 companion=dict(version=3,kind='private-composite-hadith-companion-v3',humanReview='unreviewed',contractSha256=structure.contract_hash(),artifacts=artifacts,lineage=dict(kind='independently-qualified-composite-lineage',englishInput=f['englishInput'],sourceInput=f['sourceInput'],originalPlan=f['oldPlan'],currentPlan=request['plan'],historicalBilingualFoundation=data.successor['baseFoundation'],historicalBilingualPlan=data.successor['basePlan'],contextCompatibility=request['context'],actualClosure=request['closure']),semanticActors=actors,auditDerivation='Mechanically derived standard audit from complete explicit independent closure judgments; original compact report and capture retained separately.',limits=proof['audit']['limits'])
 validate_companion(companion,companion,policy);companion_ref=save('companion.json',companion)
 gate=adapter.load_policy();full=distribution.read(ROOT/adapter.FULL)
 need(legacy.file_hash(authority_path)==gate['authoritySha256'] and legacy.file_hash(inventory_path)==gate['inventorySha256'],'full authority/inventory raw pins')
 prefix,numbers=prefix_engine.derive_authority(legacy.read(authority_path),legacy.read(inventory_path),gate,full)
 previous=distribution.read(ROOT/adapter.PREVIOUS);need(distribution.digest(previous)==gate['previousProposalSha256'],'frozen predecessor proposal')
 ordinals={row['sourceUnitId']:row['sourceOrdinal']for row in full['sourceUnits']}
 new=project(data['source'],data['translation'],data['graph'],proof['audit'],ordinals,numbers)
 ids=[row['sourceUnitId']for row in new];need(ids==[row['sourceUnitId']for row in gate['sourceUnits'][1471:]],'exact complete Friday scope')
 records=collection.merge_owned(prefix,previous['records'],[dict(ownedUnitIds=ids,contextUnitIds=[],records=new)])
 need(records[:1471]==previous['records'] and len(records)==1579,'immutable predecessor and complete current prefix')
 proposal={**previous,'releaseId':gate['targetReleaseId'],'previousReleaseId':previous['releaseId'],'title':gate['title'],'scope':gate['scope'],'records':records}
 proposal['sourceAuthority']={**previous['sourceAuthority'],'limitations':['Text-only transcription; no scan verification.','Partial authority through source division 17 only; later divisions are excluded.','Source spellings and narrator ambiguities are retained or disclosed. Ordered textual chains do not certify historical contact.','All records remain human-unreviewed with no human scholarly approval.']+public_limits(proof['audit']['limits'])}
 proposal['rights']={**previous['rights'],'decisionId':gate['rightsDecisionId'],'arabicBasis':adapter.ARABIC_BASIS}
 config=distribution.read(ROOT/'release/distribution-friday-v1.config.json');schema,_=distribution.load_contract(ROOT,config)
 distribution.validate_proposal(proposal,config,schema,SimpleNamespace(validate_records=adapter.validate_candidate))
 proposal_ref=save('proposal.json',proposal)
 registration_ref=save('public-registration-candidate.json',dict(version=1,entries=[adapter.registration(proposal,gate)]))
 admission_ref=save('private-admission.json',dict(version=7,kind='private-current-Friday-release-admission-v7',request=request_ref,companion=companion_ref,proposal=proposal_ref,proposalSha256=distribution.digest(proposal),registration=registration_ref,authoritySha256=gate['authoritySha256'],inventorySha256=gate['inventorySha256'],recordCount=len(records),newRecordCount=len(new),independentSessions=len(actors),projectionValidators=dict(producer=j.ref(__file__),fields=j.ref(public_projection.__file__)),publicRegistrationPending=True,publicationPerformed=False))
 return dict(proposal=proposal_ref,companion=companion_ref,registration=registration_ref,admission=admission_ref)
