"""Version 1 of earlier-part reference material. No source text is manufactured."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.domain.entries import HumanInputPayload
from dmw.threads.domain.turn_entries import InstanceDataSet, StepOutputPayload

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.ids import ProjectId
    from dmw.threads.persistence.storage import ThreadsStorage

HEADING = "Earlier parts of this vita (context, not a source to quote)"


async def read_context(
    storage: ThreadsStorage, references: Sequence[str], *, project_id: ProjectId
) -> str:
    """The earlier outputs a Run of `project_id` reads: outputs of that project's own Runs, by
    the project each entry was stored with. Any other entry reads as a missing one."""
    if not references:
        return ""
    blocks = [HEADING]
    for reference in references:
        ref = ThreadEntryRef.parse(reference)
        stored = await storage.entries.find(ref.thread_id, ref.entry_number)
        own = stored is not None and stored.project_id == project_id.value
        payload = stored.entry().payload if stored is not None and own else None
        output = (
            payload.output
            if isinstance(payload, StepOutputPayload)
            else payload.result
            if isinstance(payload, HumanInputPayload)
            else None
        )
        if not isinstance(output, InstanceDataSet):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Earlier context must name checked instance data.",
                details={"reason": "earlier_results_unavailable"},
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
