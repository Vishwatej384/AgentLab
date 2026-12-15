import json
from pathlib import Path

from .report import rows


def render(source, target):
    records = rows(source)
    if not records:
        raise ValueError("empty trace")
    if "events" not in records[0]:
        records = [dict(**records[-1].get("summary", {}), events=records)]
    template = Path(__file__).with_name("viewer.html").read_text()
    data = json.dumps(records).replace("<", "\\u003c")
    with target.open("x") as f:
        f.write(template.replace("__RUNS__", data))
