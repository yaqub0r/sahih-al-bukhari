"""One-operation reuse of authenticated unchanged H3 dependency closures.

No persistent verdict is authority. Every hit rehashes all exact raw dependencies
and selected live authority prefixes. Semantic review and top-level host derivation
are never cached. The original frozen host implementation is restored on exit.
"""
import copy
from pathlib import Path
from scripts import historical_friday_admission_v1 as historical
from scripts import review_capture_compat_v3 as current
b=historical.engine()
h=current.h

class RawScope(b.QualificationBatch):
 def _value(self,value):
  # B10 understands historical roles. Add the current typed roles only for raw
  # dependency collection; original host.validate remains their authority.
  if type(value)is dict and set(value)==set(h.TOP) and value.get('role')in h.ROLES:
   for key in ('input','launch','task'):self._ref(value[key])
   self._ref(value['workerLog'],authority=True,scan=False)
   c=value['coordinator']['log'];self._ref(c['snapshot'],scan=False)
   b.need(type(c['prefixBytes'])is int and c['prefixBytes']>0 and c['prefixBytes']==c['snapshot']['bytes'] and c['sha256']==c['snapshot']['sha256'],'exact selected authority prefix')
   path=str(self._path(c['authorityPath'],authority=True));key=(path,c['prefixBytes'])
   b.need(key not in self.prefixes or self.prefixes[key]==c['sha256'],'consistent authority prefix')
   self.prefixes[key]=c['sha256']
   if value['taskTransport'].get('job')is not None:self._ref(value['taskTransport']['job'])
   for row in value['outputs']:self._ref({key:row[key]for key in ('path','sha256','bytes')})
   return
  return super()._value(value)

class IntegrityScope:
 def __init__(self,policy,*,expected_refs,purpose):
  self.policy=policy
  self.policy_key=(str(policy.root),str(policy.sessions_root),h.encoded(policy.coordinator_method))
  self.historical_policy=b.host.Policy(policy.root,policy.sessions_root,dict(policy.coordinator_method))
  self.scope=RawScope(self.historical_policy,purpose=purpose,expected_refs=expected_refs)
  self.original=None;self.calls=0;self.full_validations=0;self.active=False
 def __enter__(self):
  b.need(not self.active and not getattr(h.validate_dag,'_integrity_scope',False),'scope already active or nested')
  self.scope.__enter__()
  try:
   for module in (__file__,h.__file__,current.__file__,current.j.__file__,h.workflow.__file__):self.scope._file(Path(module),fixed=True,scan=False)
   self.scope.seal();self.original=h.validate_dag
   b.need(not getattr(self.original,'_integrity_scope',False),'nested integrity scopes prohibited')
   def wrapped(policy,roots,forbidden):return self.validate_dag(policy,roots,forbidden)
   wrapped._integrity_scope=True;h.validate_dag=wrapped;self.wrapper=wrapped;self.active=True
   return self
  except BaseException:
   self.scope.__exit__(*__import__('sys').exc_info());raise
 def validate_dag(self,policy,roots,forbidden):
  try:
   b.need(self.active and h.validate_dag is self.wrapper,'active owned integrity scope')
   b.need((str(policy.root),str(policy.sessions_root),h.encoded(policy.coordinator_method))==self.policy_key,'trusted validation policy changed')
   self.scope.seal();normalized=[str(policy.path(str(path)))for path in roots]
   for path in normalized:self.scope._ref(policy.ref(path))
   banned={str(policy.path(str(path),existing=False))for path in forbidden}
   self.calls+=1
   def check():
    self.full_validations+=1
    return self.original(policy,normalized,[])
   # Forbidden paths are tested after every complete validated closure, including
   # cache hits. They do not change validity of the underlying raw DAG itself.
   closure=self.scope.invoke('review-host-v3-complete-dag',dict(policy=self.historical_policy,roots=normalized),check)
   b.need(not banned.intersection(closure),'downstream/self reference in upstream DAG')
   return copy.deepcopy(closure)
  except BaseException:
   self.scope.invalid=True;self.scope.memo.clear();raise
 def __exit__(self,exc_type,exc,tb):
  try:
   b.need(h.validate_dag is self.wrapper,'validation implementation changed during scope')
  finally:
   h.validate_dag=self.original
   self.active=False
   self.scope.__exit__(exc_type,exc,tb)
  return False
