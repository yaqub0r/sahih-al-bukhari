# Translation-only workflow

Use the maintained [standalone private workflow](https://github.com/yaqub0r/book-repository-template/blob/main/docs/translation/standalone-private.md)
for authorized translation changes and the [cumulative release bridge](#accepted-standalone-deliveries)
for private projection and public delivery. Start with the
[complete collection handover](../collection-handover.md) for the issued
baseline and maintenance process. The approved method uses GPT-6.2 Sol at medium reasoning
for the operator and independent workers. Retain the exact frozen Arabic and
canonical occurrence inventory. Compare the draft independently with the Arabic
and with qualified English and Urdu witnesses. Reuse qualified witness artifacts
when their edition, coverage and source alignment fit the new scope. Each new
scope still gets fresh independent checks and targeted changed-row verification.
Preserve narration chains in the English prose and keep working evidence private.

The following draft, witness and receipt commands document the earlier
adopter-native preparation path used for The Two Eids and Witr. Keep those
releases and their evidence under the contracts that issued them.

## Draft and review

1. Read the complete source division against the frozen inventory. Align the
   English with every source occurrence in order, including headings, repeated
   reports, comments and fragments. Preserve exact accepted English where the
   scope registry pins it. Record the supplied file as an imported draft and
   retain its bytes privately. For Two Eids, the 69 draft rows complement the
   five accepted source occurrences and keep their original order. Each JSON
   input is an array of objects with only `sourceUnitId` and `english`.
2. Send the aligned Arabic and English to a fresh fidelity reviewer before
   sending references to other reviewers. Assess exact meanings, speakers and
   transmission roles, quoted material, recurring names, translations of
   headings or short fragments and each invocation. Confirm visible anomalies
   against the source, including possible modern apparatus. Preserve source
   Arabic and the exact source forms of honorifics and invocations in English
   wherever the source records them.
3. Use independent reviews with the qualified English and at least one
   non-English witness. Use as few sections as can be reviewed reliably.
   Preserve witness rights and keep comparison text private. Record each
   witness edition, translator and source in its private qualification record.
   Check report alignment by content because printed labels can differ.
   Use additional witnesses to resolve specific differences where warranted.
   Arabic governs each wording decision.
4. Use compact verdicts with complete checked occurrence IDs and located
   findings. Resolve every finding. Change only the English of marked
   occurrences. Preserve historical accepted input bytes. For a material
   finding in previously accepted English, record the reason for revision and
   apply the same independent verification. A fresh reviewer verifies the
   precise corrected passages. Hold actionable defects and
   disclose genuine unresolved interpretations on the corresponding record.
   Record the rationale for each disposition without copying reference prose
   into the release.

## Private records and commands

Store each exact input packet and result under ignored `.runtime/`. The producer
binds inputs and outputs by SHA-256 and checks the proof against a successful
tool result in the completed initial turn of the actual spawned host session.
Use a distinct output path for each independent review. Preserve retries
separately. Reference and review materials stay private.

Use the following command with paths to immutable private inputs. Pass
`--ordinals START END` to the packet command if the review needs a smaller
range. For the reference pass, add `--language en --reference WITNESS.json
--qualification QUALIFICATION.json` or the appropriate language code and files.
The scoped registry pins the qualified witness and qualification JSON content.
The producer requires the witness alignment to cover all requested occurrences.

```console
python scripts/prepare_bukhari_translation_v1.py --release bukhari-through-two-eids-working-5 --authority AUTHORITY.json --draft ALIGNED.json --reuse ACCEPTED.json --out PACKET.json packet
```

A worker returns one JSON object with `checkedUnitIds` in packet order and
`findings`, an array of objects with globally distinct `id` and nonempty
`sourceUnitId`, `locator` and `summary`. For each accepted pass, store the receipt
`{sessionId, input, output, hostProof}`. The three artifact bindings are
`{path, sha256}`. The worker checks the input hash and writes its own verdict and
proof. The proof records `threadId`, `inputPath`, `inputSha256`, `outputPath`,
and `outputSha256`. In the successful host tool result, print a JSON line with
`threadId`, `report` and `reportSha256` for the verdict and `receipt` and
`receiptSha256` for the proof. Print both absolute paths.

The private review bundle has the following fields.

- `version` is `1`.
- `origin` contains `kind` (`imported` for this release), `artifact` (the original
  draft binding), `alignment` (the aligned rows binding), `reuse` (the accepted
  rows binding), and the actual `alignmentSessionId`.
- `reviews` contains the accepted Arabic and reference review receipts in
  execution order. The producer checks complete coverage per language.
- `resolutions` contains `{findingId, state, note}` for each finding. States are
  `corrected`, `dismissed`, and `uncertain`. Uncertainty notes become public,
  so describe the text and avoid quoting the witness or identifying the session.
- `correction` is null if no edits are needed. Otherwise it contains
  `{sessionId, input, output}`. The input packet contains `units` (pre-edit rows
  for flagged occurrences in source order) and `findings` (all earlier findings
  on those occurrences in receipt order). Its output contains only edits tied
  to `corrected` dispositions, in source order.
- `verification` contains the independent review receipts for the corrected
  occurrences. Use the same Arabic packet format with final English on those
  rows. Usually there are no remaining findings. Give any genuine remaining
  uncertainty a new finding ID and an explicit `uncertain` disposition.
- If the verifier finds an actionable defect, give it a new finding ID and a
  `corrected` disposition. Add `retry` with `correction` and `verification`
  receipts carrying host proof. The retry correction packet contains the
  previously corrected text for the affected occurrences and the verifier's
  actionable findings. Verify only the retry's changes in a fresh Arabic pass.
  The first verification continues to bind the other corrected passages.

Use `proposal --review REVIEW.json` in place of `packet` to prepare the final
private projection. The producer checks the frozen authority and source order,
exact predecessor content, review coverage, findings, targeted revisions and
frozen Arabic formula strings. The distribution compiler validates the closed
schema and generates the canonical five-file archive.

## Sabiqah distribution

The contract ID is `sahih-al-bukhari-translation-distribution-1`.
Its record schema lives in
[translation-record.schema.json](../../contracts/distribution-translation-v1/translation-record.schema.json).
The [complete-collection proposal](../decisions/bukhari-complete-collection-working-8.md)
covers all 100 source divisions and 12,059 occurrences, including 7,129
occurrences carrying a printed report label. It preserves the earlier
through-Eclipses records, including their bilingual text, source identifiers
and review state, and retains record-level uncertainty summaries. Earlier
graph-rich releases remain available under their own manifests.

Use [distribution workflow](../distribution-workflow.md) for archive and
publication controls. Private preparation defaults to pending rights. To admit
a public proposal, independently review the exact proposal and private evidence
hashes, record the real scope-specific rights and approval, and enable the
contract through normal reviewed publication configuration. Keep the existing
protected validation, owner environment approval and immutable release controls.
The private producer never enables publication.

## Measure before reuse in the template

Record each relevant session once with its actual work phase and whether the
session is initial, retry or mixed. Run `scripts/translation_usage_v1.py`
over the observed host snapshot and a private JSON ledger
`{"version":1,"sessions":[{"sessionId":"...","phase":"...","attempt":"..."}]}`.
Use separate phases for drafting, Arabic review, each reference review
(`reference_review:en`, for example), targeted correction, correction
verification, engineering, testing, coordination and packaging. Use `mixed`
if a session cannot be split from evidence. Missing observations remain
visible. The report groups measured tokens by non-overlapping phase and reports
retry usage as a separate view. Translation includes creation of English prose
and targeted corrections. Accuracy reviews remain identifiable in overhead.

Compare measured Two Eids results with the prior attempt before transferring
the workflow to the parent template. Record actual completed scope and any
coverage gaps with the totals.


## Accepted standalone deliveries

A standalone scope may register several contiguous new divisions under the
same cumulative translation contract. Set `fromDivision` and `throughDivision`
to the whole-division bounds and pin the accepted standalone manifest for each
new division in `standaloneManifestSha256`. Pin the reviewed template commit in
`standaloneTemplateRevision`. The compiler checks the predecessor
digest and its exact boundary, the frozen source through the final division, and
the admitted public proposal digest.

Use `scripts/prepare_bukhari_standalone_release_v1.py` to prepare a private
proposal. Pass `--template` to the clean canonical template checkout, `--release` to
the registered release ID, and `--authority`, `--inputs`, `--out` and `--evidence` to
private runtime files. The command reconstructs the producer's current sealed
delivery and validates it against the registered manifest and frozen Arabic.
The version-1 inputs list the ordered `books` as `{division, run, alignment}`.
Each alignment groups `{unitId, occurrences, uncertaintyTargets}`. Each occurrence
binds its canonical `sourceUnitId` to the exclusive `englishEnd` UTF-8 byte offset
within the accepted unit. The first segment starts at zero. Every English byte
is covered once. The projection removes only the repeated printed report label
and outer whitespace. Targets bind accepted notes in their original order to
specific occurrences in the corresponding unit.

When a separate source review of already accepted wording establishes additional
uncertainty without prose edits, `--supplemental-review` accepts its private
execution receipt. The receipt binds the exact baseline manifest, checked
Arabic and English, private lead hashes, and a completed independent worker
turn. Actionable findings hold that review. Before public admission, independently
verify the exact proposal and review evidence, including any grouped boundaries
that need scholarly judgment. Preparation leaves rights pending. Use the normal
protected publication process for the reviewed successor.

A standalone package may need targeted correction to preserve the source's
invocations and honorifics in the cumulative contract. The bridge checks their
count and sequence. It accepts an exact source-attested attached wāw at a word
boundary and requires the imperfect yāʾ when the source attests it. When a
frozen candidate span is ordinary prose or part of a translated quotation, an
independent Arabic reviewer can qualify that exact span with a source-grounded
rationale. Use `--formula-source-review` with a host-bound receipt whose input
binds the release, exact flagged rows, and frozen offsets. The source review
report lists all checked unit IDs and exclusions by zero-based span index.
This preserves the frozen authority and the English that conveys those spans.

For a remaining mismatch, run private preparation with
`--formula-packet` to write only the affected source and accepted English rows.
Check each finding against its source context before editing. Collect independent
host-bound correction and Arabic verification receipts as above. Verification
includes the final wording and the affected occurrences' existing reader notes.
Use `--formula-correction` with a private object containing `version: 1`,
`correction` and `verification` to bind both receipts. The bridge applies
corrections only to the exact flagged rows and leaves sealed packages and their
reader notes unchanged. The private admission evidence binds the correction
receipt digest.
