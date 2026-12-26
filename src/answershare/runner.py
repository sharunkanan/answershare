"""Ask every prompt, on every provider, for every run. Cache the answers."""

from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from .analysis import analyze, cited_entities
from .config import Project
from .providers import Answer, Provider, ProviderError, build_provider


@dataclass
class Observation:
    prompt: str
    provider: str
    run: int
    text: str = ""
    citations: list[str] = field(default_factory=list)
    ranks: dict[str, int] = field(default_factory=dict)  # entity -> rank in this answer
    cited: list[str] = field(default_factory=list)  # entities whose site was cited
    error: str | None = None
    cached: bool = False

    @property
    def ok(self) -> bool:
        return self.error is None


class AnswerCache:
    """Append-only JSONL cache so reruns don't pay for the same answer twice."""

    def __init__(self, path: Path | None):
        self.path = path
        self.items: dict[str, dict] = {}
        if path and path.is_file():
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    row = json.loads(line)
                    self.items[row["key"]] = row

    @staticmethod
    def key(provider_id: str, prompt: str, run: int, web_search: bool) -> str:
        raw = json.dumps([provider_id, prompt, run, web_search])
        return hashlib.sha256(raw.encode()).hexdigest()

    def get(self, key: str) -> Answer | None:
        row = self.items.get(key)
        return Answer(row["text"], row["citations"]) if row else None

    def put(self, key: str, answer: Answer) -> None:
        row = {"key": key, "text": answer.text, "citations": answer.citations}
        self.items[key] = row
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")


def run_project(
    project: Project,
    cache: AnswerCache | None = None,
    workers: int = 4,
    providers: dict[str, Provider] | None = None,
    on_progress: Callable[[Observation], None] | None = None,
) -> list[Observation]:
    cache = cache or AnswerCache(None)
    providers = providers or {
        cfg.id: build_provider(cfg, project.base_dir) for cfg in project.providers
    }
    web = {cfg.id: cfg.web_search for cfg in project.providers}

    jobs = [
        (pid, prompt, run)
        for pid in providers
        for prompt in project.prompts
        for run in range(project.runs)
    ]

    def one(job: tuple[str, str, int]) -> Observation:
        pid, prompt, run = job
        obs = Observation(prompt=prompt, provider=pid, run=run)
        key = AnswerCache.key(pid, prompt, run, web.get(pid, False))
        answer = cache.get(key)
        if answer is not None:
            obs.cached = True
        else:
            try:
                answer = providers[pid].ask(prompt, run)
            except ProviderError as exc:
                obs.error = str(exc)
                return obs
            cache.put(key, answer)
        obs.text, obs.citations = answer.text, answer.citations
        obs.ranks = {m.entity: m.rank for m in analyze(answer.text, answer.citations, project.entities)}
        obs.cited = sorted(cited_entities(answer.citations, project.entities))
        return obs

    results: list[Observation] = []
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        for obs in pool.map(one, jobs):
            results.append(obs)
            if on_progress:
                on_progress(obs)
    return results


def observations_to_json(observations: list[Observation]) -> list[dict]:
    return [asdict(o) for o in observations]
