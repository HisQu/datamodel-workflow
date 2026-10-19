"""What counts as a figure in a table cell: a number as printed, or a dash for none. Pure."""

from __future__ import annotations

import re
from typing import Final

_FIGURE: Final = re.compile(
    r"^[(\[]?[+\-\u2013\u2212]?\s?[€$£]?\s?\d[\d.,'\u2019 \u00a0\u202f]*\s?"
    r"(?:%|‰|x|pp|PP|Mio\.?|Mrd\.?|Tsd\.?|T€|€)?[)\]]?[a-z*]?\)?$"
)
_EMPTY_FIGURE: Final = re.compile(
    r"^(?:[\u2013\u2014\-\u2212]+|n/a|n\. ?a\.|k\. ?A\.)$", re.IGNORECASE
)


def is_figure(text: str) -> bool:
    return bool(_FIGURE.match(text) or _EMPTY_FIGURE.match(text))
