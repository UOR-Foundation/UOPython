"""The floats UP-16 holds the lift to: arithmetic, comparison, rounding, a dataclass that carries them, and one function it must refuse.

`python -m uopython model` lifts this file into app/src/Floats.lex.tex and records every function in
model/floats.frontier.toml.
"""
from dataclasses import dataclass
from typing import Any, Dict


def mean(total: float, count: int) -> float:
    if count <= 0:
        return 0.0
    return total / count


def share(part: int, whole: int) -> float:
    if whole == 0:
        return 0.0
    return part / whole


def blend(a: float, b: float, weight: float) -> float:
    return a * weight + b * (1.0 - weight)


def clamp(x: float) -> float:
    return max(0.0, min(1.0, x))


def above(x: float, threshold: float = 0.5) -> bool:
    return x >= threshold


def whole(x: float) -> bool:
    return x == int(x)


def cents(x: float) -> int:
    return round(x * 100)


def tidy(x: float) -> float:
    return round(x, 2)


def gap(a: float, b: float) -> float:
    return abs(a - b)


def grade(score: float) -> str:
    if score >= 0.9:
        return "high"
    if score > 0.5:
        return "medium"
    return "low"


def label(score: float) -> str:
    return f"score {score}"


@dataclass
class Signal:
    name: str
    strength: float
    decay: float = 0.1
    hits: int = 0

    @property
    def live(self) -> bool:
        return self.strength > 0.05

    def faded(self) -> float:
        return self.strength * (1.0 - self.decay)

    def boost(self, by: float) -> None:
        self.strength = min(1.0, self.strength + by)
        self.hits += 1

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "strength": round(self.strength, 3), "decay": self.decay, "hits": self.hits, "live": self.live}
