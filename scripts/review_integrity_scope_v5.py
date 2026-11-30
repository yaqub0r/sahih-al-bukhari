"""Reuse fully authenticated upstream captures inside one sealed operation.

Only validate() calls reached while traversing an upstream DAG are memoized.
Direct/top-level capture validation and every semantic qualifier still execute.
Every reuse rechecks the entire raw-file/prefix seal; no persisted cache exists.
"""
import copy
import sys
from pathlib import Path
from scripts import review_integrity_scope_v4 as previous
b,h=previous.b,previous.h

class IntegrityScope(previous.IntegrityScope):
 def __init__(self,*args,**kwargs):
  super().__init__(*args,**kwargs)
  self.dag_depth=0;self.host_originals={};self.host_wrappers={};self.host_memo={}
  self.host_calls={'h3':0,'h6':0};self.full_host_validations={'h3':0,'h6':0}
 def _poison(self):
  self.scope.invalid=True;self.scope.memo.clear();self.host_memo.clear()
 def _restore_hosts(self):
  errors=[]
  for name,original in self.host_originals.items():
   try:self.engines[name].validate=original
   except BaseException as error:errors.append(error)
  if errors:raise BaseExceptionGroup('Failed host validator restorations',errors)
 def __enter__(self):
  b.need(all(not getattr(module.validate,'_upstream_integrity_scope',False)for module in self.engines.values()),'overlapping upstream host scope')
  super().__enter__()
  try:
   self.scope._file(Path(__file__),fixed=True,scan=False);self.scope.seal()
   for name,module in self.engines.items():
    self.host_originals[name]=module.validate
    def wrapped(policy,path,_name=name):return self.validate_host(_name,policy,path)
    wrapped._upstream_integrity_scope=True;self.host_wrappers[name]=wrapped
   for name,module in self.engines.items():module.validate=self.host_wrappers[name]
   return self
  except BaseException:
   failure=sys.exc_info();self._poison()
   try:self._restore_hosts()
   finally:super().__exit__(*failure)
   raise
 def _owned_hosts(self):
  self.scope._check()
  b.need(self.active and all(module.validate is self.host_wrappers[name]for name,module in self.engines.items()),'owned upstream host validators required')
  b.need(all(module.validate_dag is self.wrappers[name]for name,module in self.engines.items()),'owned DAG validators required')
  b.need(not self.scope.outputs,'read-only integrity scope cannot register outputs')
 def validate_dag(self,name,policy,roots,forbidden):
  try:
   self._owned_hosts();self.dag_depth+=1
   try:return super().validate_dag(name,policy,roots,forbidden)
   finally:self.dag_depth-=1
  except BaseException:
   self._poison();raise
 def validate_host(self,name,policy,path):
  try:
   self._owned_hosts()
   actual=(str(policy.root),str(policy.sessions_root),h.encoded(policy.coordinator_method))
   b.need(actual[:2]==self.storage and actual[2]==self.actual_methods[name],'exact actual upstream host policy')
   # Direct calls remain fresh, including current capture validation and all
   # explicit host qualification performed outside an upstream DAG traversal.
   normalized=str(policy.path(str(path)));ref=policy.ref(normalized)
   self.scope._ref(ref);self.scope.seal()
   if self.dag_depth==0:
    result=self.host_originals[name](policy,normalized)
    self._owned_hosts();self.scope.seal()
    return result
   self.host_calls[name]+=1
   key=b.sha(b.encoded(dict(kind='upstream-host-v5',validator=name,validatorCode=self.pins[name],actualPolicy=list(actual),sidecar=ref)).encode('utf8'))
   if key in self.host_memo:return copy.deepcopy(self.host_memo[key])
   self.full_host_validations[name]+=1
   result=self.host_originals[name](policy,normalized)
   self._owned_hosts();self.scope._value(result);self.scope.seal()
   self.host_memo[key]=copy.deepcopy(result)
   return copy.deepcopy(result)
  except BaseException:
   self._poison();raise
 def __exit__(self,exc_type,exc,tb):
  try:
   b.need(self.active and all(module.validate is self.host_wrappers[name]for name,module in self.engines.items()),'owned upstream host validators required at exit')
   b.need(self.dag_depth==0,'unclosed upstream traversal')
  finally:
   try:self._restore_hosts()
   finally:
    self.host_memo.clear();super().__exit__(exc_type,exc,tb)
  return False
