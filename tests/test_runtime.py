import io
import json
import unittest
from unittest.mock import Mock

from agentlab.model import Chat
from agentlab.runtime import Limits, solve
from agentlab.tools import Repo


def action(tool, **args):
    return json.dumps(dict(tool=tool, args=args))


edit = action("edit", path="app.py", old="a", new="b")
check = action("tests")
read = action("read", path="app.py")


class Script(Chat):
    def __init__(self, script):
        super().__init__("script", input_rate=1, output_rate=2)
        self.script = iter(script)

    def __call__(self, *args):
        return next(self.script), 100, 10


class LoopTests(unittest.TestCase):
    def run_case(self, script, **opts):
        self.repo = Repo({"app.py": "a"}, [])
        self.repo.check = Mock(
            side_effect=lambda timeout: (int(self.repo.files["app.py"] != "b"), "log")
        )
        self.trace = io.StringIO()
        row = solve(self.repo, Script(script), "repair", trace=self.trace, **opts)
        self.assertEqual(
            row["events"], list(map(json.loads, self.trace.getvalue().splitlines()))
        )
        return row

    def test_success(self):
        row = self.run_case([read, edit, check])
        self.assertEqual(row["status"], "pass")
        self.assertEqual(row["tokens"], 330)
        self.assertAlmostEqual(row["cost"], 0.00036)

    def test_claim_requires_execution(self):
        self.assertEqual(self.run_case([action("finish")])["status"], "visible_failure")

    def test_hidden(self):
        self.assertEqual(
            self.run_case([edit, check], hidden=lambda *_: (1, "failed"))["status"],
            "hidden_failure",
        )

    def test_plan(self):
        row = self.run_case(
            [edit, action("plan", text="change a"), edit, check], strategy="plan"
        )
        self.assertEqual(row["steps"], 4)
        self.assertEqual(row["status"], "pass")

    def test_reflect(self):
        row = self.run_case(
            [check, edit, action("reflect", text="mistake"), edit, check],
            strategy="reflect",
        )
        self.assertEqual(row["steps"], 5)
        self.assertEqual(row["status"], "pass")

    def test_loop(self):
        self.assertEqual(self.run_case([read] * 3)["status"], "loop")

    def test_recover(self):
        self.assertEqual(self.run_case(["oops", "[]", edit, check])["status"], "pass")

    def test_retry_limit(self):
        self.assertEqual(self.run_case(["{}"] * 3)["status"], "malformed")

    def test_reservations(self):
        for k, reason in dict(
            cost="cost_budget",
            tokens="token_budget",
            steps="step_budget",
            context="context",
            seconds="timeout",
        ).items():
            with self.subTest(k=k):
                self.assertEqual(
                    self.run_case([], limits=Limits(**{k: 0}))["status"], reason
                )

    def test_invalid_limits(self):
        for settings in (
            {"output": 0},
            {"tokens": -1},
            {"cost": float("nan")},
            {"cost": float("inf")},
        ):
            with self.assertRaises(ValueError):
                Limits(**settings)
