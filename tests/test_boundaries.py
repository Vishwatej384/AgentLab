import json
import tempfile
import unittest
from pathlib import Path

from agentlab.context import Memory, messages
from agentlab.report import report
from agentlab.tools import Repo, parse, snapshot
from agentlab.viewer import render


class Boundaries(unittest.TestCase):
    def test_strict_schema(self):
        for payload in [
            [],
            {"tool": "unknown", "args": {}},
            {"tool": "read", "args": {"path": 1}},
            {"tool": "tests", "args": {"cmd": "pwd"}},
            {"tool": "finish", "args": {}, "x": 1},
        ]:
            with self.assertRaises(ValueError):
                parse(json.dumps(payload))

    def test_protected(self):
        repo = Repo(
            {"test_app.py": "x", "app.py": "x", "check.py": "x"},
            [],
            locked=["check.py"],
        )
        for path in ("test_app.py", "../app.py", "check.py", "/app.py"):
            with self.assertRaises(PermissionError):
                repo.execute("edit", dict(path=path, old="x", new="y"), 1)
        with self.assertRaises(PermissionError):
            repo.execute("shell", dict(command="ls && pwd"), 1)

    def test_ambiguous(self):
        with self.assertRaises(ValueError):
            Repo({"a.py": "xx"}, []).execute(
                "edit", dict(path="a.py", old="x", new="y"), 1
            )

    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "a.py").write_text("ok")
            (root / "x.py").symlink_to(root / "a.py")
            (root / ".config.json").write_text("secret")
            self.assertEqual(snapshot(root), {"a.py": "ok"})

    def test_history(self):
        recent = [
            dict(role="assistant", content="ok"),
            dict(role="user", content="yes"),
        ]
        turns, size = messages("fixed", "goal", [[{"content": "x" * 500}], recent], 320)
        self.assertLessEqual(size, 320)
        self.assertEqual(turns[2:], recent)

    def test_memory(self):
        db = Memory(":memory:")
        db.remember("one", "change", ["a"])
        self.assertEqual(len(db.recall("one")), 1)
        self.assertFalse(db.recall("two"))
        db.db.close()

    def test_viewer(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d) / "a", Path(d) / "b"
            src.write_text(
                json.dumps(dict(tool="read", result="</script><script>alert(1)"))
            )
            render(src, out)
            self.assertNotIn("</script><script>", out.read_text())

    def test_denominator(self):
        records = [
            dict(model="a", strategy="react", steps=1, tokens=2, cost=0.01, status=k)
            for k in ("pass", "infra", "timeout")
        ]
        self.assertIn("33.3%", report(records))

    def test_flattened_header(self):
        repo = Repo({"a.py": "def f(x):\n    return x+1\n"}, [])
        repo.execute(
            "edit",
            dict(path="a.py", old="def f(x): return x+1", new="def f(x): return x-1"),
            1,
        )
        self.assertEqual(repo.files["a.py"], "def f(x):\n    return x-1\n")

    def test_import_context(self):
        repo = Repo(
            {
                "main.py": "import os\nfrom shop.total import calc\nimport shop.total",
                "shop/total.py": "pass",
            },
            [],
        )
        self.assertEqual(repo.dependencies("main.py"), ["shop/total.py"])
        self.assertEqual(repo.dependencies("absent.py"), [])
