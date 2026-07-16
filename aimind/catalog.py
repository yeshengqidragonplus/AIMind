"""The organizing layer: attribute vocabulary and typed relationships.

Collection membership is *derived* from tags (plus optional explicit paths on
cards), so there is no membership table to maintain here — see Card.effective_collections().
"""

from __future__ import annotations

from . import config
from .models import Relationship, VocabEntry


class Catalog:
    def __init__(self, store):
        self.store = store

    # -- vocabulary ----------------------------------------------------------

    def vocabulary(self) -> list[VocabEntry]:
        return [VocabEntry(**e) for e in self.store.read_json(config.VOCABULARY_FILE, [])]

    def vocab_names(self) -> set[str]:
        names: set[str] = set()
        for entry in self.vocabulary():
            names.add(entry.name)
            names.update(entry.synonyms)
        return names

    def declare(self, entry: VocabEntry) -> None:
        entries = self.vocabulary()
        entries.append(entry)
        self.store.write_json(config.VOCABULARY_FILE, [e.to_dict() for e in entries])

    # -- relationships ---------------------------------------------------------

    def relationships(self) -> list[Relationship]:
        return [Relationship(**r) for r in self.store.read_json(config.RELATIONSHIPS_FILE, [])]

    def add_relationship(self, rel: Relationship) -> None:
        rels = self.store.read_json(config.RELATIONSHIPS_FILE, [])
        rels.append(rel.to_dict())
        self.store.write_json(config.RELATIONSHIPS_FILE, rels)
