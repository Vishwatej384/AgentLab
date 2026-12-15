from .tasks import CASES

EXPECTED = [
    [4, 3, 0],
    [9, 16, 0],
    [27, -8, 0],
    [True, False, True],
    [False, True, False],
    [4, 0, 0],
    [10, 1, 0],
    [10, -2, 0],
    [3, 0, 1],
    [2, 3, 1],
    [[2, 1], [], [2, 3, 1]],
    [[2], [], []],
    [1, 0, 2],
    [5, -1, 3],
    [1.5, 3, -0.5],
    [[2, 1], [], [3, 2, 1]],
    [[-1, 2], [], [1]],
    [[1, 3], [], [1]],
    ["ab", "hello", ""],
    ["hi", "a b", ""],
    [2, 0, 3],
    [False, True, True],
    ["a,b", "", "z"],
    ["cd", "a", "yz"],
    [True, False, False],
    ["x_y", "a_b", "___"],
    ["rf", "", "ab"],
    [2, 0, 0],
    [[1, 2], [], [3]],
    [["a", "b"], [], ["z"]],
]


def fixture(i):
    name, arg, goal, bug, fix, inputs = CASES[i]

    def source(expr):
        return f"def {name}({arg}):\n    return {expr}\n"

    checks = [
        f"assert {name}({x!r}) == {y!r}, {str((x, y))!r}\n"
        for x, y in zip(inputs, EXPECTED[i], strict=True)
    ]
    files = {
        "solution.py": source(bug),
        "check.py": f"from solution import {name}\n" + checks[0],
    }
    return (
        goal,
        files,
        {"grade.py": files["check.py"] + "".join(checks[1:])},
        source(fix),
    )
