"""Version 1 of earlier-part reference material. No source text is manufactured."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.domain.entries import HumanInputPayload
from dmw.threads.domain.turn_entries import InstanceDataSet, StepOutputPayload

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.threads.persistence.storage import ThreadsStorage

HEADING = "Earlier parts of this vita (context, not a source to quote)"


async def read_context(storage: ThreadsStorage, references: Sequence[str]) -> str:
    if not references:
        return ""
    blocks = [HEADING]
    for reference in references:
        ref = ThreadEntryRef.parse(reference)
        stored = await storage.entries.find(ref.thread_id, ref.entry_number)
        payload = stored.entry().payload if stored else None
        output = (
            payload.output
            if isinstance(payload, StepOutputPayload)
            else payload.result
            if isinstance(payload, HumanInputPayload)
            else None
        )
        if not isinstance(output, InstanceDataSet):
            raise DmwError(
                ErrorCode.INVALID_VALUE, "Earlier context must name checked instance data."
            )
        blocks.append(render_output(reference, output))
    return "\n\n".join(blocks)


def render_output(reference: str, output: InstanceDataSet) -> str:
    lines = [f"Output {reference}"]
    for index, statement in enumerate(output.statements, 1):
        lines.append(f"Statement {index}")
        names = sorted(set(re.findall(r"<urn:dmw:entity:([^>]+)>", "\n".join(statement.triples))))
        lines.extend(f"{name}: <urn:dmw:entity:{name}>" for name in names)
        lines.extend(statement.triples)
        lines.extend(
            f"Evidence: {span.segment} [{span.start}:{span.end}]" for span in statement.evidence
        )
    return "\n".join(lines)
