"""The values of the Workflow "Release the knowledge data" (ADR-0026 slice 3b, D6; Johannes,
27 Oct: "we will make release a thread step").

A `release_request` grows step by step, as the release dialog's pages did: "Choose what to
release" names the model version and the accepted results, "Describe the release" adds the
metadata, "Choose where to publish" adds whether it goes to ResearchSpace. Each step answers
with the whole request, so the next step reads it as one input; a part not chosen yet is
`None`. A `release` is the dataset version the release step made.

Module D owns releases and checks the request when it releases (knowledge-data.md K-12): the
shapes here are only what a step may hold, never D's rules again.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import Field, StringConstraints

from dmw.content.process.definition_values import DefinitionModel

ModelVersionText = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$")]
"""A merged commit of the project content: the content version whose data model the members are
checked against (D21). The field keeps its stored name, `model_version`."""

ResultKeyText = Annotated[str, StringConstraints(min_length=1, max_length=200)]
"""An accepted extraction result, `<thread>#<n>` or `<thread>#<n>/r<revision>`."""


class ReleaseMetadataValue(DefinitionModel):
    title: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    licence: Annotated[str, StringConstraints(min_length=1, max_length=500)]
    """An SPDX licence identifier, such as `CC-BY-4.0`, or the IRI of a licence."""
    description: Annotated[str, StringConstraints(max_length=20_000)]
    keywords: tuple[Annotated[str, StringConstraints(min_length=1, max_length=100)], ...] = Field(
        max_length=50
    )


class ReleaseRequestValue(DefinitionModel):
    """What a release is made of; `None` for a part a later step chooses."""

    model_version: ModelVersionText
    members: tuple[ResultKeyText, ...] = Field(min_length=1)
    """Module D bounds how many a release holds (`maximum_members_per_version`)."""
    expected_latest_version: Annotated[int, Field(ge=0)]
    """The project's newest release number when the members were chosen; 0 before the first.
    A release made meanwhile refuses this one, so nobody releases over it unseen."""
    metadata: ReleaseMetadataValue | None = None
    publish_to_researchspace: bool | None = None


class ReleaseValue(DefinitionModel):
    """A dataset version a release step made."""

    dataset_id: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    version: Annotated[int, Field(ge=1)]
    title: Annotated[str, StringConstraints(min_length=1, max_length=200)]
