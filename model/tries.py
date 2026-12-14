"""try and except as ANIMA writes them: a body guarded against a failure the sampled inputs may or may not reach."""
from typing import Dict, List


def first(values: List[str]) -> str:
    try:
        return values[0] + "!"
    except IndexError:
        return ""


def lookup(table: Dict[str, int]) -> int:
    try:
        value = table["a"] + 1
    except KeyError:
        value = -1
    return value


def parse_level(text: str) -> str:
    try:
        level = text.strip()
    except Exception:
        pass
    else:
        if level == "high":
            return "H"
    return "L"


def total(items: list) -> int:
    count = 0
    for item in items:
        try:
            count += len(item)
        except TypeError:
            continue
    return count


def describe(obj):
    try:
        name = obj.name
    except AttributeError:
        return "unknown"
    return name


def tidy(text: str) -> str:
    try:
        return text.strip()
    finally:
        text = ""
