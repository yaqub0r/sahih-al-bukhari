# Sabiqah hadith viewing profile

The [book profile](../profiles/sabiqah-view-v1.json) selects the hadith view
and pins the Sabiqah-owned [format 1.0.0](https://github.com/yaqub0r/sabiqah/tree/80ef625b6fa50d25c6fa23596fa2e0b179e30878/docs/book-views/v1).
The issued graph and complete-collection archives retain their original
identities and five-member closure. Sabiqah tested both through consumer-side
projections. The book's first producer declaration belongs to a future edition.

Prepare the declaration and ordered section files under the pinned schemas.
Preserve the source unit IDs, original Arabic and English, repeated printed
numbers, uncertainties, review evidence and per-material attribution. For
historical graph inputs retain ordered transmission paths and source spans.
Bind the declaration to the scholarly **source** manifest. In a future,
separately reviewed release format, include the resulting declaration digest
in the outer closure alongside the unchanged source manifest. This avoids a
circular digest and preserves the published predecessors.

Use a clean Sabiqah checkout at the pinned revision with its locked dependencies
installed. From this book checkout, run:

```sh
python scripts/validate_sabiqah_view.py --sabiqah PATH_TO_PINNED_SABIQAH examples/book-view
```

The fixture consists entirely of invented text. The command checks the book
identity, origin, view, revision, section hashes and entry order, then prints
a proposed future closure binding. For a real candidate, use the ignored
private package directory. Exporting, adopting or validating the profile
confers no new publication authorization. Changes to the pin require reviewed
migration notes, tests, and verified reader support for both existing and new
editions.
