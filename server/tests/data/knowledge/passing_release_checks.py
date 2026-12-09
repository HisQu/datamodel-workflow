"""The checks half of module B's release port, for tests of other release behaviour: every
member, the merged release and a result before its acceptance pass at
`fictional.CONTENT_VERSION`. The release checks
themselves are tested with module B's real checker (tests/content/releases)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.data import InstanceDataCheck, ReleaseChecks
from dmw.kernel.checks import (
    CONSISTENCY_CHECK_ID,
    CheckKind,
    CheckReport,
    CheckResult,
    CheckStatus,
    DerivedGraph,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.report_limits import shipped_limits

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data import DatasetVersion, MemberProblem
    from dmw.kernel.checks import ClaimKind, ReasoningProfile
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.refs import GitObjectId

PASSING_REPORT: Final = CheckReport(
    engine="fictional checks", asserted_triple_count=0, inferred_triple_count=None, results=()
)
_REASONED: Final = CheckReport(
    engine="fictional checks",
    asserted_triple_count=1,
    inferred_triple_count=1,
    results=(
        CheckResult(
            check_id=CONSISTENCY_CHECK_ID,
            kind=CheckKind.CONSISTENCY,
            status=CheckStatus.PASSED,
            summary="No contradiction found.",
            cannot_run_reason=None,
            findings=(),
            finding_count=0,
            solution_count=None,
        ),
    ),
)
"""A result's checks that reasoned and found nothing (E3)."""


class PassingReleaseChecks:
    async def latest_content_version(self, project_id: ProjectId) -> CollectionVersionRef:
        del project_id
        return CollectionVersionRef.parse(fictional.CONTENT_VERSION)

    async def merged_content_version(
        self, project_id: ProjectId, commit: GitObjectId
    ) -> CollectionVersionRef:
        """Only the one fictional model version is merged."""
        del project_id
        latest = CollectionVersionRef.parse(fictional.CONTENT_VERSION)
        if commit != latest.commit:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "This commit is no merged model version of the project.",
                details={"resource_kind": "project_content_version", "commit": str(commit)},
            )
        return latest

    async def check_terms(
        self, content_version: CollectionVersionRef, statements: Sequence[str]
    ) -> tuple[MemberProblem, ...]:
        del content_version, statements
        return ()

    async def check_published(
        self, content_version: CollectionVersionRef, graph: bytes
    ) -> CheckReport:
        del content_version, graph
        return PASSING_REPORT

    async def derived(self, content_version: CollectionVersionRef, graph: bytes) -> DerivedGraph:
        """The fictional model binds no derivation rules: nothing follows."""
        del content_version, graph
        return DerivedGraph(n_triples=b"")

    async def check_instance_data(
        self,
        content_version: CollectionVersionRef,
        statements: Sequence[str],
        *,
        claims: Sequence[ClaimKind],
        reasoning_profile: ReasoningProfile | None,
    ) -> InstanceDataCheck:
        del content_version, statements, claims, reasoning_profile
        return InstanceDataCheck(status=CheckStatus.PASSED, problems=(), report=_REASONED)


def with_passing_checks(version: DatasetVersion) -> DatasetVersion:
    """The version as if it had passed its release checks, for tests of the export itself.
    The checks are not part of the package, so its bytes and digest stay the same."""
    checks = ReleaseChecks.of(
        fictional.CONTENT_VERSION, (), PASSING_REPORT, PASSING_REPORT, shipped_limits()
    )
    return version.model_copy(update={"checks": checks})
