"""Tunables. Kept in one place so behavior is adjustable without touching logic."""

DEFAULT_K = 10

# Fuzzy near-duplicate detection for tags/collections (see validation.py).
NEAR_DUP_RATIO = 0.8
NEAR_DUP_MIN_TOKEN = 3
NEAR_DUP_PREFIX = 4

# Files inside a knowledge base.
CONVENTIONS_FILE = "AIMIND.md"
CARDS_DIR = "cards"
RESOURCES_DIR = "resources"
VOCABULARY_FILE = "catalog/vocabulary.json"
RELATIONSHIPS_FILE = "catalog/relationships.json"
STATE_DIR = ".aimind/state"
HOTNESS_FILE = ".aimind/state/hotness.json"

DEFAULT_CONVENTIONS = """\
# AIMIND.md — conventions for this knowledge base

Rules every driving LLM must read before touching the catalog.
Judgement is yours; `aimind check` enforces these mechanically.

## Tags (attributes)
- Format: lowercase snake_case, singular (`has_wings`, not `HasWings`/`winged-things`).
- Tags are **objective facts**, never opinions (`can_fly` yes, `important` no).
- Reuse before inventing: run `aimind tags --json` first.
- A new tag must be declared: `aimind tags declare <tag> --desc "..."`.

## Collections
- Derived from tags automatically (one collection per tag). Only add an explicit
  `--collection` for curated paths, format `domain/subdomain` (e.g. `google/android_handbook`).

## Relationships
- Allowed types: `hierarchy` (parent/child), `correspondence` (A maps to B across
  domains), `derived-from` (refined resource points back to its raw source), `related`.

## Ingest loop
1. `aimind tags --json` and `aimind collections --json` — see what exists.
2. Read the resource; decide summary / keywords / tags, reusing existing vocabulary.
3. `aimind add <file> --summary ... --keywords ... --tags ...`
4. `aimind check <id>` — fix failures via `aimind edit`, re-check until it passes.
"""
