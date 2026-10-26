"""Bodies of the release and ResearchSpace routes (knowledge-data.md K-12, K-13).

No `from __future__ import annotations`: FastAPI reads these annotations at runtime.
"""

from typing import Self

from pydantic import Field

from dmw.api.routes.data.bodies import DataBody, DatasetMetadataBody, DatasetVersionSummaryBody
from dmw.data import (
    KnowledgeIris,
    Publication,
    PublishingView,
    ReleaseView,
    RuntimeStatus,
)


class ReleaseRequestBody(DataBody):
    metadata: DatasetMetadataBody
    members: list[str] = Field(
        min_length=1, description="Accepted extraction results, as `<thread>#<n>`."
    )
    model_version: str | None = Field(
        default=None,
        description="A commit on the project content's `main` to check against; null: the "
        "newest model version.",
    )
    expected_latest_version: int = Field(
        ge=0, description="The project's newest release number; 0 before its first release."
    )


class ReleaseBody(DataBody):
    """One release of the project: a dataset version, with its newest publication."""

    dataset_id: str
    title: str
    version: DatasetVersionSummaryBody
    researchspace: Publication | None = Field(
        description="Its newest ResearchSpace publication, or null."
    )
    live_in_researchspace: bool = Field(
        description="ResearchSpace shows this release for the project now; a later "
        "publication replaced an earlier one."
    )

    @classmethod
    def of(cls, view: ReleaseView, iris: KnowledgeIris) -> Self:
        release = view.version.release
        return cls(
            dataset_id=release.dataset_id,
            title=release.metadata.title,
            version=DatasetVersionSummaryBody.of(view.version, iris),
            researchspace=view.publication,
            live_in_researchspace=view.live,
        )


class ReleaseListBody(DataBody):
    items: list[ReleaseBody] = Field(description="Newest first.")


class ResearchSpaceProjectBody(DataBody):
    available: bool = Field(description="The installation has a ResearchSpace.")
    publishes: bool = Field(description="The project publishes its releases to it.")
    live: Publication | None = Field(
        description="The publication ResearchSpace shows for the project, while it publishes."
    )

    @classmethod
    def of(cls, view: PublishingView) -> Self:
        return cls(available=view.available, publishes=view.publishes, live=view.live)


class ResearchSpaceSettingBody(DataBody):
    publishes: bool


class ResearchSpaceStatusBody(DataBody):
    available: bool
    status: RuntimeStatus | None = Field(description="Null when there is no ResearchSpace.")
