# Reusing historical dependency checks within one operation

The independently reviewed `review_integrity_scope_v2.py` extends the
[original integrity scope](friday-integrity-scope-v1.md) to the historical H6
validator as well as the current H3 validator. A current host can depend on
several historical hosts with the same plan. Their separate nested traversals
otherwise repeat even when the outer current traversal is cached.

The two validators retain separate cache keys containing the actual validator,
its exact code hash, storage roots, coordinator method and complete root inputs.
A current H3 result never substitutes for an H6 result: H6 still rejects duplicate
references under its original rules. Historical evidence retains its actual old
method. Both original validators run on a cache miss, and all raw evidence and
selected live-log prefixes are rehashed on every use. Host derivation and semantic
judgments remain uncached. Any failure invalidates the whole operation.

Installation and restoration cover both validators, including partial installation
failures. No frozen host or original capture is edited. A stopped incomplete
capture remains incomplete; a successor capture uses a new directory and the
same unchanged completed worker report. This optimization does not authorize a
semantic retry, relax an exposure cap, or bypass final qualification or publication.

The caller records actual per-validator calls and full validations. Synthetic
review established equivalent results and fewer repeated historical traversals;
actual elapsed-time claims require measurements from the operation being reported.
