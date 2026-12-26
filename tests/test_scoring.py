from pathlib import Path

import pytest

from answershare.config import parse_project
from answershare.providers import Answer, ProviderError
from answershare.runner import AnswerCache, run_project
from answershare.scoring import score


class Scripted:
    def __init__(self, pid, answers):
        self.id = pid
        self.answers = answers
        self.calls = 0

    def ask(self, prompt, run):
        self.calls += 1
        item = self.answers[prompt][run]
        if isinstance(item, Exception):
            raise item
        return item


def project(runs=1):
    return parse_project(
        {
            "brand": {"name": "Acme", "domain": "acme.com"},
            "competitors": [{"name": "Globex", "domain": "globex.io"}],
            "prompts": ["p1", "p2"],
            "providers": [{"type": "openai", "model": "m", "label": "fake"}],
            "runs": runs,
        },
        Path("."),
    )


def test_scores_and_gaps():
    fake = Scripted(
        "fake",
        {
            "p1": [Answer("Acme then Globex", ["https://acme.com"])],
            "p2": [Answer("Only Globex here", ["https://globex.io"])],
        },
    )
    report = score(project(), run_project(project(), providers={"fake": fake}, workers=1))
    acme, globex = report.scores
    assert acme.name == "Acme" and acme.is_brand
    assert acme.mention_rate == 0.5
    assert acme.rank_score == 0.5  # (1/1 + 0) / 2
    assert acme.citation_rate == 0.5
    assert acme.visibility == pytest.approx(100 * (0.25 + 0.15 + 0.1))
    assert globex.mention_rate == 1.0
    assert globex.rank_score == pytest.approx((1 / 2 + 1) / 2)
    assert acme.share_of_voice == pytest.approx(1 / 3)
    assert report.gaps == [("p2", ["Globex"])]
    assert report.top_competitor.name == "Globex"


def test_failed_answers_are_excluded_and_reported():
    fake = Scripted(
        "fake",
        {"p1": [Answer("Acme", [])], "p2": [ProviderError("rate limited")]},
    )
    report = score(project(), run_project(project(), providers={"fake": fake}, workers=1))
    assert report.answers == 1
    assert report.brand_score.mention_rate == 1.0
    assert report.errors == ["rate limited"]


def test_cache_avoids_second_call(tmp_path):
    fake = Scripted("fake", {"p1": [Answer("Acme", [])], "p2": [Answer("Globex", [])]})
    cache_file = tmp_path / "cache.jsonl"
    run_project(project(), cache=AnswerCache(cache_file), providers={"fake": fake}, workers=1)
    assert fake.calls == 2
    obs = run_project(project(), cache=AnswerCache(cache_file), providers={"fake": fake}, workers=1)
    assert fake.calls == 2
    assert all(o.cached for o in obs)
