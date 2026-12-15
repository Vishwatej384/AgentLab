import json

from .fixtures import fixture
from .guided import STRATEGIES
from .projects import PROJECTS
from .runtime import solve
from .sandbox import run
from .tasks import CASES
from .tools import Repo


def benchmark(
    models, output, limits, process_limits, count=None, repeats=1, suite="micro"
):
    tasks = (
        [(p.name, p.build()) for p in PROJECTS]
        if suite == "projects"
        else [(c[0], fixture(i)) for i, c in enumerate(CASES)]
    )
    if count is None:
        count = len(tasks)
    if not 1 <= count <= len(tasks) or repeats < 1:
        raise ValueError("invalid sample size")
    with open(output, "x") as stream:
        for model in models:
            for rep in range(repeats):
                for name, (goal, files, hidden, _) in tasks[:count]:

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
                        row.update(task=name, repeat=rep, suite=suite)
                        print(json.dumps(row), file=stream, flush=True)
                        if row["status"] == "infra":
                            raise RuntimeError(row["events"][-2]["result"])
