"""What a Thread tells module B about its Workflow's steps (ADR-0032 D7; Johannes, 27 Oct,
point 8; built provisionally, awaiting acceptance): what its bindings are, which step
parts have an output, which steps settled, and the start's values. Module B decides from
these where each input's value comes from and what each step waits for
(`input_sources.py`); nothing here decides that. Pure.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import (
    AvailableKind,
    SubjectDataKind,
    ValueKind,
    WiringFacts,
)
from dmw.kernel.refs import SEGMENT_SEPARATOR, SegmentRef
from dmw.threads.domain.lifecycles import StepProgressState

if TYPE_CHECKING:
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.domain.settings import ThreadBindings

_SETTLED = frozenset({StepProgressState.DONE, StepProgressState.SKIPPED})


def available_kinds(bindings: ThreadBindings) -> tuple[AvailableKind, ...]:
    """The kinds the Thread's bindings fill: its subject, a document or a segment of its
    type; the selection, a document set; its corpus; its source version."""
    kinds: list[AvailableKind] = []
    subject = bindings.subject
    if subject is not None and SEGMENT_SEPARATOR in subject:
        steps = SegmentRef.parse(subject).segment_path.steps
        kinds.append(
            AvailableKind(
                kind=SubjectDataKind.SEGMENT, segment_type=steps[-1].segment_type if steps else None
            )
        )
    elif subject is not None:
        kinds.append(AvailableKind(kind=SubjectDataKind.DOCUMENT))
    if bindings.selection:
        kinds.append(AvailableKind(kind=SubjectDataKind.DOCUMENT_SET))
    if bindings.corpus_version is not None:
        kinds.append(AvailableKind(kind=SubjectDataKind.CORPUS))
    if bindings.source_version is not None:
        kinds.append(AvailableKind(kind=ValueKind.SOURCE_VERSION))
    return tuple(kinds)


def wiring_facts(view: PathView) -> WiringFacts:
    return WiringFacts(
        produced=frozenset(view.outputs),
        settled=frozenset(
            key for key, progress in view.step_progress.items() if progress.state in _SETTLED
        ),
        available=available_kinds(view.bindings),
        values=view.start_values,
    )
