# Sahih al-Bukhari

A complete-work project for an independently authored English translation of
صحيح البخاري. The Arabic working base is the pinned, cleaned OpenITI JK000110
transcription. This is a text-only edition: it is not verified against scans.

## Current status

The current working release covers the collection through The Fear Prayer:
1,595 retained records and 906 numbered report occurrences, including ordered
Arabic isnads, branches, missing links and source uncertainties. See
[Releases](https://github.com/yaqub0r/sahih-al-bukhari/releases) for the latest
archive. Review status is available in each record's data and details.
Private drafts, execution captures and review evidence remain excluded.

## Translation policy

See [Bukhari adoption](docs/translation/bukhari-adoption.md),
[source decision](docs/translation/bukhari-source-decision.md), and the
[agent workflow](docs/translation/agent-workflow.md). Preserve every substantive
heading, chain, report and repetition. Translate directly from Arabic, then use
fresh independent critique, adjudication, name reconciliation and final audit.
English witnesses remain disabled in existing profiles. For new private
comparisons, follow the [owner decision on accepted permission uncertainty](docs/decisions/private-english-comparison-risk-acceptance.md):
when a reasonable check finds no applicable explicit restriction, proceed on
the recorded basis "permission unconfirmed; owner accepts risk." Source
reliability and accuracy requirements still apply.

Use the [bounded translation runner](docs/translation/operating-translation-runs.md)
by default for new scopes once the adopter and profile qualify it. Choose the
least demanding qualified method, with Sol for routine operation where approved.
Set operator and worker models and reasoning explicitly. Launch every stage in
a fresh context and resume in the same observed operator session after checking
accepted evidence. Escalate only for a specific requirement or observed failure,
using a method approved by the configured profile.
Use [qualified report batching](docs/translation/operating-translation-runs.md#qualify-report-batches)
for reviewed cohorts with complete governing context and measured stage headroom.

Commercial use is the owner's intended use, with explicitly accepted residual
rights uncertainty; it is not a representation that OpenITI granted commercial
permission. The source decision distinguishes medieval text from modern editorial
contributions and corpus/database rights. Our original English and project-authored structure/notes are licensed under
[CC BY 4.0](LICENSE-CONTENT.md), permitting commercial reuse under its terms.
This does not relicense third-party source contributions or repository software.
The scoped distribution decision preserves accepted source risks and attribution;
v1 metadata contracts remain unchanged.

## Local verification

Python 3.11+ and the standard library suffice:

```console
python scripts/validate_repository.py
python -m unittest discover -s tests -v
```

The original template is [book-repository-template](https://github.com/yaqub0r/book-repository-template).


Hadith records also require a [source-bound ordered isnad companion](docs/translation/hadith-structure.md).
It separates narration paths from matn while retaining exact Arabic transmission
wording, branches, missing links and uncertainty. Translation-only completion is
insufficient for an adopted hadith scope. Existing v1 metadata contracts are unchanged.

## Prepare a book distribution

See [the reusable release workflow](docs/distribution-workflow.md) for deterministic private preparation, review, explicit licensing and separately authorized manual publication. Publishing is disabled by default; existing v1 metadata contracts remain unchanged.

Bukhari: the current working release extends through The Fear Prayer. See
[GitHub releases](https://github.com/yaqub0r/sahih-al-bukhari/releases) for published
archives and [review guidance](docs/review-guidance.md) for record metadata.
