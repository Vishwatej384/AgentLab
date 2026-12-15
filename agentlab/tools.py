import json
import re
from pathlib import Path

from .sandbox import run

SCHEMAS = {
    "read": {"path": str},
    "search": {"query": str},
    "edit": {"path": str, "old": str, "new": str},
    "tests": {},
    "shell": {"command": str},
    "finish": {},
    "plan": {"text": str},
    "reflect": {"text": str},
}


def parse(raw, registry=SCHEMAS):
    obj = json.loads(raw)
    if (
        type(obj) is not dict
        or set(obj) != {"tool", "args"}
        or type(obj["tool"]) is not str
        or obj["tool"] not in registry
    ):
        raise ValueError("expected tool and args")
    name, args = obj["tool"], obj["args"]
    schema = registry[name]
    if (
        type(args) is not dict
        or args.keys() != schema.keys()
        or any(type(args[k]) is not v for k, v in schema.items())
    ):
        raise ValueError(f"invalid arguments for {name}")
    return name, args


def snapshot(root):
    files = {}
    for p in Path(root).resolve().rglob("*"):
        path = p.relative_to(Path(root).resolve())
        if any(
            x.startswith(".") or x in {"node_modules", "__pycache__", "venv"}
            for x in path.parts
        ):
            continue
        if (
            p.is_symlink()
            or not p.is_file()
            or p.suffix not in {".py", ".txt", ".toml", ".md", ".json", ".csv"}
        ):
            continue
        if p.stat().st_size > 200000:
            continue
        files[path.as_posix()] = p.read_text()
        if sum(map(len, files.values())) > 2000000:
            raise ValueError("snapshot exceeds 2M characters")
    return files


class Repo:
    def __init__(self, files, test, process_limits=False, locked=()):
        self.files = files.copy()
        self.test = test
        self.process_limits = process_limits
        self.locked = set(locked)

    def execute(self, name, args, timeout):
        path = args.get("path")
        if path is not None and path not in self.files:
            raise PermissionError("unknown path")
        if name == "read":
            return self.files[path]
        if name == "search":
            return "\n".join(
                f"{p}:{i}: {line[:200]}"
                for p, s in self.files.items()
                for i, line in enumerate(s.splitlines(), 1)
                if args["query"] in line
            )[:4000]
        if name == "edit":
            if (
                path in self.locked
                or not path.endswith(".py")
                or any(
                    "test" in x.lower() or x == "conftest.py" for x in Path(path).parts
                )
            ):
                raise PermissionError("protected file")
            old, new = args["old"], args["new"]
            # Recover a flattened, unchanged function signature only when
            # both the header and complete return line identify one site.
            if (
                old not in self.files[path]
                and old.startswith("def ")
                and ": return " in old
            ):
                header, body = old.split(": ", 1)
                if new.startswith(header + ": return "):
                    lines = self.files[path].splitlines()
                    matches = [
                        (a, b)
                        for a, b in zip(lines, lines[1:], strict=False)
                        if a.strip() == header + ":" and b.strip() == body
                    ]
                    if len(matches) == 1:
                        a, b = matches[0]
                        old = a + "\n" + b
                        new = (
                            a
                            + "\n"
                            + b[: len(b) - len(b.lstrip())]
                            + new[len(header) + 2 :]
                        )
            if not old or self.files[path].count(old) != 1 or old == new:
                raise ValueError("need one unique, changed match")
            self.files[path] = self.files[path].replace(old, new)
            return "edited"
        if name == "shell":
            if args["command"] not in {"ls", "ls -R", "pwd", "python --version"}:
                raise PermissionError("command denied")
            return run(
                self.files, args["command"].split(), timeout, self.process_limits
            )[1]
        return args.get("text", "")

    def dependencies(self, path):
        """Resolve direct, absolute Python imports against snapshot keys only."""
        found = []
        for module in re.findall(
            r"(?m)^[ \t]*(?:from|import)[ \t]+([a-zA-Z_][\w.]*)",
            self.files.get(path, ""),
        ):
            target = module.replace(".", "/") + ".py"
            if target != path and target in self.files and target not in found:
                found.append(target)
        return found[:2]

    def check(self, timeout):
        return run(self.files, self.test, timeout, self.process_limits)
