from __future__ import annotations

import csv
from pathlib import Path

from analogy.core import ROOT, read_json

BRIEF_DIR = ROOT / "data" / "chart-briefs"


def load_brief(brief_id: str, directory: Path = BRIEF_DIR) -> dict:
    brief = read_json(directory / f"{brief_id}.json")
    rows = list(csv.DictReader((directory / brief["data"]).read_text().splitlines()))
    brief["labels"] = [row["label"] for row in rows]
    brief["values"] = [float(row["value"]) for row in rows]
    brief["x"] = [float(row["x"]) for row in rows] if brief["kind"] == "time" else list(range(len(rows)))
    return brief


def compute_facts(brief: dict) -> dict:
    values, labels = brief["values"], brief["labels"]
    if len(values) < 2:
        raise ValueError("A chart brief needs at least two data points.")
    if min(values) < 0:
        raise ValueError("M-1 routes only support non-negative values.")
    order = sorted(range(len(values)), key=lambda index: -values[index])
    steps = [right - left for left, right in zip(values, values[1:])]
    increasing = all(step > 0 for step in steps)
    decreasing = all(step < 0 for step in steps)
    facts = {
        "kind": brief["kind"],
        "unit": brief["unit"],
        "n": len(values),
        "labels": labels,
        "values": values,
        "max": {"label": labels[order[0]], "value": values[order[0]]},
        "min": {"label": labels[order[-1]], "value": values[order[-1]]},
        "max_over_min": round(values[order[0]] / values[order[-1]], 2) if values[order[-1]] > 0 else None,
        "rank_desc": [labels[index] for index in order],
    }
    if brief["kind"] == "time":
        facts.update(
            monotonic="increasing" if increasing else "decreasing" if decreasing else "mixed",
            first_to_last_fold=round(values[-1] / values[0], 2) if values[0] > 0 else None,
            accelerating=increasing and steps[-1] > steps[0],
            insight_type="trend_increase" if values[-1] > values[0] else "trend_decrease",
        )
    else:
        second = values[order[1]]
        facts.update(
            leader_over_second=round(values[order[0]] / second, 2) if second > 0 else None,
            insight_type="comparison_outlier" if second > 0 and values[order[0]] / second >= 2 else "comparison",
        )
    return facts
