"""The ways a Run leaves a project, wired for `build_threads_module`: retiring an imported Run,
and erasing Runs with what they wrote (F158 part 3). Both share one `RunRemoval`. Built without
I/O, like the rest of the composition root, which builds the record adapters and hands them in.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.threads.import_retirements.service import ImportRetirements
from dmw.threads.run_erasure.service import RunErasure
from dmw.threads.run_removal.service import RunRemoval

if TYPE_CHECKING:
    from dmw.threads.import_retirements.persistence.records import ImportedRunRecords
    from dmw.threads.knowledge_recording.service import KnowledgeDataIntake
    from dmw.threads.ports import RunResultErasure
    from dmw.threads.run_erasure.persistence.records import ErasureRecords
    from dmw.threads.run_removal.persistence.records import RunRecords
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from dmw.threads.services.tool_turns.tool_uploads import ToolUploads


@dataclass(frozen=True)
class RunRemovals:
    import_retirements: ImportRetirements
    run_erasure: RunErasure | None
    """None when the composition root was given no result erasure (module D's)."""


def build_run_removals(  # noqa: PLR0913 - every owner a removal asks, by keyword
    context: ServiceContext,
    *,
    run_records: RunRecords,
    erasure_records: ErasureRecords,
    imported_records: ImportedRunRecords,
    hosting: Hosting,
    knowledge: KnowledgeDataIntake,
    run_results: RunResultErasure | None,
    uploads: ToolUploads,
) -> RunRemovals:
    removal = RunRemoval(context, records=run_records, hosting=hosting)
    erasure = (
        None
        if run_results is None
        else RunErasure(
            context,
            records=erasure_records,
            hosting=hosting,
            removal=removal,
            results=run_results,
            uploads=uploads,
        )
    )
    retirements = ImportRetirements(
        context, records=imported_records, removal=removal, knowledge=knowledge
    )
    return RunRemovals(import_retirements=retirements, run_erasure=erasure)
