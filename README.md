# Sahih al-Bukhari

A complete-work project for an independently authored English translation of
صحيح البخاري. The Arabic working base is the pinned, cleaned OpenITI JK000110
transcription. The edition is based on the text transcription without scan verification.

## Current status

Working releases cover cumulative source divisions. See
[GitHub releases](https://github.com/yaqub0r/sahih-al-bukhari/releases) for the
latest immutable archive and each release's exact coverage. Review status is
available in each record's data and details. Private drafts and review evidence
stay in the private workflow.

## Translation policy

Use [the translation-only workflow](docs/translation/translation-only-v1.md)
for remaining scopes, from the maintained standalone translation and
independent Arabic, English and Urdu reviews through the cumulative release.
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
