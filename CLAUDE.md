# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status: core v0.1 built and tested

The core described below **is implemented** (as of 2026-07-16): the `aimind/` package, CLI
entrypoint, filesystem+git store, validation gate, and 3-tier retrieval, covered by an
end-to-end pytest suite (`tests/test_core.py`, driven through the CLI over a tmp KB).
**Not yet built:** `promote`, `forget`, `stats`, `refine` (later phase), the optional
internal-LLM interface (`llm/`), and a real cache (`cache.py` is a documented no-op).
Rows marked *(pending)* in the CLI table are still design.

### Decisions locked in for the first build

- **Language:** Python.
- **Interface:** CLI only, output must be machine-parseable (`--json` on retrieval commands). An
  external LLM uses AIMind by shelling out to its commands.
- **AIMind is a "dumb tool".** It stores, retrieves, surfaces current state, and mechanically
  validates — it does **no** thinking. All judgement (reading a resource, writing its summary,
  choosing tags/collections/relationships) is done by the **LLM that shells out**, passed in as
  command arguments. An optional *internal* LLM backend (for autonomous batch ingest / maintenance /
  refinement) is planned behind an interface but is **not required** for the core.
- **Storage:** plain files (markdown + JSON front-matter) in a directory, version-controlled with
  **git**. Git is the "shadow history" that makes LLM-driven reorganization safe — any bad
  re-classification can be rolled back. Kept behind a `ResourceStore` interface so the backend can
  swap; **filesystem + git is the default**.
- **No embeddings / no vector database.** Retrieval is collections + keyword + full-content
  fallback (see Retrieval). This was considered at length and deliberately dropped; it can be
  added later behind the same retrieval interface if a real wall is ever hit.

## Concept / north star

AIMind's single job: **let an LLM quickly find the piece of knowledge it needs**. The user's own
one-line summary, which every design choice must stay true to: *"就是类似于图书馆给书打标签,
然后录入系统,按分类和关键词快速查找"* — a library card catalog where the librarian is an LLM.
If a proposed feature wouldn't make sense in a library, it probably doesn't belong here. It is
explicitly **not** training a model, and **not** (by default) rewriting knowledge into new prose.
Concurrency is a **non-goal** (single user, single session — per the user, explicitly). It stores resources (documents, images, files)
plus an **LLM-curated organizing layer** over them, and answers a query by narrowing through that
layer to the few resources that matter.

### The two-layer model (the heart of the design)

- **Attributes (tags)** — facts attached to each resource (`bat → {mammal, has_wings, can_fly}`).
  This is **durable ground truth**; it rarely changes, and when knowledge improves you just add a
  tag (e.g. "light is an electromagnetic wave" → add `electromagnetic` to the light resource).
- **Collections** — groupings **derived** from attributes ("everything tagged X"). A collection is
  a *reflection* of the tags, not a hand-maintained bucket. Add a tag → the resource automatically
  appears in the matching collection; remove it → it leaves.

The norm: you edit **attributes**, and membership **follows automatically**. (Explicitly curated
collections — e.g. a hand-organized `google/android-handbook` path — are also allowed, but derived
membership is the default.) That is why the
organization can churn freely and still be safe: the truth lives in the tags, collections are
disposable and rebuildable, and git records the history for rollback.

## Architecture (planned)

```
CLI (Typer)                 command parsing, human + --json output
  → Engine                  ingest (build card, tag, place) & recall (3-tier funnel) + maintenance
      → Catalog             collections, typed relationships, attribute vocabulary  (the org layer)
      → Retrieval           the three-tier funnel (collection → keyword → full-content fallback)
      → Validation          rule-based checks (the `check` / `lint` gate) — no AI
      → ResourceStore       [interface] raw resources + cards; default = filesystem + git
      → Cache               [optimization] hot content / hot query results (may start as no-op)
      → LLM client          [interface, optional] autonomous maintenance/refine; default = none
```

