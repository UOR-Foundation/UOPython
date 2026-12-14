"""Log lines as outputs: functions whose only effect is a log or print line."""
import logging
from typing import Dict, List

logger = logging.getLogger(__name__)


def admit(age: int) -> bool:
    if age < 0:
        logger.warning("negative age")
        return False
    logger.info(f"admitted {age}")
    return age >= 18


def tally(names: List[str]) -> int:
    count = 0
    for name in names:
        if name:
            count += 1
        else:
            logger.debug("empty name")
    print("counted", count)
    return count


def lookup(table: Dict[str, int], key: str) -> int:
    if key in table:
        return table[key]
    logger.error("missing " + key)
    return 0


def report(score: int) -> str:
    label = "high" if score > 10 else "low"
    logger.info(label)
    return label


def noisy(x: int) -> int:
    logger.info("value %s", x)
    return x


def caller(age: int) -> bool:
    return admit(age)
