"""A change set's checked head and the version its merge makes (checks.md TA-2, reuse of a
report): they share the model's report when they ask the same, a head that adds no term to
align, and never when the head's request names new terms. Fictional vocabularies only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.project.check_requests import CHANGE_CONTEXT_SOURCE
from dmw.content.public.project import ReplaceItem
from dmw.kernel.checks import CheckKind, CheckStatus
from dmw.kernel.refs import CollectionVersionRef
from tests.content.project.test_model_version_checks import EngineRuns
from tests.content.term_alignment.test_term_alignment import (
    AUTHOR,
    BASE_MODULE,
    FEAST,
    MODEL,
    _merged,
    _module,
    _project,
)
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.checks import CheckReport
    from dmw.kernel.ids import ProjectId

pytestmark = pytest.mark.asyncio

RELABELLED: Final = BASE_MODULE + 'ex:Harvest rdfs:label "Harvest"@en .\n'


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


@pytest.mark.parametrize("looked_first", [False, True], ids=["checked first", "looked at first"])
async def test_a_head_with_new_terms_never_shares_a_report_with_a_version(
    content_module: ContentModule, *, looked_first: bool
) -> None:
    """One content asked both ways, whichever report is kept first: the change set's check finds
    the new term, and the same content read as a version, unmerged or merged, does not."""
    project, module = await _project(content_module)
    change_sets = content_module.project_change_sets
    proposed = await change_sets.propose_change_set(
        project_id=project,
        title="Add a feast",
        edits=[ReplaceItem(module, _module(RELABELLED))],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    head = await change_sets.commit_item_edits(
        proposed.record.change_set_id,
        expected_head=proposed.diff.head,
        edits=[ReplaceItem(module, _module(RELABELLED + FEAST))],
        actor=AUTHOR,
        run_checks=False,
        admit_pins=admit_any_pins,
    )
    if looked_first:
        collection = (await content_module.project_content.latest_version(project)).collection_id
        version = CollectionVersionRef(collection_id=collection, commit=head.diff.head)
        _assert_passes((await change_sets.model_version_checks(version)).model)

    checked = await change_sets.run_checks(head.record.change_set_id)
    assert checked is not None
    (result,) = (r for r in checked.report.results if r.kind is CheckKind.SHAPES)
    assert result.status is CheckStatus.FAILED
    assert [finding.focus for finding in result.findings] == [f"<{MODEL}Feast>"]

    await content_module.change_sets.merge_change_set(
        head.record.change_set_id, reviewed_head=head.diff.head, actor=AUTHOR, reason="Fictional."
    )
    _assert_passes(await _merged_report(content_module, project))


def _assert_passes(report: CheckReport) -> None:
    (result,) = (r for r in report.results if r.kind is CheckKind.SHAPES)
    assert (result.status, result.findings) == (CheckStatus.PASSED, ())
