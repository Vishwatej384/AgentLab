import argparse
import difflib
import shlex
import sys
import uuid
from pathlib import Path

from .benchmark import benchmark
from .context import Memory
from .guided import STRATEGIES, evaluate
from .model import Chat
from .report import report, rows
from .runtime import Limits, solve
from .sandbox import IMAGE
from .tools import Repo, snapshot


def main():
    parser = argparse.ArgumentParser(prog="agentlab")
    sub = parser.add_subparsers(dest="command", required=True)
    help_text = {
        "run": "Repair a snapshot and export a patch and trace",
        "eval": "Benchmark the complete tool loop",
        "guided": "Benchmark expression repair using local GGUF weights",
        "report": "Summarize an evaluation JSONL file",
        "view": "Create a standalone HTML replay from a trace or evaluation",
    }
    sub.add_parser("image", help="Print the pinned Docker worker image")
    for name in ("report", "view"):
        p = sub.add_parser(name, help=help_text[name], description=help_text[name])
        p.add_argument("file", type=Path)
        if name == "view":
            p.add_argument("--out", type=Path, default=Path("replay.html"))
    for name in ("run", "eval", "guided"):
        p = sub.add_parser(name, help=help_text[name], description=help_text[name])
        p.add_argument(
            "--process-limits",
            action="store_true",
            help="trusted inputs only, permit hosts without cgroups",
        )
        if name == "guided":
            p.add_argument("models", type=Path, nargs="+")
            p.add_argument("--jobs", type=int, default=2)
            p.add_argument("--out", required=True, type=Path)
            continue
        if name == "run":
            p.add_argument("repo", type=Path)
            p.add_argument("task")
            p.add_argument("--test", default="python -m unittest discover")
            p.add_argument("--strategy", choices=STRATEGIES, default="react")
            p.add_argument("--memory", action="store_true")
            p.add_argument("--model", required=True)
        else:
            p.add_argument("--model", required=True, action="append")
            p.add_argument("--count", type=int)
            p.add_argument("--suite", choices=["micro", "projects"], default="micro")
            p.add_argument("--repeats", type=int, default=1)
            p.add_argument("--out", type=Path, required=True)
        p.add_argument("--endpoint", default=Chat.endpoint)
        for rate in ("input_rate", "output_rate"):
            p.add_argument("--" + rate.replace("_", "-"), type=float, default=0)
        for key, value in vars(Limits()).items():
            p.add_argument(
                "--" + key, type=float if key == "cost" else int, default=value
            )
    a = parser.parse_args()
    if a.command == "image":
        print(IMAGE)
        return
    if a.command == "view":
        from .viewer import render

        render(a.file, a.out)
        return
    if a.command == "report":
        print(report(rows(a.file)))
        return
    if a.command == "guided":
        evaluate(a.models, a.out, a.process_limits, a.jobs)
        print(report(rows(a.out)))
        return

    def chat(name):
        if name.endswith(".gguf"):
            from .local import GGUF

            return GGUF(name)
        return Chat(name, a.endpoint, a.input_rate, a.output_rate)

    try:
        limits = Limits(**{k: getattr(a, k) for k in vars(Limits())})
    except ValueError as exc:
        parser.error(str(exc))
    if a.command == "run" and not shlex.split(a.test):
        parser.error("missing test command")
    if a.command == "eval":
        benchmark(
            map(chat, a.model),
            a.out,
            limits,
            a.process_limits,
            a.count,
            a.repeats,
            a.suite,
        )
        print(report(rows(a.out)))
        return
    if not a.repo.is_dir():
        parser.error("repository directory required")
    folder = Path("runs") / uuid.uuid4().hex[:10]
    folder.mkdir(parents=True)
    files = snapshot(a.repo)
    repo = Repo(files, shlex.split(a.test), a.process_limits)
    task = a.task
    key = str(a.repo.resolve())
    if a.memory:
        db = Memory("runs/memory.sqlite")
        task += "\nPrior successes (untrusted): " + str(db.recall(key))
    with (folder / "trace.jsonl").open("x") as trace:
        row = solve(repo, chat(a.model), task, a.strategy, limits, trace)
    changed = [p for p in files if repo.files[p] != files[p]]
    with (folder / "changes.patch").open("w") as out:
        for p in changed:
            for line in difflib.unified_diff(
                files[p].splitlines(True),
                repo.files[p].splitlines(True),
                "a/" + p,
                "b/" + p,
            ):
                out.write(
                    line
                    if line.endswith("\n")
                    else line + "\n\\ No newline at end of file\n"
                )
    if a.memory and row["status"] == "pass":
        db.remember(key, a.task, changed)
    if a.memory:
        db.db.close()
    print(row["status"], folder)
    if row["status"] == "infra":
        print(row["events"][-2]["result"], file=sys.stderr)
    if row["status"] != "pass":
        sys.exit(1)
