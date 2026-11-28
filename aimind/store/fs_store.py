"""Default ResourceStore: plain files in a directory, versioned with git.

Git is the shadow history that makes LLM-driven reorganization safe. Mutable
operational state (hotness) lives under .aimind/state/, which is git-ignored:
git versions knowledge, not usage counters.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from .. import config
from .base import ResourceStore


class FsStore(ResourceStore):
    def __init__(self, root: Path):
        self.root = root.resolve()

    # -- layout ------------------------------------------------------------

    def exists(self) -> bool:
        return (self.root / config.CONVENTIONS_FILE).is_file()

    def init_kb(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / config.CARDS_DIR).mkdir(exist_ok=True)
        (self.root / config.RESOURCES_DIR).mkdir(exist_ok=True)
        (self.root / "catalog").mkdir(exist_ok=True)
        (self.root / config.STATE_DIR).mkdir(parents=True, exist_ok=True)

        conventions = self.root / config.CONVENTIONS_FILE
        if not conventions.exists():
            conventions.write_text(config.DEFAULT_CONVENTIONS, encoding="utf-8")

        gitignore = self.root / ".gitignore"
        if not gitignore.exists():
            gitignore.write_text(".aimind/state/\n", encoding="utf-8")

        self.write_json(config.VOCABULARY_FILE, self.read_json(config.VOCABULARY_FILE, []))
        self.write_json(config.RELATIONSHIPS_FILE, self.read_json(config.RELATIONSHIPS_FILE, []))

        if not (self.root / ".git").exists():
            self._git("init", "-q")
        self.commit("init knowledge base")

    # -- resources & cards ---------------------------------------------------

    def import_resource(self, src: Path, rid: str) -> str:
        dest_dir = self.root / config.RESOURCES_DIR / rid
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / src.name
        shutil.copy2(src, dest)
        # POSIX-style pointer so a KB created on Windows still resolves on macOS/Linux
        return dest.relative_to(self.root).as_posix()

    def resolve(self, pointer: str) -> Path:
        return self.root / pointer

    def _card_path(self, rid: str) -> Path:
        return self.root / config.CARDS_DIR / f"{rid}.md"

    def write_card(self, rid: str, text: str) -> None:
        self._card_path(rid).write_text(text, encoding="utf-8")

    def read_card(self, rid: str) -> str:
        path = self._card_path(rid)
        if not path.is_file():
            raise KeyError(rid)
        return path.read_text(encoding="utf-8")

    def list_card_ids(self) -> list[str]:
        cards = self.root / config.CARDS_DIR
        if not cards.is_dir():
            return []
        return sorted(p.stem for p in cards.glob("*.md"))

    # -- json (catalog + sidecar state) ---------------------------------------

    def read_json(self, relpath: str, default):
        path = self.root / relpath
        if not path.is_file():
            return default
        # utf-8-sig tolerates a BOM (e.g. catalog files rewritten by PowerShell)
        # and behaves exactly like utf-8 when no BOM is present.
        return json.loads(path.read_text(encoding="utf-8-sig"))

    def write_json(self, relpath: str, data) -> None:
        path = self.root / relpath
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    # -- history ---------------------------------------------------------------

    def _git(self, *args: str) -> str:
        result = subprocess.run(
            ["git", "-C", str(self.root), *args],
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout

    def commit(self, message: str) -> None:
        self._git("add", "-A")
        status = self._git("status", "--porcelain")
        if not status.strip():
            return
        self._git(
            "-c",
            "user.name=aimind",
            "-c",
            "user.email=aimind@local",
            "commit",
            "-q",
            "-m",
            message,
        )
