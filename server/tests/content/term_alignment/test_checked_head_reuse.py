"""A change set's checked head and the version its merge makes (checks.md TA-2, reuse of a
report): they share the model's report when they ask the same, a head that adds no term to
align, and never when the head's request names new terms. Fictional vocabularies only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.project.check_requests import CHANGE_CONTEXT_SOURCE
from dmw.content.public.project import ReplaceItem
from dmw.kernel.checks import CheckKind, CheckStatus
from tests.content.project.test_model_version_checks import EngineRuns
from tests.content.term_alignment.test_term_alignment import (
    BASE_MODULE,
    FEAST,
    MODEL,
    REFERENCE,
    _alignment_result,
    _merged,
    _module,
    _project,
)

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.checks import CheckReport
    from dmw.kernel.ids import ProjectId

pytestmark = pytest.mark.asyncio

RELABELLED: Final = BASE_MODULE + 'ex:Harvest rdfs:label "Harvest"@en .\n'
FAIR: Final = f'ex:Fair a owl:Class ; ex:trigger "fest."@la ; rdfs:seeAlso <{REFERENCE}Fest> .\n'


async def _merged_report(content: ContentModule, project: ProjectId) -> CheckReport:
    version = await content.project_content.latest_version(project)
    return (await content.project_change_sets.model_version_checks(version)).model


async def test_the_merge_of_a_head_without_new_terms_reads_the_heads_report(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The project binds trigger properties, so a change context would not be empty."""
    project, module = await _project(content_module)
    runs = EngineRuns(monkeypatch)
    head = await _merged(content_module, project, [ReplaceItem(module, _module(RELABELLED))])
    assert head.check_run is not None
    before = runs.count

    merged = await _merged_report(content_module, project)

    (ran,) = runs.requests[before:]  # the process graph's, which names its version
    assert CHANGE_CONTEXT_SOURCE in {source.name for source in ran.data}
    assert merged.results == head.check_run.report.results


async def test_a_head_with_new_terms_and_its_merged_version_never_share_a_report(
    content_module: ContentModule,
) -> None:
    """Every report the project's versions had is kept, and each request still gets its own."""
    project, module = await _project(content_module)
    await _merged_report(content_module, project)

    for turtle, term in (
        (RELABELLED + FEAST, "Feast"),
        (RELABELLED + FEAST + FAIR, "Fair"),
    ):
        head = await _merged(content_module, project, [ReplaceItem(module, _module(turtle))])
        result = _alignment_result(head)
        assert result.status is CheckStatus.FAILED
        assert [finding.focus for finding in result.findings] == [f"<{MODEL}{term}>"]

        merged = await _merged_report(content_module, project)
        (at_merge,) = (r for r in merged.results if r.kind is CheckKind.SHAPES)
        assert (at_merge.status, at_merge.findings) == (CheckStatus.PASSED, ())
