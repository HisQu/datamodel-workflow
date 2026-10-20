"""The IRIs of DMW's own instances that more than one module writes (K-4, ADR-0012): pure
functions of IDs and version references under the configured `data.identifiers.iri_base`.

Project content (B) writes them into the process graph and knowledge data (D) into its
graphs, so they live here and both use one implementation. D's `KnowledgeIris` adds the
forms only it issues and the resolver. Vocabularies are not instances: their namespaces
are fixed constants, never under the base.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError
from dmw.kernel.rdf import Iri
from dmw.kernel.refs import CollectionVersionRef, SegmentRef, VersionRef

if TYPE_CHECKING:
    from dmw.kernel.ids import ItemId, ProjectId, ThreadId, UserId
    from dmw.kernel.refs import ThreadEntryRef


class InstanceIris:
    """IRIs under `base` (scheme, host and path, no final slash)."""

    __slots__ = ("_base",)

    def __init__(self, base: str) -> None:
        self._base = Iri(base)

    @property
    def base(self) -> Iri:
        return self._base

    def project(self, project_id: ProjectId) -> Iri:
        return self._base.child("projects", str(project_id))

    def item(self, item_id: ItemId) -> Iri:
        """An item across its versions."""
        return self._base.child("items", str(item_id))

    def item_version(self, reference: VersionRef) -> Iri:
        return self.item(reference.item_id).child("versions", str(reference.version))

    def collection_version(self, reference: CollectionVersionRef) -> Iri:
        return self._base.child(
            "collections", str(reference.collection_id), "versions", str(reference.commit)
        )

    def segment(self, reference: SegmentRef) -> Iri:
        return self.item_version(reference.document).child("segments", str(reference.segment_path))

    def version_reference(self, text: str) -> Iri:
        """The IRI of any reference in its canonical text form: a segment, a collection
        version or an item version."""
        if "#" in text:
            return self.segment(SegmentRef.parse(text))
        try:
            return self.item_version(VersionRef.parse(text))
        except DmwError:
            return self.collection_version(CollectionVersionRef.parse(text))

    def thread(self, thread_id: ThreadId) -> Iri:
        return self._base.child("threads", str(thread_id))

    def thread_entry(self, entry: ThreadEntryRef) -> Iri:
        return self.thread(entry.thread_id).child("entries", str(entry.entry_number))

    def user(self, user_id: UserId) -> Iri:
        return self._base.child("users", str(user_id))
