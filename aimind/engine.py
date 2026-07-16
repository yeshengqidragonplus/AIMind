"""Orchestration: ingest, recall, maintenance entrypoints.

The engine mutates the KB and records history; every successful mutation is one
commit. A resource is "done" only when check passes — failing adds/edits leave
the working tree dirty for the driving LLM to fix via `edit`, then re-check.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from . import config, retrieval, validation
from .catalog import Catalog
from .models import RELATIONSHIP_TYPES, TAG_RE, Card, Relationship, VocabEntry, slugify
from .store.base import ResourceStore
from .validation import Problem


class EngineError(Exception):
    pass


TEXT_SUFFIXES = {
    ".md",
    ".txt",
    ".rst",
    ".html",
    ".htm",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".csv",
    ".py",
    ".js",
    ".ts",
    ".java",
    ".c",
    ".cpp",
    ".h",
    ".sh",
}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp"}


def _infer_kind(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in TEXT_SUFFIXES:
        return "text"
    if suffix in IMAGE_SUFFIXES:
        return "image"
    return "doc"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Engine:
    def __init__(self, store: ResourceStore):
        self.store = store
        self.catalog = Catalog(store)

    # -- plumbing ------------------------------------------------------------

    def _require(self) -> None:
        if not self.store.exists():
            raise EngineError(f"not a knowledge base: {self.store.root} (run: aimind init)")

    def _load(self, rid: str) -> Card:
        try:
            return Card.from_markdown(self.store.read_card(rid))
        except KeyError:
            raise EngineError(f"unknown resource: {rid}") from None

    def cards(self) -> list[Card]:
        return [self._load(rid) for rid in self.store.list_card_ids()]

    def _unique_id(self, name: str) -> str:
        base = slugify(name)
        taken = set(self.store.list_card_ids())
        rid, n = base, 1
        while rid in taken:
            n += 1
            rid = f"{base}-{n}"
        return rid

    def _check_card(self, card: Card) -> list[Problem]:
        pointer_ok = self.store.resolve(card.pointer).is_file()
        return validation.check_card(card, self.catalog.vocab_names(), pointer_ok)

    def _endpoints(self, cards: list[Card]) -> set[str]:
        endpoints = set(self.catalog.vocab_names())
        for card in cards:
            endpoints.add(card.id)
            endpoints |= card.effective_collections()
        return endpoints

    def _read_text(self, card: Card) -> str | None:
        path = self.store.resolve(card.pointer)
        if not path.is_file():
            return None
        try:
            return path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            return None

    # -- commands ----------------------------------------------------------------

    def init_kb(self) -> None:
        self.store.init_kb()

    def add(
        self,
        path: Path,
        *,
        summary: str,
        keywords: list[str],
        tags: list[str],
        collections: list[str],
        source: str = "",
    ) -> tuple[str, list[Problem]]:
        self._require()
        rid = self._unique_id(path.stem)
        pointer = self.store.import_resource(path, rid)
        card = Card(
            id=rid,
            kind=_infer_kind(path),
            pointer=pointer,
            summary=summary,
            keywords=keywords,
            attributes=tags,
            collections=collections,
            source=source,
            created_at=_now(),
        )
        self.store.write_card(rid, card.to_markdown())
        problems = self._check_card(card)
        if not problems:
            self.store.commit(f"add {rid}")
        return rid, problems

    def edit(
        self,
        rid: str,
        *,
        add_tags: list[str] = (),
        rm_tags: list[str] = (),
        summary: str | None = None,
        keywords: list[str] | None = None,
        add_collections: list[str] = (),
        rm_collections: list[str] = (),
        source: str | None = None,
    ) -> list[Problem]:
        self._require()
        card = self._load(rid)
        for tag in add_tags:
            if tag not in card.attributes:
                card.attributes.append(tag)
        card.attributes = [t for t in card.attributes if t not in set(rm_tags)]
        for coll in add_collections:
            if coll not in card.collections:
                card.collections.append(coll)
        card.collections = [c for c in card.collections if c not in set(rm_collections)]
        if summary is not None:
            card.summary = summary
        if keywords is not None:
            card.keywords = keywords
        if source is not None:
            card.source = source
        self.store.write_card(rid, card.to_markdown())
        problems = self._check_card(card)
        if not problems:
            self.store.commit(f"edit {rid}")
        return problems

    def check(self, rid: str | None = None) -> list[Problem]:
        self._require()
        if rid is not None:
            return self._check_card(self._load(rid))
        cards = self.cards()
        problems: list[Problem] = []
        for card in cards:
            problems.extend(self._check_card(card))
        problems.extend(
            validation.check_catalog(
                self.catalog.vocabulary(),
                self.catalog.relationships(),
                self._endpoints(cards),
            )
        )
        return problems

    def declare_tag(
        self, name: str, *, description: str = "", synonyms: list[str] = (), force: bool = False
    ) -> None:
        self._require()
        if not TAG_RE.match(name):
            raise EngineError(f"bad tag format: {name} (lowercase snake_case)")
        existing = self.catalog.vocab_names()
        if name in existing:
            raise EngineError(f"already declared: {name}")
        if not force:
            similar = sorted(v for v in existing if validation.near_duplicate(name, v))
            if similar:
                raise EngineError(
                    f"near-duplicate of existing: {', '.join(similar)} "
                    f"(reuse one of those, or --force to declare anyway)"
                )
        self.catalog.declare(
            VocabEntry(name=name, description=description, synonyms=list(synonyms))
        )
        self.store.commit(f"declare tag {name}")

    def link(self, src: str, dst: str, type_: str) -> None:
        self._require()
        if type_ not in RELATIONSHIP_TYPES:
            raise EngineError(f"bad type: {type_} (allowed: {', '.join(RELATIONSHIP_TYPES)})")
        endpoints = self._endpoints(self.cards())
        for end in (src, dst):
            if end not in endpoints:
                raise EngineError(
                    f"unknown endpoint: {end} (not a resource id, tag, or collection)"
                )
        self.catalog.add_relationship(Relationship(src=src, dst=dst, type=type_))
        self.store.commit(f"link {src} -[{type_}]-> {dst}")

    def recall(
        self,
        *,
        collections: list[str] = (),
        tags: list[str] = (),
        keywords: list[str] = (),
        scan: bool = False,
        k: int = config.DEFAULT_K,
    ) -> list[retrieval.Hit]:
        self._require()
        hotness: dict[str, int] = self.store.read_json(config.HOTNESS_FILE, {})
        hits = retrieval.recall(
            self.cards(),
            collections=list(collections),
            tags=list(tags),
            keywords=list(keywords),
            scan=scan,
            k=k,
            hotness=hotness,
            read_text=self._read_text,
        )
        if hits:
            for hit in hits:
                hotness[hit.card.id] = hotness.get(hit.card.id, 0) + 1
            self.store.write_json(config.HOTNESS_FILE, hotness)
        return hits

    def tags_list(self) -> list[dict]:
        self._require()
        usage = Counter(tag for card in self.cards() for tag in card.attributes)
        return [
            {
                "name": entry.name,
                "description": entry.description,
                "synonyms": entry.synonyms,
                "count": usage.get(entry.name, 0),
            }
            for entry in self.catalog.vocabulary()
        ]

    def collections_list(self) -> dict:
        self._require()
        derived: Counter = Counter()
        explicit: Counter = Counter()
        for card in self.cards():
            derived.update(card.attributes)
            explicit.update(card.collections)
        descriptions = {e.name: e.description for e in self.catalog.vocabulary()}
        collections = [
            {
                "name": name,
                "kind": "derived",
                "count": count,
                "description": descriptions.get(name, ""),
            }
            for name, count in sorted(derived.items())
        ] + [
            {"name": name, "kind": "explicit", "count": count, "description": ""}
            for name, count in sorted(explicit.items())
        ]
        relationships = [r.to_dict() for r in self.catalog.relationships()]
        return {"collections": collections, "relationships": relationships}
