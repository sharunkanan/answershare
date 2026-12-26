"""Model providers. Each one turns a prompt into an Answer."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from .config import ProviderConfig

URL_RE = re.compile(r"https?://[^\s)\]>\"'<]+")


@dataclass
class Answer:
    text: str
    citations: list[str] = field(default_factory=list)


class Provider(Protocol):
    id: str

    def ask(self, prompt: str, run: int) -> Answer: ...


class ProviderError(RuntimeError):
    """A provider failed to answer."""


def urls_in(text: str) -> list[str]:
    return [u.rstrip(".,;:") for u in URL_RE.findall(text)]


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def citations_from_response(response: Any) -> list[str]:
    """Collect url_citation annotations from a Responses API result."""
    urls: list[str] = []
    for item in _get(response, "output", None) or []:
        if _get(item, "type") != "message":
            continue
        for part in _get(item, "content", None) or []:
            for note in _get(part, "annotations", None) or []:
                if _get(note, "type") == "url_citation" and _get(note, "url"):
                    urls.append(_get(note, "url"))
    return urls


def _api_key(cfg: ProviderConfig) -> str:
    key = os.environ.get(cfg.api_key_env)
    if not key:
        raise ProviderError(f"{cfg.id}: set the {cfg.api_key_env} environment variable")
    return key


class OpenAIProvider:
    """OpenAI Responses API, with optional web search for cited answers."""

    def __init__(self, cfg: ProviderConfig, client: Any = None):
        self.cfg = cfg
        self.id = cfg.id
        if client is None:
            from openai import OpenAI

            client = OpenAI(api_key=_api_key(cfg), base_url=cfg.base_url)
        self.client = client

    def ask(self, prompt: str, run: int) -> Answer:
        kwargs: dict[str, Any] = {"model": self.cfg.model, "input": prompt}
        if self.cfg.web_search:
            kwargs["tools"] = [{"type": "web_search"}]
        try:
            response = self.client.responses.create(**kwargs)
        except Exception as exc:  # SDK raises many types; report them uniformly
            raise ProviderError(f"{self.id}: {exc}") from exc
        text = _get(response, "output_text", "") or ""
        citations = citations_from_response(response) or urls_in(text)
        return Answer(text=text, citations=citations)


class OpenAICompatibleProvider:
    """Any Chat Completions endpoint: OpenRouter, Ollama, vLLM, LM Studio."""

    def __init__(self, cfg: ProviderConfig, client: Any = None):
        self.cfg = cfg
        self.id = cfg.id
        if client is None:
            from openai import OpenAI

            key = os.environ.get(cfg.api_key_env) or "not-needed"
            client = OpenAI(api_key=key, base_url=cfg.base_url)
        self.client = client

    def ask(self, prompt: str, run: int) -> Answer:
        try:
            response = self.client.chat.completions.create(
                model=self.cfg.model,
                messages=[{"role": "user", "content": prompt}],
            )
        except Exception as exc:
            raise ProviderError(f"{self.id}: {exc}") from exc
        text = response.choices[0].message.content or ""
        return Answer(text=text, citations=urls_in(text))


class MockProvider:
    """Replays stored answers. Used by the demo and the tests."""

    def __init__(self, cfg: ProviderConfig, base_dir: Path):
        self.cfg = cfg
        self.id = cfg.id
        path = Path(cfg.answers_file or "")
        if not path.is_absolute():
            path = base_dir / path
        with path.open(encoding="utf-8") as fh:
            self.answers: dict[str, list[Any]] = json.load(fh)

    def ask(self, prompt: str, run: int) -> Answer:
        options = self.answers.get(prompt)
        if not options:
            raise ProviderError(f"{self.id}: no stored answer for prompt {prompt!r}")
        item = options[run % len(options)]
        if isinstance(item, str):
            return Answer(text=item, citations=urls_in(item))
        return Answer(text=item.get("text", ""), citations=list(item.get("citations", [])))


def build_provider(cfg: ProviderConfig, base_dir: Path) -> Provider:
    if cfg.type == "openai":
        return OpenAIProvider(cfg)
    if cfg.type == "openai_compatible":
        return OpenAICompatibleProvider(cfg)
    if cfg.type == "mock":
        return MockProvider(cfg, base_dir)
    raise ProviderError(f"unknown provider type {cfg.type!r}")
