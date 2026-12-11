"""The loops UP-12 holds the lift to: each admitted form once, and one while it must refuse.

`python -m uopython model` lifts this file into app/src/Loops.lex.tex and records every function in
model/loops.frontier.toml. Each function is small on purpose: its CPython answers are the theorems.
"""


def count_true(flags: list) -> int:
    n = 0
    for f in flags:
        if f:
            n += 1
    return n


def join_keys(d: dict) -> str:
    out = ""
    for k in d.keys():
        out = out + k + ","
    return out


def spell(word: str) -> list:
    out = []
    for c in word:
        out.append(c)
    return out


def triangle(n: int) -> int:
    total = 0
    for i in range(n):
        total += i
    return total


def squares() -> list:
    out = []
    for i in range(1, 5):
        out.append(i * i)
    return out


def find(xs: list, x: str) -> int:
    for i, v in enumerate(xs):
        if v == x:
            return i
    return -1


def until_blank(xs: list) -> int:
    n = 0
    for s in xs:
        if s is None:
            continue
        if s == "":
            break
        n += 1
    return n


def present(d: dict) -> dict:
    out = {}
    for k, v in d.items():
        if v is not None:
            out[k] = v
    return out


def table(n: int) -> int:
    total = 0
    for i in range(n):
        for j in range(i):
            total += i * j
    return total


def lengths(xs: list) -> list:
    return [len(x) for x in xs if x]


def index_of(d: dict) -> dict:
    return {k: len(k) for k in d.keys()}


def digit_sum(n: int) -> int:
    total = 0
    i = 0
    while i < n:
        total += i % 10
        i += 1
    return total


def countdown(n: int) -> list:
    out = []
    while n >= 1:
        out.append(n)
        n -= 2
    return out


def halving_steps(n: int) -> int:
    steps = 0
    while n > 1:
        n = n // 2
        steps += 1
    return steps
