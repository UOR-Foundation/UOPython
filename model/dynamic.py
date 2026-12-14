"""The dynamic values UP-17 holds the lift to: parameters and fields with no modelled type, fields read from objects, and one it must refuse.

`python -m uopython model` lifts this file into app/src/Dynamic.lex.tex and records every function in
model/dynamic.frontier.toml.
"""
from typing import Any, Dict, Optional


class Column:
    def __init__(self, name: str, kind: str, nulls: int):
        self.name = name
        self.kind = kind
        self.nulls = nulls


def first_or(items, fallback):
    if items:
        return items[0]
    return fallback


def pick(config, key: str, default: str = "") -> Any:
    if config is None:
        return default
    return config.get(key, default)


def is_numeric(col: Column) -> bool:
    return col.kind == "int" or col.kind == "float"


def label(col: Column) -> str:
    if col.nulls > 0:
        return col.name + " (nullable)"
    return col.name


def nested(event) -> Optional[str]:
    if event is None or event.source is None:
        return None
    return event.source.name


class Service:
    def __init__(self, client, timeout: int = 30):
        self.client = client
        self.timeout = timeout
        self.ready = client is not None

    def available(self) -> bool:
        return self.ready and self.client is not None

    def handle(self):
        return self.client

    def describe(self) -> Dict[str, Any]:
        return {"ready": self.ready, "timeout": self.timeout, "client": self.client is not None}


def width(n: int) -> int:
    return n.bit_length
