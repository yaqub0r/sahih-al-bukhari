"""Reuse immutable closed DAGs when unrelated evidence joins the same operation.

The inherited implementation fully seals every registered raw file and authority
prefix before a hit and after a miss, poisons on drift, and never registers
outputs. Adding unrelated immutable inputs therefore cannot change an already
validated closure. This key is operation-local, policy/validator/root-specific;
no semantic judgment or top-level host derivation is cached.
"""
import sys
from pathlib import Path
from scripts import review_integrity_scope_v3 as previous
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
  # Every previously registered byte/prefix remains immutable for this scope.
  # Do not invalidate an old closed DAG merely because a new root was enrolled.
  return b.sha(b.encoded(dict(function='immutable-operation-host-dag-v4-'+name,
   arguments=self.scope._normal(arguments),policy=self.scope.policy_key)).encode('utf8'))
