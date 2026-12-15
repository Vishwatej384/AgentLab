import unittest
from unittest.mock import Mock

from agentlab.guided import trial


def scripted(*answers):
    model = Mock()
    model.complete.side_effect = [(v, 10, 0.1) for v in answers]
    return model


class GuidedTests(unittest.TestCase):
    def test_held_out_ends_trial(self):
        model = scripted("x")
        row = trial(
            model, 0, "reflect", lambda *_: ("hidden_failure", "held-out failed")
        )
        self.assertEqual(row["status"], "hidden_failure")
        model.complete.assert_called_once()

    def test_reflect_after_unchanged(self):
        model = scripted("-x", "handle negative inputs", "abs(x)")
        row = trial(model, 0, "reflect", lambda *_: ("pass", "passed"))
        self.assertEqual(row["status"], "pass")
        self.assertEqual(row["tokens"], 30)
        self.assertEqual(
            [e["tool"] for e in row["events"]], ["edit", "reflect", "edit", "tests"]
        )

    def test_plan_conditions_generation(self):
        model = scripted("check the sign", "abs(x)")
        grade = Mock(return_value=("pass", "passed"))
        trial(model, 0, "plan", grade)
        self.assertIn("check the sign", model.complete.call_args.args[0])
        grade.assert_called_once_with(0, "def absolute(x):\n    return abs(x)\n")

    def test_no_retest_of_unchanged_failure(self):
        grade = Mock(return_value=("visible_failure", "failed"))
        row = trial(scripted("0", "0"), 0, "react", grade)
        self.assertEqual(row["status"], "loop")
        grade.assert_called_once()
