# Sahih al-Bukhari

A complete-work project for an independently authored English translation of
صحيح البخاري. The Arabic working base is the pinned, cleaned OpenITI JK000110
transcription. The edition is based on the text transcription without scan verification.

## Reuse

The medieval Arabic text of *Sahih al-Bukhari* is in the public domain.
The digital Arabic text comes from [OpenITI](https://github.com/OpenITI/0275AH/blob/44e1c36738a2bf5c14dafa232a6ae1891e6171cd/data/0256Bukhari/0256Bukhari.Sahih/0256Bukhari.Sahih.JK000110-ara1.completed).
The Sahih al-Bukhari project's English translation is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

[Edition rights and provenance](docs/reuse.md)

## Current status

The complete working release covers all 100 source divisions and is available
in the [Sabiqah development reader](https://dev.sabiqah.org/works/sahih-al-bukhari/).
See the [complete collection handover](docs/collection-handover.md) for the exact
archive, verified delivery, and maintenance procedure. [GitHub releases](https://github.com/yaqub0r/sahih-al-bukhari/releases)
retains each immutable edition. Review status is available in each record's
data and details. Private drafts and review evidence stay in the private workflow.

## Translation policy

Use [the translation-only workflow](docs/translation/translation-only-v1.md)
for authorized translation changes, from the maintained standalone translation
and independent Arabic, English and Urdu reviews through a scoped successor.
Preserve headings, narration chains, comments and repetitions. The
[source decision](docs/translation/bukhari-source-decision.md) governs exact
Arabic and rights. Existing graph-rich releases remain available under their
original contracts.

Commercial use is the owner's intended use, with explicitly accepted residual
rights uncertainty; it is not a representation that OpenITI granted commercial
permission. The source decision distinguishes medieval text from modern editorial
contributions and corpus/database rights. Our original English and project-authored structure/notes are licensed under
[CC BY 4.0](LICENSE-CONTENT.md), permitting commercial reuse under its terms.
This does not relicense third-party source contributions or repository software.
See [Reusing the published edition](docs/reuse.md) for the per-material rights
boundary and attribution guidance.
The scoped distribution decision preserves accepted source risks and attribution;
v1 metadata contracts remain unchanged.

## Local verification

Python 3.11+ and the standard library suffice:

```console
python scripts/validate_repository.py
python -m unittest discover -s tests -v
```

The original template is [book-repository-template](https://github.com/yaqub0r/book-repository-template).


## Prepare a book distribution

See [the release workflow](docs/distribution-workflow.md) for deterministic
private preparation, independent review, scoped approval and protected exact-commit
publication. See [review guidance](docs/review-guidance.md) for record metadata.
