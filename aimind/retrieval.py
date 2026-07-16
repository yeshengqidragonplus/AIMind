"""The three-tier funnel: collection locate → keyword hit on cards → full-content scan.

Solve as high as possible; the scan tier only runs when asked (--scan) and only
for resources whose raw content is readable text — for images/binaries the card
is the only searchable surface.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .models import Card


@dataclass
class Hit:
    card: Card
    score: float
    matched: list[str]

    def to_dict(self) -> dict:
        return {
            "id": self.card.id,
            "kind": self.card.kind,
            "pointer": self.card.pointer,
            "summary": self.card.summary,
            "keywords": self.card.keywords,
            "attributes": self.card.attributes,
            "collections": sorted(self.card.effective_collections()),
            "source": self.card.source,
            "created_at": self.card.created_at,
            "score": self.score,
            "matched": self.matched,
        }


def _in_collection(query: str, effective: set[str]) -> bool:
    return any(c == query or c.startswith(query + "/") for c in effective)


def recall(
    cards: list[Card],
    *,
    collections: list[str],
    tags: list[str],
    keywords: list[str],
    scan: bool,
    k: int,
    hotness: dict[str, int],
    read_text: Callable[[Card], str | None],
) -> list[Hit]:
    hits: list[Hit] = []
    for card in cards:
        effective = card.effective_collections()
        if collections and not all(_in_collection(c, effective) for c in collections):
            continue
        if tags and not all(t in card.attributes for t in tags):
            continue

        score = 0.0
        matched: list[str] = []
        if keywords:
            card_keywords = [kw.lower() for kw in card.keywords]
            summary = card.summary.lower()
            content: str | None = None
            content_loaded = False
            for query in keywords:
                q = query.lower()
                if any(q in kw or kw in q for kw in card_keywords):
                    score += 2.0
                    matched.append(f"keyword:{query}")
                elif q in summary:
                    score += 1.0
                    matched.append(f"summary:{query}")
                elif scan:
                    if not content_loaded:
                        content = read_text(card)
                        content_loaded = True
                    if content and q in content.lower():
                        score += 0.5
                        matched.append(f"content:{query}")
            if not matched:
                continue
        hits.append(Hit(card, score, matched))

    hits.sort(key=lambda h: h.card.created_at, reverse=True)
    hits.sort(key=lambda h: (h.score, hotness.get(h.card.id, 0)), reverse=True)
    return hits[:k]
