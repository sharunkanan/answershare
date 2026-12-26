"""Turn observations into per-entity scores and per-prompt gaps.

Visibility score (0-100) = 100 x (0.5 x mention rate + 0.3 x rank score + 0.2 x citation rate)

- mention rate: share of answers that name the entity
- rank score: average of 1/rank over all answers (0 when not named),
  so being named first counts more than being named fourth
- citation rate: share of answers that cite the entity's domain
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .config import Project
from .runner import Observation

WEIGHTS = {"mention": 0.5, "rank": 0.3, "citation": 0.2}


@dataclass
class EntityScore:
    name: str
    is_brand: bool
    answers: int
    mentions: int
    first_place: int
    citations: int
    rank_sum: float  # sum of 1/rank
    share_of_voice: float = 0.0

    @property
    def mention_rate(self) -> float:
        return self.mentions / self.answers if self.answers else 0.0

    @property
    def rank_score(self) -> float:
        return self.rank_sum / self.answers if self.answers else 0.0

    @property
    def citation_rate(self) -> float:
        return self.citations / self.answers if self.answers else 0.0

    @property
    def visibility(self) -> float:
        return 100 * (
            WEIGHTS["mention"] * self.mention_rate
            + WEIGHTS["rank"] * self.rank_score
            + WEIGHTS["citation"] * self.citation_rate
        )


@dataclass
class PromptRow:
    prompt: str
    answers: int
    rates: dict[str, float] = field(default_factory=dict)  # entity -> mention rate

    def gap_against(self, brand: str) -> list[str]:
        """Competitors named in at least one answer to a prompt where the brand never is."""
        if self.rates.get(brand, 0) > 0:
            return []
        return [name for name, rate in self.rates.items() if name != brand and rate > 0]


@dataclass
class Report:
    brand: str
    scores: list[EntityScore]  # brand first, then competitors by visibility
    prompts: list[PromptRow]
    answers: int
    errors: list[str]

    @property
    def brand_score(self) -> EntityScore:
        return self.scores[0]

    @property
    def top_competitor(self) -> EntityScore | None:
        rivals = self.scores[1:]
        return rivals[0] if rivals else None

    @property
    def gaps(self) -> list[tuple[str, list[str]]]:
        return [(row.prompt, g) for row in self.prompts if (g := row.gap_against(self.brand))]


def score(project: Project, observations: list[Observation]) -> Report:
    good = [o for o in observations if o.ok]
    errors = [o.error for o in observations if not o.ok and o.error]
    n = len(good)

    scores: dict[str, EntityScore] = {}
    for entity in project.entities:
        ranks = [o.ranks[entity.name] for o in good if entity.name in o.ranks]
        scores[entity.name] = EntityScore(
            name=entity.name,
            is_brand=entity is project.brand,
            answers=n,
            mentions=len(ranks),
            first_place=sum(1 for r in ranks if r == 1),
            citations=sum(1 for o in good if entity.name in o.cited),
            rank_sum=sum(1 / r for r in ranks),
        )

    total_mentions = sum(s.mentions for s in scores.values())
    for s in scores.values():
        s.share_of_voice = s.mentions / total_mentions if total_mentions else 0.0

    brand = scores[project.brand.name]
    rivals = sorted(
        (s for s in scores.values() if not s.is_brand),
        key=lambda s: (s.visibility, s.mentions),
        reverse=True,
    )

    rows: list[PromptRow] = []
    for prompt in project.prompts:
        answered = [o for o in good if o.prompt == prompt]
        row = PromptRow(prompt=prompt, answers=len(answered))
        for entity in project.entities:
            hits = sum(1 for o in answered if entity.name in o.ranks)
            row.rates[entity.name] = hits / len(answered) if answered else 0.0
        rows.append(row)

    return Report(project.brand.name, [brand, *rivals], rows, n, errors)
