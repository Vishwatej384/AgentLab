"""Constrained experiment for sub-billion parameter completion models."""

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from .fixtures import fixture
from .sandbox import run
from .tasks import CASES

STRATEGIES = ("react", "plan", "reflect")


class Local:
    def __init__(self, path):
        from llama_cpp import Llama

        self.model = Llama(
            model_path=str(path),
            n_ctx=1024,
            n_threads=3,
            n_threads_batch=3,
            verbose=False,
            seed=42,
        )
        self.lock = threading.Lock()

    def complete(self, question, prefix, limit):
        prompt = (
            f"<|im_start|>user\n{question}<|im_end|>\n<|im_start|>assistant\n{prefix}"
        )
        with self.lock:
            start = time.monotonic()
            r = self.model(
                prompt, max_tokens=limit, temperature=0, stop=["\n", "<|im_end|>"]
            )
        return (
            r["choices"][0]["text"].strip(),
            r["usage"]["total_tokens"],
            round(time.monotonic() - start, 3),
        )


def trial(model, i, strategy, grade):
    name, arg, goal, bug, _, _ = CASES[i]
    goal, files, hidden, _ = fixture(i)
    events = []

    def generate(kind, question, prefix, limit=24):
        value, tokens, seconds = model.complete(question, prefix, limit)
        events.append(
            dict(
                tool=kind,
                result=value,
                tokens=tokens,
                seconds=seconds,
                prompt=question,
                prefix=prefix,
            )
        )
        return value

    instruction = (
        f"Fix this Python function to return {goal}.\n"
        + files["check.py"]
        + files["solution.py"]
    )
    hint = ""
    if strategy == "plan":
        hint = generate(
            "plan", instruction + "Describe the fix in one sentence.", "Plan: "
        )
    source = files["solution.py"]
    status = "visible_failure"
    for attempt in range(2):
        prefix = f"def {name}({arg}):\n    return "
        expr = generate(
            "edit",
            instruction + hint + "\nWrite the corrected Python function only.",
            prefix,
            32,
        )
        candidate = prefix + expr + "\n"
        if source == candidate:
            status = "unchanged" if not attempt else "loop"
            feedback = "Same expression. Assertion still fails."
        elif not expr or len(expr) > 300:
            status = "invalid_output"
            feedback = "Missing or oversized expression."
        else:
            source = candidate
            started = time.monotonic()
            status, feedback = grade(i, source)
            events.append(
                dict(
                    tool="tests",
                    result=feedback,
                    seconds=round(time.monotonic() - started, 3),
                )
            )
            if status in ("pass", "hidden_failure", "timeout", "infra"):
                break
        instruction = (
            f"Fix the Python function to return {goal}.\n"
            + files["check.py"]
            + source
            + feedback
        )
        if strategy == "reflect" and not attempt:
            hint = generate(
                "reflect",
                instruction + "\nExplain why this failed in one sentence.",
                "Because ",
            )
    return dict(
        task=name,
        strategy=strategy,
        status=status,
        steps=len(events),
        tokens=sum(x.get("tokens", 0) for x in events),
        cost=0,
        events=events,
    )


def evaluate(paths, output, process_limits, jobs):
    cache = {}
    lock = threading.Lock()

    def score(i, source):
        _, files, hidden, _ = fixture(i)
        script = "python -B check.py || exit 10; python -B grade.py || exit 11"
        try:
            code, log = run(
                {**files, **hidden, "solution.py": source},
                ["sh", "-c", script],
                60,
                process_limits,
            )
        except TimeoutError:
            return "timeout", "timeout"
        except Exception as exc:
            return "infra", str(exc)
        if code == 10:
            return "visible_failure", log[-300:]
        if code == 11:
            return "hidden_failure", "public passed, held-out failed"
        return ("pass", "passed") if code == 0 else ("infra", log)

    with (
        ThreadPoolExecutor(jobs) as workers,
        ThreadPoolExecutor(jobs * 2) as trials,
        open(output, "x") as out,
    ):

        def grade(i, source):
            with lock:
                if (i, source) not in cache:
                    cache[i, source] = workers.submit(score, i, source)
                future = cache[i, source]
            return future.result()

        for path in paths:
            model = Local(path)
            results = [
                trials.submit(trial, model, i, s, grade)
                for i in range(len(CASES))
                for s in STRATEGIES
            ]
            for future in results:
                row = future.result()
                row["model"] = path.stem
                print(json.dumps(row), file=out, flush=True)
            del model
