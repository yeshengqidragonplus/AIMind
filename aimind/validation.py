"""Rule engine behind `check` / `lint`. Mechanical, no AI.

Judgement (is this summary good? is this tag objective?) belongs to the driving
LLM; these rules only enforce what can be checked without thinking.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from difflib import SequenceMatcher

from . import config
from .models import COLLECTION_RE, RELATIONSHIP_TYPES, TAG_RE, Card, Relationship, VocabEntry


@dataclass
class Problem:
    scope: str  # resource id, or "catalog" for sweep-level problems
    rule: str
    message: str

    def to_dict(self) -> dict:
        return asdict(self)


def near_duplicate(a: str, b: str) -> bool:
    """Fuzzy heuristic: do two tag/collection names look like the same concept?

    Catches `winged` vs `has_wings`, `wings` vs `has_wings`, `fly` vs `can_fly`.
    Deliberately does NOT flag two tags that merely share an identical token
    (`unity_component` vs `godot_component` are legitimately distinct).
    """
    if a == b:
        return False
    na, nb = a.replace("_", ""), b.replace("_", "")
    if na == nb or na in nb or nb in na:
        return True
    if SequenceMatcher(None, na, nb).ratio() >= config.NEAR_DUP_RATIO:
        return True
    for x in a.split("_"):
        for y in b.split("_"):
            if x == y:
                continue
            prefix = config.NEAR_DUP_PREFIX
            if len(x) >= prefix and len(y) >= prefix and x[:prefix] == y[:prefix]:
                return True
            if (
                len(x) >= config.NEAR_DUP_MIN_TOKEN
                and len(y) >= config.NEAR_DUP_MIN_TOKEN
                and SequenceMatcher(None, x, y).ratio() >= config.NEAR_DUP_RATIO
            ):
                return True
    return False


def check_card(card: Card, vocab_names: set[str], pointer_ok: bool) -> list[Problem]:
    problems: list[Problem] = []

    def fail(rule: str, message: str) -> None:
        problems.append(Problem(card.id, rule, message))

    if not card.summary.strip():
        fail("summary-empty", "summary must be non-empty")
    if not card.keywords:
        fail("keywords-missing", "at least one keyword required")
    if not card.attributes:
        fail("tags-missing", "at least one tag required")
    for tag in card.attributes:
        if not TAG_RE.match(tag):
            fail("tag-format", f"bad tag format: {tag} (lowercase snake_case)")
        elif tag not in vocab_names:
            similar = sorted(v for v in vocab_names if near_duplicate(tag, v))
            hint = f" — similar existing: {', '.join(similar)}" if similar else ""
            fail(
                "tag-not-declared",
                f"tag not in vocabulary: {tag} (aimind tags declare {tag}){hint}",
            )
    for coll in card.collections:
        if not COLLECTION_RE.match(coll):
            fail("collection-format", f"bad collection path: {coll} (domain/subdomain)")
    if not pointer_ok:
        fail("pointer-missing", f"pointer does not resolve: {card.pointer}")
    return problems


def check_catalog(
    vocab: list[VocabEntry],
    relationships: list[Relationship],
    endpoints: set[str],
) -> list[Problem]:
    problems: list[Problem] = []
    names = [e.name for e in vocab]
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            if near_duplicate(a, b):
                problems.append(
                    Problem(
                        "catalog",
                        "vocab-near-duplicate",
                        f"tags look alike: {a} / {b} — merge them or keep both deliberately",
                    )
                )
    for rel in relationships:
        edge = f"{rel.src} -[{rel.type}]-> {rel.dst}"
        if rel.type not in RELATIONSHIP_TYPES:
            problems.append(Problem("catalog", "relationship-type", f"bad type: {edge}"))
        for end in (rel.src, rel.dst):
            if end not in endpoints:
                problems.append(
                    Problem("catalog", "relationship-endpoint", f"dangling endpoint {end}: {edge}")
                )
    return problems
