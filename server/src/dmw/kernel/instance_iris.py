"""The IRIs of DMW's own instances that more than one module writes (K-4, ADR-0012): pure
functions of IDs and version references under the configured `data.identifiers.iri_base`.

Project content (B) writes them into the process graph and knowledge data (D) into its
graphs, so they live here and both use one implementation. D's `KnowledgeIris` adds the
forms only it issues and the resolver. Vocabularies are not instances: their namespaces
are fixed constants, never under the base.

A run's activities are here too (V6, W-13), so a run export and D's provenance name them
alike: the Thread, one run of a step (its flattened key and the entry that requested it), an
agent's turn, and a person's answer; and the workflow step a run corresponds to (P-Plan).
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final
from urllib.parse import quote

from dmw.kernel.errors import DmwError
from dmw.kernel.rdf import Iri
from dmw.kernel.refs import (
    SEGMENT_SEPARATOR,
    VERSION_SEPARATOR,
    CollectionVersionRef,
    SegmentRef,
    ThreadEntryRef,
    VersionRef,
)

if TYPE_CHECKING:
    from dmw.kernel.ids import ItemId, ProjectId, ThreadId, TurnId, UserId

LOCAL_ENTITY_NAMESPACE: Final = "urn:dmw:entity:"
"""Where an extraction step names the individuals it creates (knowledge-data.md K-9): the
agent writes `entity:fabelbach`, with `entity:` bound to this namespace. The graph builder
replaces each local name by the stable IRI of the result's lineage (Q-118)."""
LOCAL_ENTITY_NAME: Final = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._~-]{0,99}$")
DEFAULT_LLM: Final = "default"
"""An IRI's segment for a route or agent that runs its own default LLM."""


def workflow_step_of(workflow: Iri, step_key: str) -> Iri:
    """A step's placement under its key in one Workflow version (`dmwp:WorkflowStep`), the
    process graph's and a run's alike."""
    return workflow.child("steps", step_key)


class InstanceIris:
    """IRIs under `base` (scheme, host and path, no final slash)."""

    __slots__ = ("_base", "_item_version")

    def __init__(self, base: str) -> None:
        self._base = Iri(base)
        self._item_version = re.compile(
            re.escape(f"{self._base.value}/items/") + r"([^/<>\s\"]+)/versions/[^/<>\s\"#]+"
        )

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

    def without_versions(self, text: str) -> str:
        """`text` with every item version IRI under the base read as its item's IRI (what
        lies under a version stays under the item): what a finding says about an item,
        whichever of its versions it was found on."""
        return self._item_version.sub(
            lambda match: f"{self._base.value}/items/{match.group(1)}", text
        )

    def collection_version(self, reference: CollectionVersionRef) -> Iri:
        return self._base.child(
            "collections", str(reference.collection_id), "versions", str(reference.commit)
        )

    def segment(self, reference: SegmentRef) -> Iri:
        return self.item_version(reference.document).child("segments", str(reference.segment_path))

    def version_reference(self, text: str) -> Iri:
        """The IRI of any reference in its canonical text form: a segment, a Thread entry
        (the Thread's version up to it), a collection version or an item version; what a
        tool's `references_read` names (mcp-endpoint.md)."""
        before, separator, _ = text.partition(SEGMENT_SEPARATOR)
        if separator and VERSION_SEPARATOR not in before:
            return self.thread_entry(ThreadEntryRef.parse(text))
        if separator:
            return self.segment(SegmentRef.parse(text))
        try:
            return self.item_version(VersionRef.parse(text))
        except DmwError:
            return self.collection_version(CollectionVersionRef.parse(text))

    def extracted_entity(self, thread_id: ThreadId, entry_number: int, local_name: str) -> Iri:
        """An individual an extraction result created: `…/extractions/{thread}/{entry}/entities/
        {local}` (Q-118 (b)); a revision of that result keeps the local names of its parent."""
        return self._base.child(
            "extractions", str(thread_id), str(entry_number), "entities", local_name
        )

    def thread(self, thread_id: ThreadId) -> Iri:
        return self._base.child("threads", str(thread_id))

    def thread_entry(self, entry: ThreadEntryRef) -> Iri:
        return self.thread(entry.thread_id).child("entries", str(entry.entry_number))

    def step_run(self, request: ThreadEntryRef, step_key: str) -> Iri:
        """One run of a step in a Thread: its flattened key (`<outer>.<inner>`) and the entry
        that requested it, since each attempt starts with a request of its own."""
        return self.thread(request.thread_id).child(
            "steps", quote(step_key, safe=""), "runs", str(request.entry_number)
        )

    def step_run_input(self, request: ThreadEntryRef, step_key: str, name: str) -> Iri:
        """A value a step run used that no earlier entry holds (a start value, a selector's,
        a file the host's workspace gave): the run's input of this name. A value an earlier
        output gave is that output's entry (`thread_entry`), so lineage joins there."""
        return self.step_run(request, step_key).child("inputs", quote(name, safe=""))

    def turn(self, thread_id: ThreadId, turn_id: TurnId) -> Iri:
        return self.thread(thread_id).child("turns", str(turn_id))

    def answer(self, entry: ThreadEntryRef) -> Iri:
        """A person's answer to a step: the activity whose record is the entry."""
        return self.thread(entry.thread_id).child("answers", str(entry.entry_number))

    def tool_call(self, entry: ThreadEntryRef) -> Iri:
        """One DMW tool call an agent made in a turn: the activity whose record is the entry."""
        return self.thread(entry.thread_id).child("tool-calls", str(entry.entry_number))

    def builtin_tool(self, name: str, version: int) -> Iri:
        """A built-in tool, by name and version: the same for every project (P-3)."""
        return self._base.child("builtin-tools", name, str(version))

    def workflow_step(self, workflow: VersionRef, step_key: str) -> Iri:
        return workflow_step_of(self.item_version(workflow), step_key)

    def llm_route(self, kind: str, name: str, llm: str | None) -> Iri:
        """An LLM route (`dmwp:LlmRoute`): its kind, its agent or API route, and the LLM it
        asks for, `default` for the agent's own."""
        return self._base.child(
            "routes", *(quote(part, safe="") for part in (kind, name, llm or DEFAULT_LLM))
        )

    def user(self, user_id: UserId) -> Iri:
        return self._base.child("users", str(user_id))
