"""ResourceStore interface: raw resources + cards + catalog files + history.

The engine talks only to this interface; the default backend is filesystem + git
(fs_store.py). Swapping backends must not touch the layers above.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class ResourceStore(ABC):
    root: Path

    @abstractmethod
    def exists(self) -> bool:
        """Whether an initialized knowledge base is present at root."""

    @abstractmethod
    def init_kb(self) -> None:
        """Create the KB skeleton (conventions file, directories, history)."""

    @abstractmethod
    def import_resource(self, src: Path, rid: str) -> str:
        """Copy a raw file into the KB; return the pointer (root-relative path)."""

    @abstractmethod
    def resolve(self, pointer: str) -> Path:
        """Absolute path for a pointer."""

    @abstractmethod
    def write_card(self, rid: str, text: str) -> None: ...

    @abstractmethod
    def read_card(self, rid: str) -> str:
        """Raise KeyError if the card does not exist."""

    @abstractmethod
    def list_card_ids(self) -> list[str]: ...

    @abstractmethod
    def read_json(self, relpath: str, default): ...

    @abstractmethod
    def write_json(self, relpath: str, data) -> None: ...

    @abstractmethod
    def commit(self, message: str) -> None:
        """Record current KB state in history (no-op if nothing changed)."""
