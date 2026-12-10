"""The file format `dmw-derivation-rule/1`: a SPARQL query with a comment header
(checks.md DR-1; built provisionally, ADR-0048 Proposed).

    # dmw-derivation-rule/1
    # item_id: 0192f0c1-…
    # name: Derived review status

    <the query, as written>

The header is comments, so the file is plain SPARQL for any tool, as shapes files are plain
Turtle. The query is kept as written, with LF line ends and no blank lines around it
(`DerivationRuleContent`), so a file bound to an upstream rule (`upstream_items.py`) holds
that rule's text. Whether it is a CONSTRUCT the check engine
judges, as it judges a competency question's query.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from pydantic import ValidationError

from dmw.content.project.item_contents import DerivationRuleContent
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId

DERIVATION_RULE_FORMAT: Final = "dmw-derivation-rule/1"
_HEADER: Final = re.compile(
    rf"# {re.escape(DERIVATION_RULE_FORMAT)}\n# item_id: (?P<item_id>[^\n]+)\n"
    r"# name: (?P<name>[^\n]+)\n\n"
)


@dataclass(frozen=True, slots=True)
class StoredDerivationRule:
    item_id: ItemId
    content: DerivationRuleContent


def is_derivation_rule_file(content: bytes) -> bool:
    return content.startswith(f"# {DERIVATION_RULE_FORMAT}\n".encode())


def serialise_derivation_rule(item_id: ItemId, content: DerivationRuleContent) -> bytes:
    header = f"# {DERIVATION_RULE_FORMAT}\n# item_id: {item_id}\n# name: {content.name}\n\n"
    return f"{header}{content.sparql}\n".encode()


def parse_derivation_rule(content: bytes) -> StoredDerivationRule:
    """A stored file; `STORED_CONTENT_INVALID` if it is not one."""
    text = content.decode(errors="replace")
    header = _HEADER.match(text)
    if header is None:
        raise _stored_invalid()
    try:
        rule = DerivationRuleContent(
            kind="derivation_rule", name=header["name"], sparql=text[header.end() :]
        )
        return StoredDerivationRule(item_id=ItemId.parse(header["item_id"]), content=rule)
    except (ValidationError, DmwError) as error:
        raise _stored_invalid(cause=error) from error


def derivation_rule_body(content: bytes) -> bytes:
    """The stored rule's SPARQL without its comment header, as stored; `STORED_CONTENT_INVALID`
    if it is not a stored rule."""
    header = _HEADER.match(content.decode(errors="replace"))
    if header is None:
        raise _stored_invalid()
    return content[len(header.group(0).encode()) :]


def _stored_invalid(*, cause: BaseException | None = None) -> DmwError:
    return DmwError(
        ErrorCode.STORED_CONTENT_INVALID,
        f"A stored file does not match the format {DERIVATION_RULE_FORMAT}.",
        details={"format": DERIVATION_RULE_FORMAT},
        cause=cause,
    )
