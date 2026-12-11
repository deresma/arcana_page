"""Terminal presentation: colours and readable step summaries.

The terminal shows short summaries only; the detailed JSON goes to the log file.
Colour codes are stripped automatically when writing to the log file.
"""

from __future__ import annotations

import logging
import re

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
CYAN = "\033[36m"
MAGENTA = "\033[35m"

_ANSI = re.compile(r"\033\[[0-9;]*m")

TONE = {"light": "light", "balanced": "balanced", "dark": "dark", "slow_burn": "slow burn"}
ENDING = {"light": "light", "medium": "medium (bittersweet)", "heavy": "heavy"}


def c(text: str, *styles: str) -> str:
    return "".join(styles) + str(text) + RESET


class PlainFormatter(logging.Formatter):
    """For the log file: removes colour codes."""

    def format(self, record: logging.LogRecord) -> str:
        return _ANSI.sub("", super().format(record))
