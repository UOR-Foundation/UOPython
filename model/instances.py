"""The opaque instances UP-14 holds the lift to: a registry of Action objects, and two methods it must refuse.

`python -m uopython model` lifts this file into app/src/Instances.lex.tex and records every function in
model/instances.frontier.toml. The lift never looks inside an Action: it holds, counts, keys and returns them.
"""
from typing import Dict, List, Optional


class Action:
    def __init__(self, name: str):
        self.name = name


class Registry:
    def __init__(self, owner: Optional[Action] = None):
        self._actions: Dict[str, Action] = {}
        self._history: List[Action] = []
        self._owner = owner

    def get(self, name: str) -> Optional[Action]:
        return self._actions.get(name)

    def has(self, name: str) -> bool:
        return name in self._actions

    def count(self) -> int:
        return len(self._actions) + len(self._history)

    def names(self) -> list:
        return [k for k in self._actions]

    def last(self) -> Optional[Action]:
        if not self._history:
            return None
        return self._history[-1]

    def owned(self) -> bool:
        return self._owner is not None

    def find(self, name: str) -> Optional[Action]:
        for k, a in self._actions.items():
            if k == name:
                return a
        return None

    def second(self) -> Optional[Action]:
        n = 0
        for a in self._history:
            n += 1
            if n == 2:
                return a
        return None

    def same(self, a: Action) -> bool:
        return a == self._owner

    def active(self) -> bool:
        return bool(self._owner)
