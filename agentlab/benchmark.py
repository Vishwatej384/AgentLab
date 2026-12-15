import json

from .fixtures import fixture
from .guided import STRATEGIES
from .runtime import solve
from .sandbox import run
from .tasks import CASES
from .tools import Repo


def benchmark(models, output, limits, process_limits, count=30, repeats=1):
    if not 1 <= count <= len(CASES) or repeats < 1:
        raise ValueError("invalid sample size")
    with open(output, "x") as stream:
        for model in models:
            for rep in range(repeats):
                for i in range(count):
                    goal, files, hidden, _ = fixture(i)

                    def grade(repo, timeout, hidden=hidden):
                        return run(
                            {**repo.files, **hidden},
                            ["python", "grade.py"],
                            timeout,
                            process_limits,
                        )

                    for strategy in STRATEGIES:
                        repo = Repo(
                            files, ["python", "check.py"], process_limits, ["check.py"]
                        )
                        row = solve(
                            repo,
                            model,
                            "Return " + goal,
                            strategy,
                            limits,
                            hidden=grade,
                        )
                        row.update(task=CASES[i][0], repeat=rep)
                        print(json.dumps(row), file=stream, flush=True)
                        if row["status"] == "infra":
                            raise RuntimeError(row["events"][-2]["result"])
