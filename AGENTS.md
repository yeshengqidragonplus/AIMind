# AGENTS.md

This file provides guidance to agents when working with code in this repository.

## Commands (uv-managed)
- `uv sync` — create venv + install all deps (dev included).
- `uv run pytest` — all tests; single test: `uv run pytest tests/test_core.py::test_recall_three_tiers`.
- `uv run ruff check aimind tests` / `uv run ruff format aimind tests` (line-length 100, pyproject-configured).
- Run the CLI: `uv run aimind --kb <dir> <command>` (or `AIMIND_KB=<dir>` env var). `--kb` defaults to `.`.

## Core design (violating these breaks the project's intent)
- AIMind is a **"dumb tool"**: it stores, retrieves, and *mechanically* validates — it does **no** thinking. All judgement (summary, tags, collections) comes from the external LLM that shells out, passed as command args. Never add inference/LLM calls into `aimind/` core.
- **Two-layer model**: attributes (tags) = durable ground truth; collections = *derived* from tags (one collection per tag), never a hand-maintained membership table. Edit attributes → membership follows automatically.
- **No embeddings / no vector DB.** Retrieval is the 3-tier funnel: collection → keyword-on-card → full-content scan (`--scan`, fallback only). Keep retrieval behind its interface so embeddings *could* slot in, but do not build them.
- A resource is "done" **only when `check` passes**. Only passing mutations are committed to git; failing adds/edits leave the working tree dirty for the LLM to fix via `edit` then re-`check`.
- Exit codes: `0` success, `1` = `check` failed (validation problems), `2` = usage/engine error.
- `add` **imports (copies) the file into the KB** (`resources/<id>/`) so git versions it; referencing external paths is not the default.
- `recall` requires at least one of `--collection`/`--tag`/`--keyword` (else exit 2). `recall` reinforces `access_count` hotness.
- Pointers are stored **POSIX-style** so a KB created on Windows still resolves on macOS/Linux.
- Tags must be lowercase snake_case; `TAG_RE`/`COLLECTION_RE` also allow CJK (`一-鿿`). A genuinely new tag must be **declared** (`tags declare`), not sneaked onto a card — undeclared tags fail `check`.
- `cache.py` is a **deliberate documented no-op**; do not wire it up unless retrieval is measurably slow.
- `promote`/`forget`/`stats`/`refine` and `llm/` are not built — do not scaffold them empty.

## KB on-disk layout (created by `aimind init`, independent of this repo)
```
<kb>/  AIMIND.md (conventions) · cards/<id>.md · resources/<id>/<file>
       catalog/{vocabulary,relationships}.json · .aimind/state/ (git-ignored hotness) · .git/
```
Cards = markdown with **JSON front-matter** block (`---\n{...}\n---\n<summary>`) — see [`Card.to_markdown()`](aimind/models.py:40). Mutable hotness state lives under git-ignored `.aimind/state/` so reads never dirty git history.
