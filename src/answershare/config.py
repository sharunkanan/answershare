"""Load and validate an answershare project file."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


class ConfigError(ValueError):
    """Raised when a project file is missing fields or has wrong types."""


@dataclass(frozen=True)
class Entity:
    name: str
    domain: str | None = None
    aliases: tuple[str, ...] = ()

    @property
    def terms(self) -> tuple[str, ...]:
        """Every string that counts as a mention of this entity."""
        terms = [self.name, *self.aliases]
        if self.domain:
            terms.append(self.domain)
        seen: dict[str, None] = {}
        for term in terms:
            cleaned = term.strip()
            if cleaned and cleaned.lower() not in {t.lower() for t in seen}:
                seen[cleaned] = None
        return tuple(seen)


@dataclass(frozen=True)
class ProviderConfig:
    type: str
    model: str
    web_search: bool = False
    base_url: str | None = None
    api_key_env: str = "OPENAI_API_KEY"
    answers_file: str | None = None
    label: str | None = None

    @property
    def id(self) -> str:
        return self.label or f"{self.type}:{self.model}"


@dataclass(frozen=True)
class Project:
    brand: Entity
    competitors: tuple[Entity, ...]
    prompts: tuple[str, ...]
    providers: tuple[ProviderConfig, ...]
    runs: int = 1
    base_dir: Path = field(default_factory=Path.cwd)

    @property
    def entities(self) -> tuple[Entity, ...]:
        return (self.brand, *self.competitors)


PROVIDER_TYPES = {"openai", "openai_compatible", "mock"}


def _entity(raw: Any, where: str) -> Entity:
    if isinstance(raw, str):
        return Entity(name=raw)
    if not isinstance(raw, dict) or not raw.get("name"):
        raise ConfigError(f"{where}: needs a 'name'")
    aliases = raw.get("aliases") or []
    if not isinstance(aliases, list):
        raise ConfigError(f"{where}.aliases: must be a list")
    return Entity(
        name=str(raw["name"]),
        domain=_clean_domain(raw.get("domain")),
        aliases=tuple(str(a) for a in aliases),
    )


def _clean_domain(domain: Any) -> str | None:
    if not domain:
        return None
    value = str(domain).strip().lower()
    for prefix in ("https://", "http://"):
        if value.startswith(prefix):
            value = value[len(prefix):]
    value = value.split("/")[0]
    return value.removeprefix("www.") or None


def _provider(raw: Any, index: int) -> ProviderConfig:
    where = f"providers[{index}]"
    if not isinstance(raw, dict):
        raise ConfigError(f"{where}: must be a mapping")
    ptype = raw.get("type")
    if ptype not in PROVIDER_TYPES:
        raise ConfigError(f"{where}.type: must be one of {sorted(PROVIDER_TYPES)}")
    model = raw.get("model") or ("mock" if ptype == "mock" else None)
    if not model:
        raise ConfigError(f"{where}.model: required")
    if ptype == "openai_compatible" and not raw.get("base_url"):
        raise ConfigError(f"{where}.base_url: required for openai_compatible")
    if ptype == "mock" and not raw.get("answers_file"):
        raise ConfigError(f"{where}.answers_file: required for mock")
    return ProviderConfig(
        type=ptype,
        model=str(model),
        web_search=bool(raw.get("web_search", False)),
        base_url=raw.get("base_url"),
        api_key_env=str(raw.get("api_key_env", "OPENAI_API_KEY")),
        answers_file=raw.get("answers_file"),
        label=raw.get("label"),
    )


def parse_project(data: dict[str, Any], base_dir: Path) -> Project:
    if not isinstance(data, dict):
        raise ConfigError("project file must be a YAML mapping")
    if "brand" not in data:
        raise ConfigError("'brand' is required")
    brand = _entity(data["brand"], "brand")

    competitors_raw = data.get("competitors") or []
    if not isinstance(competitors_raw, list):
        raise ConfigError("'competitors' must be a list")
    competitors = tuple(_entity(c, f"competitors[{i}]") for i, c in enumerate(competitors_raw))

    prompts_raw = data.get("prompts") or []
    if not isinstance(prompts_raw, list) or not prompts_raw:
        raise ConfigError("'prompts' must be a non-empty list")
    prompts = tuple(str(p).strip() for p in prompts_raw if str(p).strip())

    providers_raw = data.get("providers") or []
    if not isinstance(providers_raw, list) or not providers_raw:
        raise ConfigError("'providers' must be a non-empty list")
    providers = tuple(_provider(p, i) for i, p in enumerate(providers_raw))
    ids = [p.id for p in providers]
    if len(set(ids)) != len(ids):
        raise ConfigError("two providers share an id; give one a 'label'")

    runs = data.get("runs", 1)
    if not isinstance(runs, int) or runs < 1:
        raise ConfigError("'runs' must be a positive integer")

    return Project(brand, competitors, prompts, providers, runs, base_dir)


def load_project(path: str | Path) -> Project:
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"no project file at {path}")
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return parse_project(data, path.parent.resolve())
