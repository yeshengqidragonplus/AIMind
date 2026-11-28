# AGENTS.md - Debug mode

Non-obvious debugging facts for this repository. Read [`AGENTS.md`](../../AGENTS.md) for the design first.

## Exit codes are the first signal
- `0` = success. `1` = `check`/`lint` validation failure (look for `Problem` entries). `2` = usage error or [`EngineError`](../../../aimind/engine.py:21) (bad tag format, undeclared tag, unknown endpoint, not-a-KB, missing `recall` filter).
- Validation problems are emitted by [`_emit_check()`](../../../aimind/cli.py:53): JSON `{"pass":..., "problems":[...]}` or `FAIL [scope] rule: message` lines. The `scope` field is the resource id, or `"catalog"` for whole-catalog sweep problems.

## Failing mutations leave a dirty tree *by design*
- [`add`](../../../aimind/engine.py:115)/[`edit`](../../../aimind/engine.py:145) write the card + resource **then** run [`_check_card()`](../../../aimind/engine.py:90). If problems exist, the file is written but **no commit happens** - the working tree stays dirty. This is intentional (the LLM fixes via `edit` then re-`check`). If you see uncommitted card files, that's not a bug.
- [`declare_tag()`](../../../aimind/engine.py:196) **does not write the card** - it only appends to `catalog/vocabulary.json`. A `check` failure of an existing resource often means its tag was never declared, not that the card is corrupt.

## Where state actually lives
- Hotness (access counters) is at `.aimind/state/hotness.json` ([`HOTNESS_FILE`](../../../aimind/config.py:17)), **git-ignored**. `recall` both reads and writes it ([`Engine.recall()`](../../../aimind/engine.py:230)). If hotness looks stale, check the gitignore - it must contain `.aimind/state/`.
- The KB-existence check is "does `AIMIND.md` exist?" ([`FsStore.exists()`](../../../aimind/store/fs_store.py:25)), not `.git` or `.aimind/`. A missing `AIMIND.md` => "not a knowledge base" error.
- [`Card.from_markdown()`](../../../aimind/models.py:50) splits on `---` and `json.loads` the middle block. If a card fails to parse, the summary body likely contains a bare `---`.

## Near-duplicate noise
- [`near_duplicate()`](../../../aimind/validation.py:26) flags `winged` vs `has_wings` but deliberately does **not** flag `unity_component` vs `godot_component` (shared token = legitimately distinct). Tunables are in [`config.py`](../../../aimind/config.py) (`NEAR_DUP_RATIO=0.8`, `NEAR_DUP_MIN_TOKEN=3`, `NEAR_DUP_PREFIX=4`). Use `--force` on `tags declare` to bypass.

## Tests need a real git
- [`test_hotness_sidecar_stays_out_of_git`](../../../tests/test_core.py:180) and others shell out to `git` via [`FsStore._git()`](../../../aimind/store/fs_store.py:96). Tests fail if `git` isn't on PATH or can't commit (no identity) - though AIMind sets `user.name`/`user.email` per-commit, so global identity isn't required.
