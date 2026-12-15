import json
import sqlite3
from pathlib import Path


def messages(system, task, history, room):
    base = [dict(role="system", content=system), dict(role="user", content=task)]

    def size(items):
        return len(json.dumps(items, ensure_ascii=False).encode()) + 64

    if size(base) > room:
        raise OverflowError("context")
    recent = []
    for pair in reversed(history):
        if size(base + pair + recent) > room:
            break
        recent = pair + recent
    return base + recent, size(base + recent)


class Memory:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS wins(repo TEXT,task TEXT,files TEXT)"
        )

    def remember(self, repo, task, files):
        with self.db:
            self.db.execute(
                "INSERT INTO wins VALUES(?,?,?)",
                (repo, task[:300], json.dumps(files)[:500]),
            )

    def recall(self, repo):
        return self.db.execute(
            "SELECT task,files FROM wins WHERE repo=? ORDER BY rowid DESC LIMIT 3",
            (repo,),
        ).fetchall()
