"""The class state UP-13 holds the lift to: a dataclass, a class whose fields __init__ sets, and one method it must refuse.

`python -m uopython model` lifts this file into app/src/Classes.lex.tex and records every function in
model/classes.frontier.toml.
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class Key:
    name: str
    secret: str
    uses: int = 0
    active: bool = True
    scopes: List[str] = field(default_factory=list)
    meta: Dict[str, str] = field(default_factory=dict)

    @property
    def label(self) -> str:
        return f"{self.name} ({self.uses})"

    @property
    def usable(self) -> bool:
        return self.active and self.uses < 3

    def describe(self) -> str:
        if self.usable:
            return self.label
        return self.label + " spent"

    def use(self) -> None:
        if self.usable:
            self.uses += 1
        else:
            self.active = False

    def allows(self, scope: str) -> bool:
        for s in self.scopes:
            if s == scope or s == "*":
                return True
        return False

    def to_safe_dict(self) -> dict:
        return {"name": self.name, "uses": self.uses, "active": self.active, "scopes": [s for s in self.scopes if s != ""]}


class Meter:
    def __init__(self, limit: int, unit: str = "rows", tags: Optional[List[str]] = None):
        self.limit = limit
        self.unit = unit
        self.used = 0
        self.tags = tags
        self.history = []
        self.scale = float(limit)

    @property
    def left(self) -> int:
        return self.limit - self.used

    def can(self, n: int) -> bool:
        return n <= self.left

    def record(self, n: int) -> None:
        if self.can(n):
            self.used += n

    def drain(self) -> None:
        for i in range(self.left):
            self.used += 1

    def report(self) -> str:
        return f"{self.used} of {self.limit} {self.unit}"

    def scaled(self) -> int:
        return self.used * int(self.scale)
