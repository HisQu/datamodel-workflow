"""Shared immutable byte cache and exact modelling preparation for storage tests."""

from datamodel_workflow.generation.modelling import (
    PreparedModellingRun,
    prepare_modelling,
)
from datamodel_workflow.generation.prompts import bundled_modelling_prompt
from tests.support.modelling import SOURCE, modelling_context, modelling_inputs
from tests.support.snapshots import cache


class CachedBlobs:
    def __init__(self) -> None:
        self.cache = cache()

    async def put_blob(self, content: bytes) -> str:
        return self.cache.put_blob(content)

    async def get_blob(self, sha256: str) -> bytes | None:
        return self.cache.get_blob(sha256)


def prepared_modelling() -> PreparedModellingRun:
    return prepare_modelling(
        modelling_inputs(
            context=modelling_context(
                context_text="Exact model context: \u00e4\r\n{unexpanded braces}",
                guidelines="Pinned guidelines with \u03b2.",
            )
        ),
        prompt_yaml=bundled_modelling_prompt(),
        source=SOURCE,
    )
