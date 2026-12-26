"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from importlib import resources
from pathlib import Path

from rich.console import Console

from . import __version__
from .config import ConfigError, load_project
from .providers import ProviderError
from .report import print_report, to_json, to_markdown
from .runner import AnswerCache, run_project
from .scoring import score

STARTER = """\
# answershare project file. Docs: https://github.com/kanessharun-sudo/answershare
brand:
  name: Your Brand
  domain: yourbrand.com
  aliases: []            # other names people use for you

competitors:
  - name: Competitor One
    domain: competitorone.com
  - name: Competitor Two
    domain: competitortwo.com

# Write prompts the way your buyers ask an assistant. Don't name yourself.
prompts:
  - What is the best tool for <your category> for small teams?
  - Which <your category> tools do agencies recommend?
  - <Competitor One> alternatives

providers:
  - type: openai
    model: gpt-5-mini     # any model your API key can use
    web_search: true      # answers with live search and citations

runs: 3                   # answers vary; more runs give a steadier score
"""

console = Console()


def cmd_init(args: argparse.Namespace) -> int:
    path = Path(args.path)
    if path.exists() and not args.force:
        console.print(f"[red]{path} already exists.[/red] Use --force to overwrite.")
        return 1
    path.write_text(STARTER, encoding="utf-8")
    console.print(f"Wrote {path}. Edit it, set OPENAI_API_KEY, then run: answershare run {path}")
    return 0


def _execute(project, args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cache = AnswerCache(None if args.no_cache else out_dir / "cache.jsonl")

    total = len(project.prompts) * project.runs * len(project.providers)
    done = 0

    def progress(_obs) -> None:
        nonlocal done
        done += 1
        if not args.quiet:
            console.print(f"[dim]  {done}/{total} answers[/dim]", end="\r")

    try:
        observations = run_project(project, cache=cache, workers=args.workers, on_progress=progress)
    except ProviderError as exc:
        console.print(f"[red]{exc}[/red]")
        return 1
    report = score(project, observations)

    if report.answers == 0:
        console.print(f"\n[red]Every request failed.[/red] {report.errors[0] if report.errors else ''}")
        return 2

    print_report(report, console)
    (out_dir / "report.md").write_text(to_markdown(report), encoding="utf-8")
    (out_dir / "report.json").write_text(to_json(report, observations), encoding="utf-8")
    console.print(f"\nSaved {out_dir / 'report.md'} and {out_dir / 'report.json'}")

    if args.fail_under is not None and report.brand_score.visibility < args.fail_under:
        console.print(f"[red]Score is below --fail-under {args.fail_under}.[/red]")
        return 3
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    try:
        project = load_project(args.project)
    except ConfigError as exc:
        console.print(f"[red]Config error:[/red] {exc}")
        return 1
    if args.runs:
        project = replace(project, runs=args.runs)
    return _execute(project, args)


def cmd_demo(args: argparse.Namespace) -> int:
    demo_dir = resources.files("answershare") / "demo"
    with resources.as_file(demo_dir) as path:
        project = load_project(Path(path) / "demo.yaml")
        args.no_cache = True
        console.print("[dim]Demo: stored answers, no API key needed.[/dim]")
        return _execute(project, args)


def _run_flags(p: argparse.ArgumentParser) -> None:
    p.add_argument("--out-dir", default="answershare-out", help="where reports and the cache go")
    p.add_argument("--workers", type=int, default=4, help="parallel requests (default 4)")
    p.add_argument("--no-cache", action="store_true", help="ignore and don't write cached answers")
    p.add_argument("--fail-under", type=float, help="exit 3 when the brand score is below this")
    p.add_argument("-q", "--quiet", action="store_true", help="no progress counter")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="answershare",
        description="Measure how often AI assistants mention and cite your brand versus competitors.",
    )
    parser.add_argument("--version", action="version", version=f"answershare {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="write a starter project file")
    p_init.add_argument("path", nargs="?", default="answershare.yaml")
    p_init.add_argument("--force", action="store_true")
    p_init.set_defaults(func=cmd_init)

    p_run = sub.add_parser("run", help="ask the prompts and score the answers")
    p_run.add_argument("project", nargs="?", default="answershare.yaml")
    p_run.add_argument("--runs", type=int, help="override runs per prompt")
    _run_flags(p_run)
    p_run.set_defaults(func=cmd_run)

    p_demo = sub.add_parser("demo", help="run on stored answers, no API key needed")
    _run_flags(p_demo)
    p_demo.set_defaults(func=cmd_demo)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
