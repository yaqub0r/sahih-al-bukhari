# Translation-only workflow

The owner selected a bilingual translation and Sabiqah package for The Two Eids.
Use the frozen Arabic authority and the supplied English draft. Independent
Arabic fidelity review and multilingual comparison precede targeted correction.
Retain the existing releases and their evidence under the contracts that issued
them. The new contract carries transmission wording in the prose and omits the
separate narrator network.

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
The archive contains the ordered cumulative prefix through division 19, with
1,669 source occurrences and 946 occurrences carrying a printed report label.
Earlier records retain their exact bilingual text, source identifiers and review
state. Their record-level uncertainty summaries remain visible. Earlier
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
