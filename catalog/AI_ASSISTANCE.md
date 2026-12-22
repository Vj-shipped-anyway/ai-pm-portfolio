# How AI was used in this catalog

The 77 projects in this repository predate the catalog and the explorer.

The catalog tooling (`tools/build_catalog.py`, `tools/build_explorer.py`, `tools/validate_catalog.py`), the
manifest it generates, the explorer site, `catalog/INVENTORY.md`, `catalog/WALKTHROUGH.md` and the review records in
`catalog/evidence/` were written by Claude (Anthropic), an AI assistant, working under Vijay Saharan's direction.
Vijay set the requirements, including the status fields and the wording standards, chose the featured selection,
and approved each publication.

The accuracy reviews recorded in `catalog/schema.md` were run by separate Claude sessions. They share a model family
with the author, so their blind spots are correlated: they are AI review, not independent validation, and no person
has reviewed the catalog field by field. The labels on the site come from recorded checks and quoted sentences in the
repository, not from those reviews.
