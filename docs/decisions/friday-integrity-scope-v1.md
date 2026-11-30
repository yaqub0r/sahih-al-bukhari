# Reusing unchanged integrity checks within one operation

Current composite evidence binds many historical host captures. Reconstructing
that entire dependency graph repeatedly within one capture or qualification
operation is mechanical duplication. It does not add another semantic review.

`review_integrity_scope_v1.py` is an optional, separately reviewed process-local
scope around the frozen current host's dependency-graph validator. It reuses the
existing frozen B10 qualification sealer and adds raw dependency recognition for
the current typed host roles. It never edits a worker task, changes a captured
method, caches a semantic judgment, or replaces top-level host derivation.

The first check authenticates the complete dependency graph using the original
validators. Successful results alone may be reused under the exact trusted
policy and root inputs. Every use rehashes all sealed raw dependencies and code,
including completed worker logs, tasks, launches, jobs, snapshots and the exact
selected prefix of each live coordinator log. New forbidden paths are checked
against the complete actually visited dependency closure on every call. Results
are copied; changed data, policy, code, authority prefix or any failure invalidates
the entire scope. Appends beyond a bound live prefix do not alter that evidence.

The scope has one process/thread owner, rejects nested installation and restores
the exact original validator on exit. It creates no persisted authority: a saved
cache result, metrics file or previous process cannot authorize a later result.
Capture drivers record the helper hash and actual calls/full validations so the
optimization is visible. Final semantic qualification and publication gates stay
mandatory. All previous evidence and failed attempts remain immutable.
