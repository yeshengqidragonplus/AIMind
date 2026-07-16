AIMind — a library card catalog for LLMs
=========================================

AIMind lets an LLM quickly find the piece of knowledge it needs. It works like
a library: you (or a driving LLM) tag each resource, file an index card for it,
and later locate it by collection and keyword. The tool itself is deliberately
"dumb" — it stores, retrieves, and mechanically validates; ALL judgement
(writing summaries, choosing tags/collections/relationships) belongs to the
LLM that calls it. It is not model training, and it never rewrites your
knowledge. No embeddings, no vector database — by design.

Requirements
------------
- Python 3.10+
- git (macOS ships with it; on Windows install "Git for Windows")
- uv (recommended) or pip

Install
-------
    uv sync                # from the repo root; creates .venv with everything
    uv run aimind --help   # or: .venv/bin/aimind  (Windows: .venv\Scripts\aimind)

Quick start
-----------
    # 1. Create a knowledge base (any directory, separate from this repo)
    aimind --kb ~/kb init

    # 2. Declare tags before using them (tags are the ground truth)
    aimind --kb ~/kb tags declare android --desc "Android platform"
    aimind --kb ~/kb tags declare memory

    # 3. Ingest a resource: import the file + write its index card
    aimind --kb ~/kb add notes/android-16k.md \
        --summary "Steps to migrate an Android app to 16KB memory pages" \
        --keywords "16k,page_size,memory_alignment" \
        --tags "android,memory" \
        --collection google/android_handbook

    # 4. A resource is "done" only when the check gate passes
    aimind --kb ~/kb check android-16k

    # 5. Find it later (three-tier funnel, solved as high as possible)
    aimind --kb ~/kb recall --tag android            # tier 1: collections
    aimind --kb ~/kb recall --keyword 16k            # tier 2: card keywords
    aimind --kb ~/kb recall --keyword elf --scan     # tier 3: full-content scan

    # New knowledge lands on old resources by editing tags
    aimind --kb ~/kb edit light --add-tag electromagnetic

Set AIMIND_KB=<dir> to skip typing --kb every time.

How an LLM should drive it (the ingest loop)
--------------------------------------------
1. aimind tags --json          — see what tags exist; reuse, don't reinvent
2. aimind collections --json   — see collections and relationships
3. Read the resource and the KB's AIMIND.md conventions file
4. aimind add ... (and aimind link A B --type ... if a relationship is needed)
5. aimind check <id> — fix failures via aimind edit, re-check until it passes

All retrieval/inspection commands accept --json for machine-parseable output.
Exit codes: 0 = ok, 1 = check failed, 2 = usage/engine error.

Commands
--------
    init          create a knowledge base (conventions, catalog, git history)
    add           ingest a resource (--summary --keywords --tags --collection)
    edit          update a card (--add-tag/--rm-tag/--summary/--keywords/...)
    recall        retrieve (--collection/--tag/--keyword/--scan/-k/--json)
    check [id]    validation gate; without id = whole-catalog sweep (= lint)
    tags          list vocabulary; `tags declare <tag>` adds a canonical tag
    collections   list collections (derived from tags + explicit) + relationships
    link          typed edge: --type hierarchy|correspondence|derived-from|related

Notes & caveats
---------------
- Tags are the truth; collections are derived from them automatically. Edit
  tags, and membership follows. Keep the tag vocabulary consistent — that is
  the single discipline that matters. The near-duplicate guard will refuse
  tags like "winged" when "has_wings" exists (--force to override).
- Never run git yourself inside the knowledge base. AIMind commits every
  successful mutation automatically; that history is your undo. To roll back
  a bad reorganization, use normal git tools *read-only* first (git log) and
  ask your LLM to revert via aimind commands, or git revert as a last resort.
- Do not hand-edit files under cards/, resources/, or catalog/ — use the CLI
  so validation and history stay coherent. AIMIND.md is the exception: it is
  the conventions file, and editing it is how you tune the rules.
- .aimind/state/ (hotness counters) is git-ignored operational state. Do not
  version it; deleting it only resets access statistics.
- Raw originals are ground truth. Nothing in the core ever hard-deletes them.
- Images/binaries cannot be content-scanned; their card (summary + keywords)
  is their only searchable surface — write those cards carefully.
- Single user, single session. Concurrent writers are out of scope by design.
- Cross-platform: pure Python + UTF-8 throughout; pointers are stored in
  POSIX style so one KB can sync between macOS/Linux/Windows via git.
  Verified on macOS; Windows is expected to work but not yet exercised.
- Not implemented yet: promote, forget, stats, refine (see CLAUDE.md).

Development
-----------
    uv run pytest                     # end-to-end test suite
    uv run ruff check aimind tests    # lint
    uv run ruff format aimind tests   # format

Design rationale and architecture live in CLAUDE.md. 中文文档见 readme_cn.txt.
