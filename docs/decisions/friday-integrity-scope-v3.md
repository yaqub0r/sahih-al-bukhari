# Consolidating redundant integrity seals

The independently reviewed `review_integrity_scope_v3.py` retains the
[v2 dual-validator isolation](friday-integrity-scope-v2.md) and its original
validators. Measurements of the actual Friday dependency inventory found 621
files plus live coordinator prefixes: approximately 1.09 GB per complete seal.
The v2 wrapper and inherited memo helper repeated that seal three times before
each cache lookup. Those adjacent full passes were redundant.

V3 collects the exact root and validator dependencies, then performs one complete
raw-file, code and live-prefix verification before every cache lookup. A cache
miss runs the original validator and performs another complete verification before
storing its result. The key is recalculated after nested dependency discovery and
includes the full sealed raw state, authority prefixes, actual validator and policy.
Each hit therefore performs one full seal; each miss performs two, excluding any
necessary nested calls. No semantic judgment or top-level host derivation is cached.

The scope is strictly read-only: registering outputs before or during uncached
validation fails closed. Actual method, storage, thread ownership, code identity,
forbidden dependencies, mutation detection, copied results and atomic restoration
retain their guards. Any failure poisons the entire scope. Frozen v1/v2 helpers,
host validators, old captures and incomplete attempts remain unchanged.

This removes repeated mechanical work, not accuracy checks. Exact production
elapsed-time improvements must be measured separately. The completed semantic
review is reused unchanged when a separately versioned host capture is necessary.
