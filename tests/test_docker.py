import os
import tempfile
import unittest
from pathlib import Path

from agentlab.benchmark import benchmark
from agentlab.fixtures import fixture
from agentlab.report import rows
from agentlab.runtime import Limits
from agentlab.sandbox import run
from agentlab.tasks import CASES
from tests.test_runtime import Script, action, check

fallback = os.getenv("LAB_PROCESS_LIMITS") == "1"


@unittest.skipUnless(os.getenv("LAB_DOCKER") == "1", "requires pinned docker image")
class DockerTests(unittest.TestCase):
    def test_isolation(self):
        probe = """import pathlib,os,resource
assert os.getuid()==65534
assert set(os.listdir('/sys/class/net'))=={'lo'}
assert resource.getrlimit(resource.RLIMIT_AS)[0]==268435456
assert not os.access('/etc',os.W_OK)
print('isolated')"""
        code, out = run({"probe.py": probe}, ["python", "probe.py"], 60, fallback)
        self.assertEqual(code, 0, out)
        self.assertIn("isolated", out)

    def test_timeout(self):
        with self.assertRaises(TimeoutError):
            run({}, ["sleep", "20"], 2, fallback)

    def test_all_mutations(self):
        for i in range(len(CASES)):
            with self.subTest(i=i):
                _, files, hidden, fixed = fixture(i)
                code, log = run(
                    {**files, **hidden, "gold.py": fixed},
                    [
                        "sh",
                        "-c",
                        "! python -B check.py && cp gold.py solution.py && python -B grade.py",
                    ],
                    60,
                    fallback,
                )
                self.assertEqual(code, 0, log)
                self.assertIn("AssertionError", log)

    def test_matrix(self):
        edit = action("edit", path="solution.py", old="-x", new="abs(x)")
        script = Script(
            [edit, check, action("plan", text="use abs"), edit, check, edit, check]
        )
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "results"
            benchmark([script], path, Limits(), fallback, count=1)
            self.assertEqual([x["status"] for x in rows(path)], ["pass"] * 3)

    def test_projects(self):
        from agentlab.projects import PROJECTS

        for project in PROJECTS:
            with self.subTest(name=project.name):
                _, files, hidden, gold = project.build()
                code, log = run(
                    {**files, **hidden, "gold.py": gold},
                    [
                        "sh",
                        "-c",
                        f"! python -B check.py && cp gold.py {project.module}.py && python -B grade.py",
                    ],
                    60,
                    fallback,
                )
                self.assertEqual(code, 0, log)
                self.assertIn("AssertionError", log)
