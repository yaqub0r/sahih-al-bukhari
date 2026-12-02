# Collection continuation and completed-remainder release

This record preserves the original structured remainder plan. The
[current translation-only workflow](translation/translation-only-v1.md) governs
new scopes and cumulative successors. Its prose delivery preserves the chains
of transmission. The separate graph stages below apply to the historical plan.

The owner authorized translation of the entire remaining Sahih al-Bukhari
collection with the same independent English and separate ordered-isnad
workflow, autonomous routine delivery, and publication of the next working
release under CC BY 4.0 for original English/structure. All records stay human-
unreviewed. This extends the first-release-only scope; it does not authorize
release of private evidence, scans, restricted witnesses, third-party rights or
fabricated review. Preserve the source-risk rationale and per-scope source review.

## Delivered outcome and internal checkpoints

The next release is a cumulative completed-collection working release: exactly
12,059 retained source occurrences, comprising the existing 110 released units
and 11,949 further units. Existing first-release records and immutable assets
remain unchanged. Count occurrences by stable source-unit identity, not printed
hadith label, because labels repeat. The transcript contains 100 numbered source
divisions; this is not a claim that all editions use the same book enumeration.

Natural books and semantically reviewed chapter cohorts are internal checkpoints,
not permission gates or collection completion. Every cohort needs full source,
formula, proper-name and Arabic layout review; blind English; fresh independent
Arabic critique, resolution, adjudication, names and final audit; separate isnad
extraction and independent final English/structure audit; authentic host captures;
and validated source/translation/graph binding. Real attempts remain private
until the final reviewed public projection. Complete unaffected work around item-
specific holds and retain exact holding evidence. No regex inventory can certify
semantic coverage or modern-apparatus exclusion.

## Continued-context adapter

A whole natural book may use the unchanged v1 coordinator directly. Large books
can use `scripts/continued_context.py` after independent review of the adapter
and each actual cut. The adapter never relaxes the coordinator's context-closed
packet requirement. It adds validated previously completed context to that scope
and records which IDs are owned new work versus inherited context.

The private cut review is exactly `{version:1, verdict:"pass",
sourceCanonicalSha256, ownedUnitIds, additionalContextUnitIds, detail}`. The
source digest is canonical JSON (sorted keys/compact UTF-8). Owned IDs are one
contiguous occurrence range in exact authority order. Additional context captures
semantic dependencies beyond mechanical contextIds, such as an event narrative
or sura introduction. A fresh source-based reviewer must judge those dependencies;
a passing shape or chapter heading alone cannot approve a cut.

`plan` recursively closes governing contexts and requires inherited context to
precede new work. `bind_context` validates each earlier independent companion,
its source/English/isnad bindings and append-only name-ledger compatibility.
Inherited source units must equal the qualified current book authority exactly.
Conflicting revisions, missing companions, changed formula inventories or name
repurposing hold admission. Its source scope and private manifest are bound in
the production profile alongside this adapter and the actual cut review.

The fresh translator receives approved bilingual context as a frozen carry,
not as a new English witness or fresh translation assignment. It translates only
owned new units and returns inherited English/formula targets verbatim in the
closed v1 output. The critic/audit independently checks the new material in that
context. Call `validate_carried` on blind, adjudicated and submitted outputs and
on the final graph; inherited Arabic/English/formulas/structures must not drift.
A fresh extractor copies frozen inherited graphs exactly while extracting all
new occurrences and branching paths; its independent audit checks the complete
packet alignment. A valid v1 stage submission alone cannot bypass the adapter.

Each live claim lists the full context-closed packet; do not run overlapping
cohorts of the same book simultaneously. Close the earlier claim after verified
completion, then reuse context explicitly in the next claim. Completed collection
coverage counts only owned IDs. Cumulative projection deduplicates inherited IDs
by exact source/English/isnad identity, retains their original canonical revision,
and rejects conflicts rather than silently selecting a new rendition. A context
unit is never a second source occurrence or extra progress.

## Release and decision boundaries

Keep the first immutable release as predecessor. The successor must accept all
qualified source divisions with a deliberately versioned hadith public schema
and exact-source admission manifest; the first release's two-section enum and
first-110 preparer cannot be silently stretched to the whole work. Retain every
unnumbered heading/comment, repeated report, formula, narrator identity caveat,
branch, suspended/missing link and independently written uncertainty disclosure.
Carry CC BY 4.0 for original English and project-authored structure/notes, source
attribution/exclusions and accepted residual source risks. Never imply a commercial
grant from OpenITI or human scholarly approval.

Use the established protected read-only validation and authenticated owner
finalizer for the exact reviewed final-main archive, with normal environment
approval, successful CI, matching run/input/checksum receipt, live immutability
check and verified public downloads. Routine source qualification, corrections,
tests, PRs, merges and final publication within this scope are authorized. Escalate
only a substantive new rights fact, destructive change or material choice that
cannot be resolved within this instruction. Do not manufacture new approvals for
internal checkpoints. Do not silently publish a partial collection as completion.
