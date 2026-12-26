"""Find which entities an answer mentions, in what order, and which it cites."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import urlparse

from .config import Entity


@dataclass(frozen=True)
class Mention:
    entity: str
    position: int  # character offset of the first mention
    rank: int  # 1 = first entity named in the answer
    cited: bool


@lru_cache(maxsize=512)
def _pattern(term: str) -> re.Pattern[str]:
    # Lookarounds instead of \b so names like "C++" or "Monday.com" still match whole.
    return re.compile(rf"(?<![\w]){re.escape(term)}(?![\w])", re.IGNORECASE)


def first_position(text: str, entity: Entity) -> int | None:
    positions = [m.start() for term in entity.terms if (m := _pattern(term).search(text))]
    return min(positions) if positions else None


def host_of(url: str) -> str:
    host = urlparse(url if "://" in url else f"https://{url}").hostname or ""
    return host.lower().removeprefix("www.")


def is_cited(citations: list[str], entity: Entity) -> bool:
    if not entity.domain:
        return False
    domain = entity.domain
    for url in citations:
        host = host_of(url)
        if host == domain or host.endswith("." + domain):
            return True
    return False


def analyze(text: str, citations: list[str], entities: tuple[Entity, ...]) -> list[Mention]:
    """Return one Mention per entity that the answer names, ordered by rank."""
    found: list[tuple[int, Entity]] = []
    for entity in entities:
        pos = first_position(text, entity)
        if pos is not None:
            found.append((pos, entity))
    found.sort(key=lambda pair: pair[0])
    return [
        Mention(entity=e.name, position=pos, rank=i + 1, cited=is_cited(citations, e))
        for i, (pos, e) in enumerate(found)
    ]


def cited_entities(citations: list[str], entities: tuple[Entity, ...]) -> set[str]:
    """Every entity whose site appears in the citations, named in the text or not."""
    return {e.name for e in entities if is_cited(citations, e)}
