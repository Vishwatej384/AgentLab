"""Small multi-module repositories for the free tool-calling track."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Project:
    name: str
    goal: str
    module: str
    client: str
    service: str
    wrong: str
    right: str
    checks: tuple[str, ...]

    def build(self):
        files = {"app.py": self.client + "\n", self.module + ".py": self.service + "\n"}

        def script(checks):
            return "from app import handle\n" + "".join(
                "assert " + test + "\n" for test in checks
            )

        files["check.py"] = script(self.checks[:1])
        gold = self.service.replace(self.wrong, self.right) + "\n"
        return self.goal, files, {"grade.py": script(self.checks)}, gold


PROJECTS = [
    Project(
        "page",
        "the requested 1-based page of records",
        "paging",
        "from paging import offset\ndef handle(rows, page, size):\n    start = offset(page,size)\n    return rows[start:start+size]",
        "def offset(page,size):\n    return page * size",
        "page * size",
        "(page-1) * size",
        (
            "handle([1,2,3],1,2)==[1,2]",
            "handle([1,2,3],2,2)==[3]",
            "handle([],1,1)==[]",
        ),
    ),
    Project(
        "cart",
        "the order total including quantities, in cents",
        "prices",
        "from prices import line\ndef handle(items):\n    return sum(line(**item) for item in items)",
        "def line(cents,qty):\n    return cents + qty",
        "cents + qty",
        "cents * qty",
        (
            "handle([dict(cents=80,qty=2)])==160",
            "handle([])==0",
            "handle([dict(cents=10,qty=0),dict(cents=3,qty=4)])==12",
        ),
    ),
    Project(
        "headers",
        "a header by case-insensitive trimmed name or None",
        "headers",
        "from headers import normalize\ndef handle(headers,key):\n    index = {normalize(k):v for k,v in headers.items()}\n    return index.get(normalize(key))",
        "def normalize(key):\n    return key.strip()",
        "key.strip()",
        "key.strip().casefold()",
        (
            "handle({'Name':'Ann'},'name')=='Ann'",
            "handle({' X-ID ':'A'},'x-id')=='A'",
            "handle({},'x') is None",
        ),
    ),
    Project(
        "clock",
        "elapsed whole seconds across midnight for HH:MM times",
        "clock",
        "from clock import minutes\ndef handle(start,end):\n    return ((minutes(end)-minutes(start))%1440)*60",
        "def minutes(time):\n    h,m = map(int,time.split(':'))\n    return h*100+m",
        "h*100",
        "h*60",
        (
            "handle('12:30','13:00')==1800",
            "handle('23:59','00:01')==120",
            "handle('02:15','02:15')==0",
        ),
    ),
    Project(
        "retry",
        "retry delays doubling from base, each capped at limit",
        "backoff",
        "from backoff import delay\ndef handle(base,count,limit):\n    return [delay(base,i,limit) for i in range(count)]",
        "def delay(base,i,limit):\n    return max(base*2**i,limit)",
        "max(",
        "min(",
        ("handle(1,4,5)==[1,2,4,5]", "handle(5,2,3)==[3,3]", "handle(1,0,3)==[]"),
    ),
]
