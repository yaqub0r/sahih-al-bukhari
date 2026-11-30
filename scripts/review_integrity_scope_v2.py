"""One-operation unchanged DAG reuse, isolated by actual H3/H6 validator and policy.

The reviewed v1 sealer is unchanged. No semantic judgment or top-level host
capture derivation is cached. Every result remains bound to sealed raw evidence.
"""
import copy
from pathlib import Path
from scripts.review_integrity_scope_v1 import RawScope,b,h,current

class IntegrityScope:
 def __init__(self,policy,*,expected_refs,purpose):
  self.policy=policy;self.storage=(str(policy.root),str(policy.sessions_root))
  self.actual_methods={'h3':h.encoded(policy.coordinator_method),'h6':h.encoded({'provider':'openai','model':'gpt-6.1-sol','reasoning':'low'})}
  self.sealing_policy=b.host.Policy(policy.root,policy.sessions_root,dict(policy.coordinator_method))
  self.scope=RawScope(self.sealing_policy,purpose=purpose,expected_refs=expected_refs)
  self.engines={'h3':h,'h6':b.host};self.originals={};self.wrappers={};self.pins={}
  self.calls={'h3':0,'h6':0};self.full_validations={'h3':0,'h6':0};self.active=False
 def __enter__(self):
  b.need(not self.active and all(not getattr(module.validate_dag,'_integrity_scope',False)for module in self.engines.values()),'overlapping integrity scope')
  self.scope.__enter__()
  try:
   from scripts import review_integrity_scope_v1 as v1
   for path in (__file__,v1.__file__,h.__file__,b.host.__file__,current.__file__,current.j.__file__,h.workflow.__file__):self.scope._file(Path(path),fixed=True,scan=False)
   self.scope.seal()
   for name,module in self.engines.items():
    self.originals[name]=module.validate_dag;self.pins[name]=current.j.ref(module.__file__)
    def wrapped(policy,roots,forbidden,_name=name):return self.validate_dag(_name,policy,roots,forbidden)
    wrapped._integrity_scope=True;self.wrappers[name]=wrapped
   for name,module in self.engines.items():
    module.validate_dag=self.wrappers[name]
   self.active=True;return self
  except BaseException:
   failure=__import__('sys').exc_info()
   try:self._restore()
   finally:
    self.scope.invalid=True;self.scope.memo.clear();self.scope.__exit__(*failure)
   raise
 def _restore(self):
  errors=[]
  for name,original in self.originals.items():
   try:self.engines[name].validate_dag=original
   except BaseException as error:errors.append(error)
  if errors:raise BaseExceptionGroup('Failed validator restorations',errors)
 def validate_dag(self,name,policy,roots,forbidden):
  try:
   b.need(self.active and name in self.engines and all(module.validate_dag is self.wrappers[key]for key,module in self.engines.items()),'active owned validator installation')
   actual=(str(policy.root),str(policy.sessions_root),h.encoded(policy.coordinator_method))
   b.need(actual[:2]==self.storage and actual[2]==self.actual_methods[name],'exact actual validator policy')
   self.scope.seal();normalized=[str(policy.path(str(path)))for path in roots]
   for path in normalized:self.scope._ref(policy.ref(path))
   banned={str(policy.path(str(path),existing=False))for path in forbidden};self.calls[name]+=1
   def check():
    self.full_validations[name]+=1
    return self.originals[name](policy,normalized,[])
   args=dict(policy=self.sealing_policy,validator=name,validatorCode=self.pins[name],actualPolicy=list(actual),roots=normalized)
   closure=self.scope.invoke('exact-host-dag-'+name,args,check)
   b.need(not banned.intersection(closure),'downstream/self reference in upstream DAG')
   return copy.deepcopy(closure)
  except BaseException:
   self.scope.invalid=True;self.scope.memo.clear();raise
 def __exit__(self,exc_type,exc,tb):
  try:
   b.need(all(module.validate_dag is self.wrappers[name]for name,module in self.engines.items()),'validator installation changed during scope')
  finally:
   try:self._restore()
   finally:
    self.active=False;self.scope.__exit__(exc_type,exc,tb)
  return False
