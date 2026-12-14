"""Calls of the project's own functions with keyword arguments and with defaults left out."""
from typing import Dict


def scaled(value: int, factor: int = 2, offset: int = 0) -> int:
    return value * factor + offset


def tag(name: str, prefix: str = "item", sep: str = ":") -> str:
    return prefix + sep + name


def twice(value: int) -> int:
    return scaled(value)


def shifted(value: int) -> int:
    return scaled(value, offset=5)


def named(name: str) -> str:
    return tag(name, sep="-")


def both(value: int, name: str) -> str:
    return tag(prefix=str(scaled(factor=3, value=value)), name=name)


class Box:
    def __init__(self, size: int):
        self.size = size

    def grow(self, by: int = 1, times: int = 1) -> int:
        return self.size + by * times

    def double(self) -> int:
        return self.grow(times=2)


def unknown(value: int) -> int:
    return scaled(value, scale=2)


def made(items: Dict[str, int]) -> int:
    return count(items)


def count(items: Dict[str, int], start=len("ab")) -> int:
    return len(items) + start
