"""The checks half of module B's release port, for tests of other release behaviour: every
member and the merged release pass at `fictional.CONTENT_VERSION`. The release checks
themselves are tested with module B's real checker (tests/content/releases)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.data import InstanceDataCheck, ReleaseChecks
from dmw.kernel.checks import CheckReport
from dmw.kernel.refs import CollectionVersionRef
from tests.data.knowledge import fictional_facts as fictional

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data import DatasetVersion
    from dmw.kernel.ids import ProjectId

PASSING_REPORT: Final = CheckReport(
    engine="fictional checks", asserted_triple_count=0, inferred_triple_count=None, results=()
)


class PassingReleaseChecks:
    async def latest_content_version(self, project_id: ProjectId) -> CollectionVersionRef:
        del project_id
        return CollectionVersionRef.parse(fictional.CONTENT_VERSION)

    async def check_instance_data(
        self, content_version: CollectionVersionRef, statements: Sequence[str], published: bytes
    ) -> InstanceDataCheck:
        del content_version, statements, published
        return InstanceDataCheck(problems=(), shapes=PASSING_REPORT)

    async def check_consistency(
        self, content_version: CollectionVersionRef, graph: bytes
    ) -> CheckReport:
        del content_version, graph
        return PASSING_REPORT


def with_passing_checks(version: DatasetVersion) -> DatasetVersion:
    """The version as if it had passed its release checks, for tests of the export itself.
    The checks are not part of the package, so its bytes and digest stay the same."""
    checks = ReleaseChecks.of(fictional.CONTENT_VERSION, (), (), PASSING_REPORT)
    return version.model_copy(update={"checks": checks})
