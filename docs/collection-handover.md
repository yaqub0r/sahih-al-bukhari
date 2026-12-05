# Complete collection handover

The English translation and its first complete delivery to the Sabiqah
development site were verified on December 4, 2026.
The published collection covers 100 divisions and 12,059 bilingual source
occurrences, including 7,129 with printed report labels and 1,180 reader notes.
Repeated printed labels retain distinct stable IDs. The 1,802 accepted
through-Eclipses records were retained. The text is based on the pinned, cleaned
OpenITI JK000110 transcription. See the
[source decision](translation/bukhari-source-decision.md) for the provenance,
rights boundary and scope of the text-based audit.

## Verified baseline

| Item | Evidence |
| --- | --- |
| Producer | [Merged publication PR #76](https://github.com/yaqub0r/sahih-al-bukhari/pull/76) and [complete collection release decision](decisions/bukhari-complete-collection-working-8.md) |
| Distribution | [Immutable complete-collection archive](https://github.com/yaqub0r/sahih-al-bukhari/releases/tag/public-working-38fa035bee6f28fed345f56fc8b6deb32cec6ac2) |
| Archive SHA-256 | `798c9871d8d0a4eb874951eb31863ab1a4b0ee95b4fb051720838ff80ffce648` |
| Consumer | [Sabiqah PR #181](https://github.com/yaqub0r/sabiqah/pull/181) at `9140653ffcf537436356e852a4eb5ca37c8b1e44` and [successful deployment](https://github.com/yaqub0r/sabiqah/actions/runs/47355770104) |
| Development reader | [Sahih al-Bukhari on Sabiqah](https://dev.sabiqah.org/works/sahih-al-bukhari/) |
| Completion tracking | [Closed collection issue #12](https://github.com/yaqub0r/sahih-al-bukhari/issues/12) |

This is a reproducible baseline for maintenance. Verify the current archive and
consumer pin before acting. Earlier releases and their original profiles remain
available under their own manifests. Preserve the private source, evidence,
witnesses and host receipts in authorized storage. A new checkout can inspect
the public baseline. For private evidence-bound maintenance, reconcile the
collection completion checkpoint on the established host and locate the original
artifacts and host receipts in approved private storage. Reuse applicable
recorded authorization and request only access or authority still missing.

## Handle a reported defect

1. Open or reuse a focused issue. Identify the release, exact source occurrence
   ID, observed problem, and expected reading or behavior. Use the division and
   published label as locators. Labels can repeat. Keep restricted source
   material, witness quotations and private evidence out of public issues.
2. Reconcile the report with the pinned Arabic and accepted English. Check
   whether the problem is in wording, source alignment, projection or the
   consumer. Use the
   [maintained translation-only workflow](translation/translation-only-v1.md)
   for the affected work. Keep independent Arabic fidelity, English and Urdu
   checks for new translation work, and obtain fresh verification of row or
   note changes. The exact Arabic inventory governs. Preserve unrelated
   accepted rows, notes and historical attempts.
3. Check the public projection early. During complete-collection preparation,
   the formula gate produced 32 leads across 31 rows. Eleven were matcher
   cases. Independent source review found five ordinary spans in four records
   whose wording was preserved. The other 16 records received verified English
   corrections. Use source-grounded review before inserting an invocation.
   Follow the [bridge's formula procedure](translation/translation-only-v1.md#accepted-standalone-deliveries)
   for bound source review, correction and verification.
4. The current cumulative bridge extends whole-division coverage and requires
   exact preservation of the predecessor's published bilingual records. Its
   formula correction path applies to newly projected rows. To correct a row
   already published in the full collection, first qualify a narrowly reviewed
   successor path that preserves predecessor validation and accepts only the
   authorized changes. Then prepare a private successor through the
   [distribution workflow](distribution-workflow.md). Preserve release bytes
   and predecessor linkage, and obtain exact-proposal review, applicable rights
   and scoped owner authorization through the protected publication process.
5. After publication, download and hash the new archive, pin it through
   Sabiqah's normal reviewed workflow, and verify the hosted reader. Check
   scope and order, affected records and notes, and narrow and wide layouts.
   Use the [incident response](incident-response.md) and
   [rollback guidance](rollback-guidance.md) for an authorized rollback.

For initial workflow design and lessons that apply to another book, use the
template's [translation lifecycle guide](https://github.com/yaqub0r/book-repository-template/blob/main/docs/translation/lifecycle-guide.md).
