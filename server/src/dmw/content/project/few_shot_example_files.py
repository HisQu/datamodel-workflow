"""The file format `dmw-few-shot-example/1`: canonical JSON (D-4, reviews.md R-6).

The output graph is stored as canonical Turtle without a header, like an RDF item's body
(D-9), so equal graphs give equal bytes however they were written.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from pydantic import ValidationError

from dmw.content.domain.canonical_json import canonical_json_bytes
from dmw.content.project.item_contents import FewShotExampleContent
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.project.rdf_item_files import RdfItemCodec

FEW_SHOT_EXAMPLE_FORMAT: Final = "dmw-few-shot-example/1"
_KIND_FIELD: Final = "kind"
_FEW_SHOT_EXAMPLE_KIND: Final = "few_shot_example"


@dataclass(frozen=True, slots=True)
class StoredFewShotExample:
    item_id: ItemId
    content: FewShotExampleContent


def serialise_few_shot_example(
    item_id: ItemId, content: FewShotExampleContent, rdf: RdfItemCodec
) -> bytes:
    """The canonical file; `RDF_SYNTAX_INVALID` if the output graph does not parse."""
    canonical = content.model_copy(
        update={"output_turtle": rdf.canonical_turtle(content.output_turtle)}
    )
    fields: dict[str, JsonValue] = canonical.model_dump(mode="json", exclude={_KIND_FIELD})
    return canonical_json_bytes(
        {**fields, "format": FEW_SHOT_EXAMPLE_FORMAT, "item_id": str(item_id)}
    )


def is_few_shot_example_file(content: bytes) -> bool:
    if not content.startswith(b"{"):
        return False
    try:
        fields = json.loads(content)
    except ValueError:
        return False
    return isinstance(fields, dict) and fields.get("format") == FEW_SHOT_EXAMPLE_FORMAT


def parse_few_shot_example(content: bytes) -> StoredFewShotExample:
    """A stored file; `STORED_CONTENT_INVALID` if it is not one."""
    try:
        fields = json.loads(content)
        if not isinstance(fields, dict) or fields.pop("format", None) != FEW_SHOT_EXAMPLE_FORMAT:
            raise _stored_invalid()
        item_id = ItemId.parse(str(fields.pop("item_id", "")))
        example = FewShotExampleContent.model_validate(
            {**fields, _KIND_FIELD: _FEW_SHOT_EXAMPLE_KIND}
        )
    except (ValueError, ValidationError, DmwError) as error:
        raise _stored_invalid(cause=error) from error
    return StoredFewShotExample(item_id=item_id, content=example)


def _stored_invalid(*, cause: BaseException | None = None) -> DmwError:
    return DmwError(
        ErrorCode.STORED_CONTENT_INVALID,
        f"A stored file does not match the format {FEW_SHOT_EXAMPLE_FORMAT}.",
        details={"format": FEW_SHOT_EXAMPLE_FORMAT},
        cause=cause,
    )
