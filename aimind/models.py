"""Schema: resource cards, relationships, vocabulary.

Cards are stored as markdown files with a JSON front-matter block:

    ---
    { ...card fields except summary... }
    ---
    <summary text>
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field

TAG_RE = re.compile(r"^[a-z一-鿿][a-z0-9_一-鿿]*$")
COLLECTION_RE = re.compile(r"^[a-z0-9_一-鿿]+(/[a-z0-9_一-鿿]+)*$")
RELATIONSHIP_TYPES = ("hierarchy", "correspondence", "derived-from", "related")

FRONTMATTER_DELIM = "---"


@dataclass
class Card:
    id: str
    kind: str
    pointer: str
    summary: str
    keywords: list[str]
    attributes: list[str]
    collections: list[str] = field(default_factory=list)
    source: str = ""
    created_at: str = ""

    def effective_collections(self) -> set[str]:
        """Derived membership (one collection per tag) plus explicit placements."""
        return set(self.attributes) | set(self.collections)

    def to_markdown(self) -> str:
        meta = asdict(self)
        summary = meta.pop("summary")
        return (
            f"{FRONTMATTER_DELIM}\n"
            f"{json.dumps(meta, ensure_ascii=False, indent=2)}\n"
            f"{FRONTMATTER_DELIM}\n"
            f"{summary}\n"
        )

    @classmethod
    def from_markdown(cls, text: str) -> Card:
        stripped = text.strip()
        if not stripped.startswith(FRONTMATTER_DELIM):
            raise ValueError("card has no front-matter block")
        _, meta_block, body = stripped.split(FRONTMATTER_DELIM, 2)
        meta = json.loads(meta_block)
        return cls(summary=body.strip(), **meta)


@dataclass
class Relationship:
    src: str
    dst: str
    type: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class VocabEntry:
    name: str
    description: str = ""
    synonyms: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "resource"
