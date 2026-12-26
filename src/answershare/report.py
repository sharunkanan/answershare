"""Render a Report to the terminal, Markdown and JSON."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from rich.console import Console
from rich.table import Table

from .runner import Observation, observations_to_json
from .scoring import WEIGHTS, Report


def pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def headline(report: Report) -> str:
    brand = report.brand_score
    line = f"{brand.name} visibility score: {brand.visibility:.0f}/100"
    top = report.top_competitor
    if top and top.visibility > brand.visibility:
        line += f". {top.name} leads at {top.visibility:.0f}/100."
    elif top:
        line += f". Nearest competitor: {top.name} at {top.visibility:.0f}/100."
    return line


def print_report(report: Report, console: Console | None = None) -> None:
    console = console or Console()
    console.print()
    console.print(f"[bold]{headline(report)}[/bold]")
    console.print(f"Based on {report.answers} answers.\n")

    table = Table(show_header=True, header_style="bold")
    for col in ("Entity", "Score", "Mentioned", "Named first", "Cited", "Share of voice"):
        table.add_column(col, justify="left" if col == "Entity" else "right")
    for s in report.scores:
        name = f"{s.name} (you)" if s.is_brand else s.name
        table.add_row(
            name,
            f"{s.visibility:.0f}",
            pct(s.mention_rate),
            f"{s.first_place}/{s.answers}",
            pct(s.citation_rate),
            pct(s.share_of_voice),
        )
    console.print(table)

    gaps = report.gaps
    if gaps:
        console.print(f"\n[bold]Gaps:[/bold] {len(gaps)} prompt(s) where a competitor appears and you don't")
        for prompt, rivals in gaps:
            console.print(f"  - {prompt}  [dim]({', '.join(rivals)})[/dim]")
    if report.errors:
        console.print(f"\n[yellow]{len(report.errors)} request(s) failed.[/yellow] First: {report.errors[0]}")


def to_markdown(report: Report) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"# AI answer visibility: {report.brand}",
        "",
        f"Generated {stamp} from {report.answers} answers.",
        "",
        f"**{headline(report)}**",
        "",
        "| Entity | Score | Mentioned | Named first | Cited | Share of voice |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for s in report.scores:
        name = f"{s.name} (you)" if s.is_brand else s.name
        lines.append(
            f"| {name} | {s.visibility:.0f} | {pct(s.mention_rate)} | "
            f"{s.first_place}/{s.answers} | {pct(s.citation_rate)} | {pct(s.share_of_voice)} |"
        )

    lines += ["", "## By prompt", ""]
    names = [s.name for s in report.scores]
    lines.append("| Prompt | " + " | ".join(names) + " |")
    lines.append("|---|" + "---:|" * len(names))
    for row in report.prompts:
        cells = [pct(row.rates.get(n, 0)) for n in names]
        prompt = row.prompt.replace("|", "\\|")
        lines.append(f"| {prompt} | " + " | ".join(cells) + " |")

    gaps = report.gaps
    lines += ["", "## Gaps", ""]
    if gaps:
        for prompt, rivals in gaps:
            lines.append(f"- {prompt} ({', '.join(rivals)} named, you are not)")
    else:
        lines.append("None. You appear in every prompt where a competitor appears.")

    w = WEIGHTS
    lines += [
        "",
        "## How the score works",
        "",
        f"Score = 100 x ({w['mention']} x mention rate + {w['rank']} x rank score "
        f"+ {w['citation']} x citation rate). Rank score averages 1/rank across all answers, "
        "so being named first counts more than being named fourth.",
    ]
    if report.errors:
        lines += ["", f"{len(report.errors)} request(s) failed and are excluded."]
    return "\n".join(lines) + "\n"


def to_json(report: Report, observations: list[Observation]) -> str:
    payload = {
        "brand": report.brand,
        "answers": report.answers,
        "headline": headline(report),
        "scores": [
            {
                "name": s.name,
                "is_brand": s.is_brand,
                "visibility": round(s.visibility, 2),
                "mention_rate": round(s.mention_rate, 4),
                "rank_score": round(s.rank_score, 4),
                "citation_rate": round(s.citation_rate, 4),
                "share_of_voice": round(s.share_of_voice, 4),
                "named_first": s.first_place,
            }
            for s in report.scores
        ],
        "prompts": [{"prompt": r.prompt, "answers": r.answers, "mention_rates": r.rates} for r in report.prompts],
        "gaps": [{"prompt": p, "competitors": c} for p, c in report.gaps],
        "errors": report.errors,
        "observations": observations_to_json(observations),
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)
