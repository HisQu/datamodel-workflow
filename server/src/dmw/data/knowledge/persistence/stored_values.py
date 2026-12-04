"""Reading knowledge values back from stored documents: a value that no longer matches its
model is `stored_data_invalid`, never read past (NFR-5)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pydantic import ValidationError

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.data.knowledge.domain.values import KnowledgeModel


def stored_value[ModelT: KnowledgeModel](
    model: type[ModelT], value: dict[str, JsonValue]
) -> ModelT:
    try:
        return model.model_validate(value)
    except ValidationError as error:
        raise DmwError(
            ErrorCode.STORED_DATA_INVALID,
            f"A stored {model.__name__} does not match its schema.",
            details={"schema": model.__name__},
            cause=error,
        ) from error
