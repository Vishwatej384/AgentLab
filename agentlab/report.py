from collections import Counter, defaultdict
import json
from statistics import mean
from pathlib import Path


def rows(path):
    return [
        json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()
    ]


def report(records):
    groups = defaultdict(list)
    for row in records:
        groups[row["model"], row["strategy"]].append(row)
    lines = [
        "| Model | Strategy | Passed | Rate | Mean steps | Mean tokens | Total USD | Failures |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for (model, strategy), group in sorted(groups.items()):
        counts = Counter(r["status"] for r in group)
        n = len(group)
        ok = counts.pop("pass", 0)
        why = ", ".join(f"{k} × {v}" for k, v in counts.most_common())
        steps = mean(r["steps"] for r in group)
        tokens = mean(r["tokens"] for r in group)
        cost = sum(r["cost"] for r in group)
        lines.append(
            f"| {model} | {strategy} | {ok}/{n} | {ok / n:.1%} | {steps:.2f} | {tokens:.1f} | {cost:.5f} | {why or '—'} |"
        )
    return "\n".join(lines)
