"""Consolidate redundant full seals without caching semantic or host judgments."""
import copy
import sys
from pathlib import Path
from scripts import review_integrity_scope_v2 as previous
b,h=previous.b,previous.h

class IntegrityScope(previous.IntegrityScope):
 def __enter__(self):
  super().__enter__()
  try:
   self.scope._file(Path(__file__),fixed=True,scan=False)
   self.scope.seal()
   return self
  except BaseException:
   self.scope.invalid=True;self.scope.memo.clear()
   super().__exit__(*sys.exc_info())
   raise
 def _key(self,name,arguments):
  # Preserve the frozen sealer's full raw-state and authority-prefix key.
  return b.sha(b.encoded(dict(function='consolidated-exact-host-dag-'+name,
   arguments=self.scope._normal(arguments),policy=self.scope.policy_key,
   verifiedRawState={p:(r['sha256'],r['bytes'])for p,r in self.scope.files.items()if p not in self.scope.outputs},
   authorityPrefixes=[(p,n,v)for(p,n),v in sorted(self.scope.prefixes.items())])).encode('utf8'))
 def validate_dag(self,name,policy,roots,forbidden):
  try:
   self.scope._check()
   b.need(not self.scope.outputs,'read-only integrity scope cannot register outputs')
   b.need(self.active and name in self.engines and all(module.validate_dag is self.wrappers[key]for key,module in self.engines.items()),'active owned validator installation')
   actual=(str(policy.root),str(policy.sessions_root),h.encoded(policy.coordinator_method))
   b.need(actual[:2]==self.storage and actual[2]==self.actual_methods[name],'exact actual validator policy')
   normalized=[str(policy.path(str(path)))for path in roots]
   for path in normalized:self.scope._ref(policy.ref(path))
   banned={str(policy.path(str(path),existing=False))for path in forbidden}
   arguments=dict(policy=self.sealing_policy,validator=name,validatorCode=self.pins[name],actualPolicy=list(actual),roots=normalized)
   self.scope._value({k:v for k,v in arguments.items()if k!='policy'})
   self.calls[name]+=1
   # One complete check follows all dependency collection and precedes every
   # cache return or uncached call. No intervening evidence read is omitted.
   self.scope.seal()
   key=self._key(name,arguments)
   if key in self.scope.memo:
    closure=copy.deepcopy(self.scope.memo[key])
   else:
    self.full_validations[name]+=1
    closure=self.originals[name](policy,normalized,[])
    b.need(not self.scope.outputs,'read-only integrity scope cannot register outputs')
    self.scope._value(closure)
    self.scope.seal()
    # Nested validation may have discovered additional raw dependencies.
    key=self._key(name,arguments)
    self.scope.memo[key]=copy.deepcopy(closure)
   b.need(not banned.intersection(closure),'downstream/self reference in upstream DAG')
   return copy.deepcopy(closure)
  except BaseException:
   self.scope.invalid=True;self.scope.memo.clear();raise