### Core data model

- **Resource** — one piece of knowledge, plus its **card**:
  | field           | purpose                                                        |
  |-----------------|----------------------------------------------------------------|
  | `id`            | stable identifier                                              |
  | `kind`          | `text` / `image` / `doc` / …                                   |
  | `pointer`       | path to the raw file — `add` **imports (copies) it into the KB directory** by default so git versions it; referencing an external path is opt-in |
  | `summary`       | LLM-written abstract — "what this is about"                    |
  | `keywords`      | salient terms/entities (catch the specific, hard-to-categorize)|
  | `attributes`    | the tags that drive collection membership                      |
  | `collections`   | collections it belongs to (may be a path, e.g. `google/android-handbook`) |
  | `source`        | provenance                                                     |
  | `created_at`    | ingest time                                                    |
  | `access_count`  | **hotness** — drives collection-promotion *and* caching        |

- **Collection** — `name` (can be hierarchical/path), `description`, membership (derived from
  attributes and/or explicit), `access_count` (hotness).
- **Relationship** — a typed edge between collections/resources:
  `hierarchy` (parent/child, `physics ⊃ electromagnetism`), `correspondence`
  (`Unity component ↔ Godot component`), `derived-from` (refined resource ← raw), `related`.
- **Attribute vocabulary** — the canonical tag list (with synonyms). Keeping it consistent is the
  **single most important discipline** in the system (see Conventions & validation).

Mutable operational state (`access_count` hotness, cache indexes) lives in a **git-ignored sidecar**
(e.g. `.aimind/state/`), not in the versioned cards — otherwise every `recall` (a read!) would dirty
git history. Git versions knowledge, not usage counters.

### Retrieval — the three-tier funnel

`recall` is the primary LLM-facing entrypoint (must support `--json`). It narrows top-down and
solves as high as possible:

1. **Collection locate** — narrow by category / facet / intersection (`has_wings ∩ mammal`). Fast, coarse.
2. **Keyword hit on cards** — match `summary` + `keywords` (and optionally raw text). Fast, precise;
   catches specifics that don't deserve their own collection (e.g. `16K`, `memory alignment`).
3. **Full-content scan** — let the LLM read the raw content. Slow, but always finds it. The fallback.
   (Images/binaries can't be text-scanned — their **card is their only searchable surface**; a
   vision-capable LLM can still open the file via `pointer` once located.)

`recall` reinforces `access_count` on what it returns (the hotness signal).

