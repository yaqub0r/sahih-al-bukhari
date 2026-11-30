"""Pure allowlisted Friday records and explicit public-safe audit limitations."""
import copy
import re
from scripts import hadith_structure_v2 as structure
from scripts.hadith_structure import require as need
from scripts import release_distribution as distribution

FIELDS={
 'segment':'start end kind'.split(),
 'node':'id kind start end nameId status note'.split(),
 'edge':'id from to start end mode note'.split(),
 'path':'id kind nodeIds edgeIds status note'.split(),
 'report':'id start end pathIds status note'.split(),
 'reciprocal':'id edgeIds note'.split(),
}

def select(row,kind):
 return {key:copy.deepcopy(row[key])for key in FIELDS[kind]}

def public_limits(values):
 need(type(values)is list and values and all(type(v)is str and v.strip()for v in values),'complete audit limitations')
 distribution.safe_payload(values)
 forbidden=re.compile(r'(?i)(\.runtime|[a-z]:[\\/]|file://|/(?:users|home|root)/|[0-9a-f]{64}|BEGIN-BOUNDED)')
 need(all(not forbidden.search(value)for value in values),'private audit limitation requires explicit independently reviewed public wording; never silently omit it')
 return list(values)

def project(source,translation,graph,audit,ordinals,numbers):
 need([u['id']for u in source['units']]==[u['id']for u in translation['units']]==[u['id']for u in graph['units']],'ordered exact projection input')
 structure.validate_audit(graph,audit);records=[]
 for src,eng,unit in zip(source['units'],translation['units'],graph['units']):
  uid=src['id'];arabic=src['arabic'];uncertainties=[]
  for finding in translation['unresolved']:
   if finding['unitId']==uid:uncertainties.append(dict(reportId=None,category='translation',summary=finding['publicSummary']))
  for finding in audit['findings']:
   if finding['unitId']==uid and finding['status']=='human-only':uncertainties.append(dict(reportId=finding['reportId'],category='structure',summary=finding['detail']))
  nodes=[{**select(node,'node'),'arabic':None if node['start']is None else arabic[node['start']:node['end']]}for node in unit['nodes']]
  edges=[{**select(edge,'edge'),'arabicWording':None if edge['start']is None else arabic[edge['start']:edge['end']]}for edge in unit['edges']]
  isnad=dict(nodes=nodes,edges=edges,paths=[select(row,'path')for row in unit['paths']],reports=[select(row,'report')for row in unit['reports']],status=unit['status'],note=unit['note'])
  if unit.get('reciprocalCommunications'):isnad['reciprocalCommunications']=[select(row,'reciprocal')for row in unit['reciprocalCommunications']]
  records.append(dict(sourceUnitId=uid,sourceOrdinal=ordinals[uid],bookSection='source-division-017',printedHadithNumber=numbers.get(uid),kind=src['kind'],arabic=arabic,english=eng['english'],arabicSha256=unit['sha256'],humanReview='unreviewed',machineState='agent_complete',segments=[{**select(part,'segment'),'arabic':arabic[part['start']:part['end']]}for part in unit['segments']],isnad=isnad,uncertainties=uncertainties))
 return records
