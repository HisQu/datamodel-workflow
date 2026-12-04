"""The item an `item` output of a tool turn holds (P-6): what a step's proposal proposes
and what a maintained item's rebuild commits (ADR-0044), validated one way for both."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter, ValidationError

from dmw.content.public.process import ItemValue
from dmw.content.public.project import ItemContent
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from pydantic import JsonValue

_ITEM_CONTENT: Final = TypeAdapter[ItemContent](ItemContent)


def item_output_content(output: str, value: JsonValue) -> ItemContent:
    """The item an `item` output holds; `OUTPUT_INVALID` if it holds no valid item."""
    try:
        return _ITEM_CONTENT.validate_python(ItemValue.model_validate(value).content)
    except ValidationError as error:
        raise not_an_item(output, error) from error


def not_an_item(output: str, error: ValidationError) -> DmwError:
    """`OUTPUT_INVALID` for an output that holds no valid item."""
    return DmwError(
        ErrorCode.OUTPUT_INVALID,
        "The output is not a valid item.",
        details={"output": output, "problems": str(error.error_count())},
        cause=error,
    )