**Why no embeddings** (rationale, so it isn't "rediscovered"): categorized knowledge + keyword +
LLM-as-navigator covers the real query patterns; rare/exact tokens ("16K") favor keyword search and
are *blurred* by embeddings; cross-domain mapping (Unity↔Godot) is done by the LLM's reasoning or an
explicit `correspondence` relationship, not by vector similarity. Keep retrieval behind an interface
so embeddings could slot in as tier-1.5 later — but do not build them preemptively.

### Conventions, the ingest workflow, and validation

Because AIMind is a "dumb tool", consistency cannot come from the tool thinking. It comes from three
things working together — the division of labour is **judgement = LLM, enforcement = tool**:

**1. Conventions file (`AIMIND.md`, lives in the knowledge base) — the `schema` layer.**
The rules every driving LLM reads *before* touching the catalog:
- tag naming (lowercase, snake_case, singular …)
- tags must be **objective facts, not opinions** (`can_fly` yes, `important` no)
- collection path format (`domain/subdomain`)
- allowed relationship types (`hierarchy` / `correspondence` / `derived-from` / `related`)

  (This is the third layer of Karpathy's model — resources and collections are the other two.)

**2. Ingest loop** (run by the driving LLM, or an external agent looping over many files):
```
aimind tags --json           # what tags already exist — reuse, don't reinvent
aimind collections --json     # what collections / relationships already exist
(LLM reads the resource + AIMIND.md, then decides the card fields, reusing existing vocab first)
aimind add <res> --summary … --keywords … --tags … --collection …
aimind link <a> <b> --type …  # if a relationship is needed
aimind check <id>             # validation gate (below)
```

**3. Validation gate (`check`) — a resource is "done" only when it passes.**
Rule-based, mechanical, **no AI** (fits the dumb tool). Returns pass/fail + machine-readable
problems (`--json`). Checks:
- required fields present (summary non-empty, ≥1 keyword, ≥1 tag, ≥1 collection, pointer resolves)
- every tag is in the vocabulary — a genuinely new tag must be **declared**, not sneaked in
- naming / format rules from `AIMIND.md`
- no near-duplicate tag/collection (fuzzy match) — flags `winged` vs existing `has_wings`
- relationship integrity (endpoints exist, type allowed, no dangling edges)

The loop is therefore `add → check → (fix via edit → check)* → pass`; only a passing resource is
committed to git. AIMind performs the git plumbing (init/commit) itself — the driving LLM never
runs git directly. `check <id>` validates one resource (the per-resource gate); `check` with no
argument runs the **same rules over the whole catalog** = `lint` (the global sweep). Judgement-level
quality ("is the summary actually good?", "is this tag truly objective?") is beyond mechanical
checks — an **optional** LLM review can be layered on later behind the optional LLM-client interface.

### LLM-driven maintenance

Members are auto-derived from tags, so the LLM does **not** hand-file resources. What it maintains:

- **Attribute-vocabulary normalization** — merge synonyms (`has_wings` / `winged` / `can-fly-wing`),
  or intersections silently miss members. This is the one thing that must be right.
- **Naming useful groupings** — promote a hot facet/intersection into a named collection.
- **Relationships** — build/repair the typed edges (`hierarchy`, `correspondence`, …).
- **Lint** — run `check` over everything: duplicate/near-duplicate tags, orphan or redundant
  collections, stale cards.

Every maintenance run is a git commit → reversible if it degrades classification quality.

### Caching (optimization — may start as a no-op)

Cache the content of hot resources / resolved hot queries so recall doesn't re-read/re-parse each
time. Driven by the **same** `access_count` hotness signal as collection-promotion. Invalidate by
**file version (git hash)**: content changes → cache miss. This is an optimization, not core — keep
a clean interface and fill it in when retrieval is measurably slow.

### Resource refinement (LATER PHASE — not the first build)

Optionally transform a noisy/verbose raw resource into a better one: strip ads/junk from a scraped
page, keep the few meaningful images, or summarize a wall of text into a clean, well-laid-out HTML
document. (This is where AIMind may *opt in* to Karpathy-LLM-wiki-style "compile into a page".)

- Refinement produces a **new derived resource** with a `derived-from` relationship back to the source.
- **Do NOT hard-delete the raw original.** LLM refinement can lose or distort information, and
  originals are the system's ground truth. Archive them (or rely on git history); make discarding
  **opt-in and reversible**, never the default.

## CLI surface

Verb-first, catalog/memory-themed. `recall` must support `--json`. All commands take a global
`--kb <dir>` option (env: `AIMIND_KB`). Implemented except where marked *(pending)*.

| command       | purpose                                                                        |
|---------------|--------------------------------------------------------------------------------|
| `init`        | create a knowledge base (conventions file, catalog, git history)               |
| `add`         | ingest a resource (`--summary`, `--keywords`, `--tags`, `--collection`, `--source`) |
| `edit`        | update an existing card (`--add-tag`, `--rm-tag`, `--summary`, `--keywords`, …) — how new knowledge lands on old resources ("light is an EM wave" = `edit <id> --add-tag electromagnetic`), and how `check` failures get fixed |
| `recall`      | 3-tier retrieval (`--k`, `--collection`, `--tag`, `--keyword`, `--scan`, `--json`); reinforces hotness |
| `check`       | validate a resource against the rules — the "done" gate (`--json`); no arg = whole-catalog sweep (alias `lint`), `--fix` where safe |
| `collections` | list/inspect collections and their relationships (`--json`)                    |
| `tags`        | list/inspect the vocabulary (`--json`); `tags declare <tag>` adds a canonical tag — the explicit declaration that `check` demands |
| `link`        | create a typed relationship (`--type hierarchy|correspondence|derived-from|related`) |
| `promote`     | *(pending)* materialize a hot facet/intersection into a named collection       |
| `forget`      | *(pending)* remove a resource/collection (soft — git retains history)          |
| `refine`      | *(pending, later phase)* produce a derived resource; archive, do not delete, the raw |
| `stats`       | *(pending)* counts, hotness distribution, cache stats                          |

## Repository layout (actual)

```
aimind/
  cli.py            # Typer entrypoint — thin; delegates to the engine
  engine.py         # ingest + recall orchestration; every successful mutation = one git commit
  models.py         # Card, Relationship, VocabEntry; TAG_RE/COLLECTION_RE (snake_case or CJK)
  catalog.py        # vocabulary + typed relationships (collection membership is derived, not stored)
  retrieval.py      # the 3-tier funnel: collection → keyword → full-content fallback
  validation.py     # rule engine behind `check` / `lint` (mechanical, no AI)
  cache.py          # documented no-op; fill in only when retrieval is measurably slow
  config.py         # tunables (near-dup thresholds, default k) + KB file layout + AIMIND.md template
  store/
    base.py         # ResourceStore ABC (raw resources + cards + catalog json + history)
    fs_store.py     # filesystem + git default
tests/test_core.py  # end-to-end suite via typer CliRunner over a tmp KB
pyproject.toml
```

`maintenance.py` (promote/refine) and `llm/base.py` (optional internal-LLM ABC) get created when
those pending features land — do not scaffold them empty.

A knowledge base directory (created by `aimind init`, independent of this repo) looks like:

```
<kb>/
  AIMIND.md               # conventions the driving LLM reads first (template in config.py)
  cards/<id>.md           # one card per resource: JSON front-matter + summary body
  resources/<id>/<file>   # imported raw files (originals, ground truth)
  catalog/vocabulary.json # declared tags (+synonyms, descriptions)
  catalog/relationships.json
  .aimind/state/          # hotness sidecar — git-ignored
  .git/                   # the shadow history; one commit per successful mutation
```

## Toolchain (verified)

- `uv sync` — venv + all deps (dev included).
- `uv run pytest` — all tests; single test: `uv run pytest tests/test_core.py::test_recall_three_tiers`.
- `uv run ruff check aimind tests` / `uv run ruff format aimind tests`.
- Run the CLI: `uv run aimind --kb <dir> <command>` (or `.venv/bin/aimind`).

## Working notes for future Claude instances

- The point is LLM consumption: retrieval output must be **structured and parseable** (`--json`),
  messages terse and machine-friendly.
- **Judgement = LLM, enforcement = tool.** The LLM decides tags/summary/collections; AIMind stores,
  surfaces current state, and mechanically validates via `check`. A resource is "done" only once
  `check` passes; only then is it committed to git.
- **Attributes = truth (get them right); collections = derived reflection (churn freely, git-backed).**
  The one discipline that actually matters is attribute-vocabulary consistency — `AIMIND.md` plus
  `check` are what enforce it.
- Solve retrieval **as high in the funnel as possible**; full-content scan is the fallback, not the
  default.
- **Do not hard-delete raw resources** (refinement/forget should archive + keep git history).
- **No embeddings** unless a real wall is hit; keep retrieval behind its interface so it *could* be
  added without touching the engine.
- Caching and refinement are **later phases** — do not let them complicate the core two-layer +
  card + funnel design.
- Treat every "planned" claim in this file as unverified until checked against the actual tree.
