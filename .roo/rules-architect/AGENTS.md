# AGENTS.md - Architect mode

Non-obvious architectural constraints for this repository. Read [`AGENTS.md`](../../AGENTS.md) for the design first.

## The invariants you must not break
- **One mutation = one git commit, only on success.** [`Engine.add()`](../../../aimind/engine.py:115)/[`edit()`](../../../aimind/engine.py:145)/[`declare_tag()`](../../../aimind/engine.py:196)/[`link()`](../../../aimind/engine.py:217) each call [`store.commit()`](../../../aimind/store/fs_store.py:105) exactly once, and only when [`_check_card()`](../../../aimind/engine.py:90) returns no problems (for `add`/`edit`). Failing writes leave the tree dirty on purpose - do not wrap in try/rollback.
- **Reads never dirty git.** Hotness lives in git-ignored `.aimind/state/` ([`config.HOTNESS_FILE`](../../../aimind/config.py:17)); `recall` writes there, not to versioned files. Any new operational state must follow this pattern or every read dirties history.
- **Backend is swappable behind [`ResourceStore`](../../../aimind/store/base.py:13).** [`Engine`](../../../aimind/engine.py:61) + [`Catalog`](../../../aimind/catalog.py:13) reference only the ABC. A new backend must not require changes above [`store/`](../../../aimind/store/). [`FsStore`](../../../aimind/store/fs_store.py:19) is the only implementation.

## Derived membership has no persistence
- Collections = [`Card.effective_collections()`](../../../aimind/models.py:36) = `set(attributes) | set(collections)`, computed at read time. There is **no** membership table, no join, no index. Do not add one - it would become a second source of truth that drifts from the tags. `collections_list()` ([`catalog.py`](../../../aimind/catalog.py)) rebuilds the entire view each call.

## Why no embeddings (the locked decision)
- Retrieval is intentionally keyword+collection, behind [`retrieval.recall()`](../../../aimind/retrieval.py:42)'s interface so embeddings *could* slot in as tier 1.5. The rationale (exact tokens like `16K` get blurred by vectors; cross-domain mapping is LLM reasoning, not similarity) is in [`CLAUDE.md`](../../../CLAUDE.md). Don't "fix" retrieval by adding vectors without a measured wall.

## Unbuilt surface - do not scaffold
- `promote`/`forget`/`stats`/`refine` and `llm/` are planned but unbuilt ([`CLAUDE.md`](../../../CLAUDE.md)). [`cache.py`](../../../aimind/cache.py) is a documented no-op. Scaffolding these empty pollutes the layering and implies an API contract that doesn't exist yet.

## Pointers are portable by contract
- [`import_resource()`](../../../aimind/store/fs_store.py:52) stores pointers as **POSIX** (`as_posix()`); [`resolve()`](../../../aimind/store/fs_store.py:60) is `self.root / pointer`. This makes a KB created on Windows resolvable on macOS/Linux. Any code touching pointers must keep them POSIX-style, never native.

## Validation is mechanical and scoped
- [`validation.py`](../../../aimind/validation.py) enforces format + vocabulary presence + relationship integrity + near-duplicate detection - **no** quality judgement. `check <id>` runs [`check_card()`](../../../aimind/validation.py:56) only; `check` with no arg adds [`check_catalog()`](../../../aimind/validation.py:86) (cross-tag dups, dangling relationship endpoints). Quality review is explicitly deferred to an optional LLM layer, not the core.
