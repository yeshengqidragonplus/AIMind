# AGENTS.md - Code mode

Non-obvious coding rules for this repository. Read [`AGENTS.md`](../../AGENTS.md) for the full design first.

## Layering is strict
- [`cli.py`](../../../aimind/cli.py) is **thin**: parse args, delegate to [`Engine`](../../../aimind/engine.py:61), emit output. Never put business logic here.
- [`Engine`](../../../aimind/engine.py:61) is the **only** orchestrator that mutates the KB and talks to the store. It owns the "successful mutation = one git commit" invariant.
- [`Engine`](../../../aimind/engine.py:61) depends on the [`ResourceStore`](../../../aimind/store/base.py:13) ABC + [`Catalog`](../../../aimind/catalog.py:13), never on [`FsStore`](../../../aimind/store/fs_store.py:19) concretely. Swapping the backend must not touch layers above.
- [`validation.py`](../../../aimind/validation.py) is **rule-only, no AI**. Judgement (summary quality, tag objectivity) stays out - that's the driving LLM's job.

## Conventions you will break if you don't watch them
- Tags/collections are matched by [`TAG_RE`](../../../aimind/models.py:17)/[`COLLECTION_RE`](../../../aimind/models.py:18), which **also accept CJK** (`一-鿿`). Don't "sanitize" to ASCII-only or you'll reject valid input.
- Pointers stored via [`FsStore.import_resource()`](../../../aimind/store/fs_store.py:52) are **POSIX-style** (`as_posix()`), and [`resolve()`](../../../aimind/store/fs_store.py:60) just does `self.root / pointer`. Don't convert to native paths before storing.
- A new tag **must** go through [`declare_tag()`](../../../aimind/engine.py:196) (which runs the near-duplicate check); never append directly to `catalog/vocabulary.json`.
- Collection membership is **derived** in [`Card.effective_collections()`](../../../aimind/models.py:36) (`set(attributes) | set(collections)`). There is no membership table anywhere - do not add one.
- JSON writes go through [`write_json()`](../../../aimind/store/fs_store.py:89) with `ensure_ascii=False, indent=2`; cards via [`Card.to_markdown()`](../../../aimind/models.py:40) with `ensure_ascii=False`. Never use `json.dumps` defaults for KB files (ASCII-escaping breaks CJK).
- [`FsStore.commit()`](../../../aimind/store/fs_store.py:105) is a **no-op if nothing changed** - rely on that, don't guard commits yourself.
- `_unique_id()` in [`Engine`](../../../aimind/engine.py:81) appends `-2`, `-3`, ... for collisions; don't roll your own id logic.

## Retrieval scoring (don't reorder without intent)
- [`retrieval.recall()`](../../../aimind/retrieval.py:42) scores: keyword-in-keyword `2.0`, keyword-in-summary `1.0`, content scan `0.5`. Final sort is `(score, hotness)` desc, then `created_at` desc. The scan tier is **opt-in** (`--scan`) and only reads text files.

## Untouched on purpose
- [`cache.py`](../../../aimind/cache.py) = documented no-op. Do not wire it in unless retrieval is measurably slow.
- `promote`/`forget`/`stats`/`refine`/`llm/` are unbuilt. Do not scaffold them empty.
