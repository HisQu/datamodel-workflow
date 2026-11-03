"""`builtin:run_checks@1` on instance data (E3), as a Workflow wires it in: Check the
instance data reads the extract step's output, and Extraction (new)'s vita check reads the
assembled vita (E4). Both reach the tool in their value form, without `output_kind`
(`structured_value`; the assembled vita likewise), and run_checks checks their statements with
module B's instance-data check, with each statement's claim. Anything else is refused as
`OUTPUT_INVALID` naming the input. Fictional data only."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.kernel.checks import CheckStatus, ClaimKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.threads.domain.turn_entries import InstanceDataSet, InstanceEvidence, InstanceStatement
from dmw.threads.preparation.step_catalogue.catalogue import CHECKED_INSTANCE_DATA_INPUT
from dmw.threads.preparation.turn_inputs import structured_value
from dmw.threads.services.tool_turns.check_tool import instance_data_report_value

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule

DOCUMENT: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("b" * 40))
MODEL: Final = CollectionVersionRef(CollectionId.generate(), GitObjectId("a" * 40))
TRIPLE: Final = (
    "<urn:dmw:entity:ortwin> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> "
    "<http://example.invalid/register#Person> ."
)


def _extracted() -> InstanceDataSet:
    """The extract step's output as the Run stores it: one explicit statement, one
    interpretive."""
    evidence = InstanceEvidence(segment=f"{DOCUMENT}#head", start=0, end=6, quote="Ortwin")
    return InstanceDataSet(
        output_kind="instance_data",
        document=str(DOCUMENT),
        model=str(MODEL),
        statements=(
            InstanceStatement(triples=(TRIPLE,), evidence=(evidence,), note=""),
            InstanceStatement(
                triples=(TRIPLE,), evidence=(evidence,), note="", claim=ClaimKind.INTERPRETIVE
            ),
        ),
    )


def _content(calls: list[dict[str, object]]) -> ContentModule:
    async def check(
        version: CollectionVersionRef, *, prefixes: str, statements: list[str], claims: list[object]
    ) -> SimpleNamespace:
        calls.append(
            {"version": version, "prefixes": prefixes, "statements": statements, "claims": claims}
        )
        return SimpleNamespace(status=CheckStatus.PASSED, report=None, problems=())

    return cast("ContentModule", SimpleNamespace(instance_data=SimpleNamespace(check=check)))


@pytest.mark.asyncio
async def test_run_checks_reads_the_instance_data_a_binding_wires_into_it() -> None:
    kind, wired = structured_value(_extracted())
    calls: list[dict[str, object]] = []

    report = await instance_data_report_value(_content(calls), wired)

    assert kind.value == "instance_data"
    assert isinstance(wired, dict)
    assert "output_kind" not in wired, "the value form a binding hands a tool"
    assert calls == [
        {
            "version": MODEL,
            "prefixes": "",
            "statements": [TRIPLE, TRIPLE],
            "claims": [ClaimKind.EXPLICIT, ClaimKind.INTERPRETIVE],
        }
    ]
    assert isinstance(report, dict)
    assert report["status"] == CheckStatus.PASSED.value
    assert report["version"] == str(MODEL)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "value",
    [
        "Ortwin is a person.",
        {"document": str(DOCUMENT), "statements": []},
    ],
    ids=["text", "no model"],
)
async def test_run_checks_refuses_a_value_that_is_no_instance_data(value: JsonValue) -> None:
    with pytest.raises(DmwError) as refused:
        await instance_data_report_value(_content([]), value)

    assert refused.value.code is ErrorCode.OUTPUT_INVALID
    assert refused.value.details == {"input": CHECKED_INSTANCE_DATA_INPUT}
