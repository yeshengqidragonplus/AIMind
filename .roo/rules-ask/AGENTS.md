# AGENTS.md - Ask mode

Non-obvious context for answering questions about this repository. Read [`AGENTS.md`](../../AGENTS.md) for the design first.

## The driving LLM is the *user*, AIMind is the *tool*
- AIMind does **no** thinking. When asked "how does it choose tags/summary/collections" - it doesn't; the external LLM passes those as `add`/`edit` args. AIMind only stores, retrieves, and mechanically validates. Don't describe inference that doesn't exist.
- The ingest loop the LLM runs is documented in [`config.DEFAULT_CONVENTIONS`](../../../aimind/config.py:19) (the template written to each KB's `AIMIND.md`) and in [`CLAUDE.md`](../../../CLAUDE.md): `tags --json` -> read resource -> `add` -> `check` -> fix via `edit` -> re-`check`.

## Collections are not a list you can inspect directly
- There is **no** collections table or file. Collection membership is derived at read time in [`Card.effective_collections()`](../../../aimind/models.py:36) = `set(attributes) | set(collections)`. The `collections` command builds the listing on the fly ([`Engine.collections_list()`](../../../aimind/engine.py:270)), splitting derived (one per tag) from explicit (`--collection` paths).
- "How many resources in collection X" = count cards whose `effective_collections()` contains X (or a path prefixed `X/`).

## Retrieval has three tiers, opt-in depth
- [`recall`](../../../aimind/retrieval.py:42): tier 1 collection/tag filter -> tier 2 keyword on summary/keywords -> tier 3 **only with `--scan`**, full-content text read. A query term that lives only in raw content (e.g. `elf`) returns nothing unless `--scan` is passed. `--scan` silently skips binaries/images - their card is the only searchable surface.
- Scoring weights: keyword-in-keyword `2.0`, keyword-in-summary `1.0`, content scan `0.5` ([`retrieval.py`](../../../aimind/retrieval.py)).

## Two vocabularies that look like one
- `vocabulary.json` holds declared tags with synonyms/descriptions ([`Catalog.vocabulary()`](../../../aimind/catalog.py:19)). [`vocab_names()`](../../../aimind/catalog.py:22) returns names **plus synonyms** - synonyms satisfy `check`'s "tag must be declared" rule too.

## CLI flags are comma-separated, not repeated (mostly)
- `--keywords`/`--tags` are comma-separated strings split by [`_split()`](../../../aimind/cli.py:44). `--collection`/`--tag`/`--add-tag`/`--synonym` are Typer lists (repeatable, `--collection a --collection b`). Don't tell users to repeat `--keywords`.
