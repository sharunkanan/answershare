from pathlib import Path

import pytest

from answershare.config import ConfigError, Entity, parse_project

BASE = {
    "brand": {"name": "Acme", "domain": "https://www.Acme.com/home"},
    "competitors": ["Globex"],
    "prompts": ["best crm?"],
    "providers": [{"type": "openai", "model": "m"}],
}


def test_parses_minimal_project():
    p = parse_project(BASE, Path("."))
    assert p.brand.domain == "acme.com"
    assert p.competitors == (Entity("Globex"),)
    assert p.runs == 1


@pytest.mark.parametrize(
    "patch, message",
    [
        ({"brand": None}, "name"),
        ({"prompts": []}, "prompts"),
        ({"providers": [{"type": "nope", "model": "m"}]}, "type"),
        ({"providers": [{"type": "openai_compatible", "model": "m"}]}, "base_url"),
        ({"runs": 0}, "runs"),
        ({"providers": [{"type": "openai", "model": "m"}, {"type": "openai", "model": "m"}]}, "label"),
    ],
)
def test_rejects_bad_projects(patch, message):
    with pytest.raises(ConfigError, match=message):
        parse_project({**BASE, **patch}, Path("."))


def test_terms_dedupe_case_insensitively():
    assert Entity("Acme", "acme.com", ("ACME", "Acme Inc")).terms == ("Acme", "Acme Inc", "acme.com")
