"""One annotation set as the `dmw-annotation-set/1` artifact a change set creates (Q-43,
processes.md P-7): the one conversion, used by the background proposal of content
annotations (`mcp_calls/annotation_proposals.py`), a batch that groups them
(`batches/services/chunks.py`) and the `save_annotations` built-in.

The artifact is named after the document's key, its display name, and derived from the
versions the run read: its content version, the documents and label list the set names, and
its subject.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.public.process import (
    ANNOTATION_SET_SCHEMA,
    ArtifactContent,
    ArtifactMediaType,
)
from dmw.content.public.project import CreateItem, fitted_name
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.threads.domain.turn_entries import AnnotationSet


@dataclass(frozen=True, slots=True)
class AnnotationSetEdit:
    """One annotation set as the artifact a change set creates."""

    artifact: ArtifactContent
    name: str

    @property
    def edit(self) -> CreateItem:
        return CreateItem(content=self.artifact)


async def annotation_set_edit(
    content: ContentModule,
    annotations: AnnotationSet,
    *,
    content_version: str,
    subject: str | None,
) -> AnnotationSetEdit:
    """The `dmw-annotation-set/1` artifact of one set, named after its document and derived
    from the versions the run read: `content_version` and `subject`, its own record's."""
    sources = tuple(
        dict.fromkeys(
            reference
            for reference in (
                content_version,
                *(annotations.documents or (annotations.document,)),
                annotations.label_list,
                subject,
            )
            if reference is not None
        )
    )
    opened = await content.corpora.open_document(VersionRef.parse(annotations.document))
    name = fitted_name(f"Annotations of {opened.document.key}")
    artifact = ArtifactContent(
        kind="artifact",
        name=name,
        description="Thread annotations anchored to the source document and label list versions.",
        media_type=ArtifactMediaType.JSON,
        schema=ANNOTATION_SET_SCHEMA,
        derived_from=sources,
        content=annotations.model_dump(mode="json", exclude={"output_kind"}),
    )
    return AnnotationSetEdit(artifact=artifact, name=name)
