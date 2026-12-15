"""Verify coverage, totals and paired outcomes for the published guided run."""

from collections import Counter
from itertools import product
from pathlib import Path

from agentlab.guided import STRATEGIES
from agentlab.report import report, rows
from agentlab.tasks import CASES

MODELS = ("Qwen2.5", "Qwen2.5-Coder")


def audit(data):
    expected = set(product(MODELS, STRATEGIES, [c[0] for c in CASES]))
    index = {(r["model"], r["strategy"], r["task"]): r for r in data}
    if set(index) != expected or len(data) != len(expected):
        raise ValueError("missing, duplicate or unexpected row")
    for row in data:
        events = row["events"]
        if row["tokens"] != sum(e.get("tokens", 0) for e in events) or row[
            "steps"
        ] != len(events):
            raise ValueError("accounting mismatch")
        if row["status"] == "pass" and (events[-1]["tool"], events[-1]["result"]) != (
            "tests",
            "passed",
        ):
            raise ValueError("missing verdict")
    print(report(data))
    for model in MODELS:

        def passes(strategy, model=model):
            return {
                r["task"]
                for r in data
                if r["model"] == model
                and r["strategy"] == strategy
                and r["status"] == "pass"
            }

        for other in ("plan", "reflect"):
            print(
                model,
                other,
                "gains",
                sorted(passes(other) - passes("react")),
                "losses",
                sorted(passes("react") - passes(other)),
            )
    print(Counter(r["status"] for r in data))
    print(sum(r["tokens"] for r in data), "total tokens")


if __name__ == "__main__":
    audit(rows(Path(__file__).with_name("guided.jsonl")))
