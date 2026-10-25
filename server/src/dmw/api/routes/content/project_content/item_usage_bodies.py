"""Response bodies of an item's usage (authoring-ui AU-5, build plan M2-B5): its versions
with who or what made each, and the process items that read it."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.api.routes.content.project_content.project_bodies import ItemMadeByBody
from dmw.content.public.project import ProjectItemKind
from dmw.content.public.services import ItemReadKind

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.public.services import ItemReader, ItemUsageReport


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ItemVersionOriginBody(_Body):
    reference: str
    introduced_in: str = Field(description="The model version that brought this version.")
    made_by: ItemMadeByBody | None = Field(
        description="The merged change set that brought it, with the Thread and Workflow its "
        "origin names (both null for a change set a person made); null if no merge brought "
        "it."
    )


class ItemReadBody(_Body):
    kind: ItemReadKind
    selected_version: str | None = Field(
        description="For `selector` and `bundled`: the version pinned; null if the selector "
        "floats and reads the version the Thread is bound to."
    )
    via: str | None = Field(
        description="For `skill`, `step` and `sub_workflow`: the pinned version that reads "
        "the item."
    )


class ItemReaderBody(_Body):
    kind: ProjectItemKind
    reference: str
    name: str
    read: ItemReadBody

    @classmethod
    def of(cls, reader: ItemReader) -> Self:
        read = reader.read
        return cls(
            kind=reader.kind,
            reference=str(reader.reference),
            name=reader.name,
            read=ItemReadBody(
                kind=read.kind,
                selected_version=(
                    str(read.selected_version) if read.selected_version is not None else None
                ),
                via=str(read.via) if read.via is not None else None,
            ),
        )


class ItemUsageBody(_Body):
    model_version: str = Field(description="The model version the readers were read at.")
    reference: str = Field(description="The item at that model version.")
    kind: ProjectItemKind
    versions: list[ItemVersionOriginBody] = Field(
        description="Every version `main` held, newest first."
    )
    read_by: list[ItemReaderBody] = Field(
        description="Steps, skills and Workflows at the model version that read the item."
    )

    @classmethod
    def of(cls, report: ItemUsageReport, made_by: Sequence[ItemMadeByBody | None]) -> Self:
        """`made_by`: per version of `report.versions`, in the same order."""
        return cls(
            model_version=str(report.model_version),
            reference=str(report.reference),
            kind=report.kind,
            versions=[
                ItemVersionOriginBody(
                    reference=str(origin.reference),
                    introduced_in=str(origin.introduced_in),
                    made_by=version_made_by,
                )
                for origin, version_made_by in zip(report.versions, made_by, strict=True)
            ],
            read_by=[ItemReaderBody.of(reader) for reader in report.readers],
        )
