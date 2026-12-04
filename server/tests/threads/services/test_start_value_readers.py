"""A Run's start reads the values bound for a built-in tool's input with that tool's own
reader before the Thread writes them (Sol review, 3 Dec): the import's version line is read by
module B's one reader, so a line it refuses, such as an address carrying a credential, stops
the start and is never stored. Pure; fictional repositories."""

from __future__ import annotations

from types import MappingProxyType

import pytest

from dmw.content.public.process import BuiltinToolRef, StepStart, WorkflowRole
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads.domain.path_types import OutlineStep, WorkflowOutline
from dmw.threads.preparation.step_catalogue.upstream_import_catalogue import (
    IMPORT_UPSTREAM_MODULES,
    VERSION_INPUT,
)
from dmw.threads.services.thread_actions.start_values import read_builtin_inputs

_BLOB = "a" * 40


def _step(key: str, tool: BuiltinToolRef | None) -> OutlineStep:
    return OutlineStep(
        key=key,
        step=VersionRef(item_id=ItemId.generate(), version=GitObjectId(_BLOB)),
        start=StepStart.AUTOMATIC,
        kind="tool",
        role=WorkflowRole.MAIN,
        input_bindings=MappingProxyType({}),
        requirements=None,
        runs_on_server=tool is not None,
        builtin_tool=tool,
    )


OUTLINE = WorkflowOutline(
    workflow=VersionRef(item_id=ItemId.generate(), version=GitObjectId(_BLOB)),
    steps=(_step("import", IMPORT_UPSTREAM_MODULES), _step("other", None)),
)


@pytest.mark.parametrize(
    "line",
    [
        "",
        "main",
        "git@github.com:Fictional/Ontology.git",
        "https://github.com/Fictional/Ontology/tree/offices-and-status",
    ],
)
def test_a_line_the_import_reads_starts(line: str) -> None:
    read_builtin_inputs(OUTLINE, {f"import.{VERSION_INPUT}": line})


@pytest.mark.parametrize(
    "line",
    [
        "https://someone:secret@github.com/Fictional/Ontology",
        "https://github.com/Fictional/Ontology/blob/main/core.ttl",
        "https://github.com/Fictional/Ontology ghp_" + "a1B2" * 9,
    ],
)
def test_a_line_the_import_refuses_stops_the_start(line: str) -> None:
    with pytest.raises(DmwError) as refused:
        read_builtin_inputs(OUTLINE, {f"import.{VERSION_INPUT}": line})

    assert refused.value.code is ErrorCode.REPOSITORY_REFERENCE_UNREADABLE
    assert "secret" not in str(refused.value)
    assert "ghp_" not in str(refused.value)


def test_another_step_or_input_is_not_read_as_a_repository_line() -> None:
    read_builtin_inputs(
        OUTLINE,
        {
            f"other.{VERSION_INPUT}": "https://someone:secret@github.com/F/O",
            "import.note": "https://someone:secret@github.com/F/O",
        },
    )
