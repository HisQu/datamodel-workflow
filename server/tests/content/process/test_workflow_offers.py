"""Which Workflows a project offers (workflow-names design WN-5): one per name, the project's
own over a library's, and among the project's own the latest it made."""

from __future__ import annotations

from typing import Final

from dmw.content.process.workflow_offers import (
    ListedWorkflow,
    offered_workflows,
    workflow_name_key,
)
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.refs import GitObjectId, VersionRef

LIBRARY: Final = ProjectId.generate()
FARTHER_LIBRARY: Final = ProjectId.generate()


def _listed(name: str, library: ProjectId | None = None) -> ListedWorkflow:
    reference = VersionRef(ItemId.generate(), GitObjectId.parse("1" * 40))
    return ListedWorkflow(reference=reference, name=name, library=library)


def test_names_compare_without_case_or_runs_of_spaces() -> None:
    """Spec: WN-1, the name compared without regard to case and runs of spaces."""
    assert workflow_name_key("  Extraction:   extract  INSTANCE data ") == workflow_name_key(
        "extraction: extract instance data"
    )
    assert workflow_name_key("Extract data") != workflow_name_key("Extract the data")


def test_a_project_offers_one_workflow_per_name_its_own_before_a_librarys() -> None:
    """Spec: WN-5, the one offer policy: its own current Workflows and its pinned libraries'
    current ones, leaving out a library Workflow whose name one of the project's own holds;
    the nearer library first, as a run resolves pins (PG-5)."""
    own = _listed("Annotate a document")
    library_same = _listed("annotate a  document", LIBRARY)
    library_other = _listed("Review annotations", LIBRARY)
    farther_same = _listed("Review annotations", FARTHER_LIBRARY)
    farther_other = _listed("Model the domain", FARTHER_LIBRARY)

    offered = offered_workflows([own, library_same, library_other, farther_same, farther_other])

    assert offered == {own.reference, library_other.reference, farther_other.reference}


def test_of_two_own_workflows_with_one_name_the_latest_made_is_offered() -> None:
    """Spec: WN-6, one entry per name. Two of the project's own from before the rule hold one
    name: the one it made last is the correct new one (Johannes, 3 Nov 23:48: "we don'T show
    all the deprecated workflows but the correct new ones ntead")."""
    older = _listed("Extract instance data")
    newer = _listed("Extract instance data")

    assert offered_workflows([newer, older]) == {newer.reference}
