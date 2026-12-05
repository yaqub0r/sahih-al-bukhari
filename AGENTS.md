# Repository guidance

## Ownership and scope

This adopted repository owns the complete Sahih al-Bukhari English translation.
Start with the [complete collection handover](docs/collection-handover.md) for the
published baseline and maintenance procedure. Read
[the current translation-only workflow](docs/translation/translation-only-v1.md)
and the [source decision](docs/translation/bukhari-source-decision.md) before
source or translation changes. The original adoption and v1 stage contracts
remain authoritative for their historical evidence and profiles. User authorization: text-only audit and independent English
translation, intended commercial use, proportionate residual copyright risk
accepted. Continue routine steps autonomously. Do not require scans.

## Private/public boundary

Real Arabic authority, drafts, critique, host captures, name mentions, prompts,
receipts and candidates stay in ignored .runtime/ or approved private storage.
Public Git holds tooling, synthetic tests, policies and safe provenance. No real
text is to be placed in examples/synthetic or contracts/v1. Do not weaken the v1
metadata deny policy. A separate reviewed distribution contract is required before
publishing any book text. Never label risk acceptance as legal clearance.

## Delivery and verification

Work issue-first through focused PRs; run scripts/validate_repository.py and
python -m unittest discover -s tests -v. Require contracts-and-policy before normal
merge. Preserve exact source hashes, every substantive unit, repetitions, context,
formula occurrences, append-only attempts, independent fresh semantic workers and
host-written execution captures. Missing authentic metadata holds stage admission;
never synthesize it. Human review stays unreviewed on machine completion.

Use the user-selected canonical checkout. Do not create nested worktrees or
change execution environments for convenience. Reviewers must be independent of the draft, and a separate fresh reviewer
checks corrected passages. Independently review importer and adoption changes
before admitting a production scope.

## Pronunciation

صحيح البخاري: Ṣaḥīḥ al-Bukhārī; distinguish ḥ from ordinary h, kh from k, and
retain long ī and ā. الإسناد: al-isnād, chain of transmission.

## Translation-only successor workflow

For authorized translation changes, use [the maintained standalone workflow and Bukhari delivery path](docs/translation/translation-only-v1.md).
Use Sol 6.2 at medium reasoning for the operator and fresh independent workers.
Preserve source order, exact Arabic, headings, repetitions, printed labels,
uncertainty and the transmission wording in the English prose. Reuse existing
qualified witnesses where their edition and alignment cover the source, and run
fresh independent Arabic fidelity, English and Urdu comparisons for new work.
The separate narrator graph and fixed v1 stage roster belong to historical
profiles. Preserve their evidence and releases as issued.

## Review-status presentation

Treat human review as objective record metadata. Preserve the exact `humanReview`
field, review counts, reviewer evidence and validation rules. Keep that information
available in record details; do not repeat it in titles, badges on every record,
release summaries or routine completion messages. Mention it when the user asks,
the state changes, or a concrete decision depends on it. New titles describe the
book and scope. This presentation rule supersedes older instructions to label
working releases repeatedly; it does not change any review state or quality gate.

## Distribution preparation and publication

Read docs/distribution-workflow.md before preparing or changing release tooling. Keep unpublished real proposals and archives private; GitHub drafts and public PRs also cross the public boundary. Use closed adopter schemas and semantic admission, deterministic archive/closure validation, exact commit and review bindings. Never dispatch publishing, invent approval, enable publication or assert a license merely because a private candidate passes. Template fixtures remain synthetic-only and unpublishable.
The [first release candidate](docs/bukhari-release-candidate.md) records the
historical preparation path. Use the current workflow and release decision
for the applicable scope. Keep historical bound policies and private companions
immutable.

## Owner-authorized first public working release

The owner selected CC BY 4.0 for original English and structure, accepted the
disclosed source risks, and authorized publication of the first working release
clearly human-unreviewed. Read docs/decisions/bukhari-working-release-1.md and
LICENSE-CONTENT.md. The reviewed release/proposals allowlist and its bound
approval may be public; raw private authorities, stage evidence and later scopes
remain private. This scoped authorization supersedes earlier preparation-only
holds for that proposal. It never converts machine completion to human review,
licenses third-party rights, or authorizes subsequent unapproved releases.

## Owner-authorized complete collection release

The [complete collection decision](docs/decisions/bukhari-complete-collection-working-8.md)
records the approval for the issued CC BY 4.0 working release and its scope.
Preserve prior release bytes and stage evidence. A future successor requires
its own scoped authorization and the existing protected publication process.
