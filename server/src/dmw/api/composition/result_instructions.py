"""The instruction files an extraction result was given (knowledge-data.md, reading rounds;
PRV-183): module D's recorded turn of the result joined with module C's record of what that turn
was asked and module B's skills and files.

The turn's request records the skills it was given and the versions each part of its prompt was
filled from; a file a skill bundles is the one the project held at the recorded content version.
Where the Run holds no such request (it is gone, say), the recorded step version still pins the
skills. What the agent's own
tool calls read is left out: a search records each hit as read. So this says what the agent was
given; which rule it applied is recorded nowhere.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import (
    AgentStepDefinition,
    ArtifactMediaType,
    BundledArtifact,
)
from dmw.content.public.project import ProjectItemKind
from dmw.data import AgentGeneration, revision_base
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId
from dmw.kernel.refs import CollectionVersionRef, ResultKey, VersionRef
from dmw.threads.public.turn_requests import TurnRequestedPayload

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.api.content_reads import ContentReads
    from dmw.data import KnowledgeData
    from dmw.threads import ThreadsModule

_LOGGER: Final = logging.getLogger(__name__)
_NOT_SHOWN: Final = frozenset(
    {
        ErrorCode.RESOURCE_NOT_FOUND,
        ErrorCode.PERMISSION_DENIED,
        ErrorCode.INVALID_VERSION_REFERENCE,
    }
)
"""A version no longer held, one the caller may not read, or a reference to something else than
an item (a segment, a memory): left out, so the rest still shows."""


@dataclass(frozen=True, slots=True)
class ResultInstructions:
    """The instruction files of results, as one caller may read them."""

    knowledge: KnowledgeData
    threads: ThreadsModule
    content: ContentReads
    _markdown: dict[str, bool] = field(default_factory=dict)
    """Whether a reference read is a Markdown file the caller may read, asked once each."""

    async def given_to(self, results: Sequence[str]) -> list[str]:
        """The exact version of each instruction file the results' extractions were given, each
        once: the skills, each before the files it bundles, then the prompt parts' files. The
        caller need not be able to open the Run: only versions they may read are named."""
        found: dict[str, None] = {}
        filled: dict[str, None] = {}
        bundles: set[tuple[tuple[str, ...], str]] = set()
        for result in results:
            made = await self._made_by(result)
            if made is None:
                continue
            thread, turn = made
            request = await self._request(thread, turn)
            if request is None:
                skills = await self._step_skills(turn.step)
            else:
                skills = tuple(skill.skill for skill in request.skills)
                for use in request.versions_used.placeholders:
                    filled.update(dict.fromkeys(use.references_read))
            if (skills, turn.content_version) not in bundles:
                bundles.add((skills, turn.content_version))
                found.update(dict.fromkeys(await self._bundles(skills, turn.content_version)))
        for reference in filled:
            if await self._is_markdown(reference):
                found.setdefault(reference)
        return list(found)

    async def _request(self, thread: str, turn: AgentGeneration) -> TurnRequestedPayload | None:
        """What the turn was asked, from its own entry; `None` where the Run holds no such entry:
        it is gone, say, or its log can't be read, which costs a reader no document."""
        try:
            entries = await self.threads.reads.entries(
                ThreadId.parse(thread), after=turn.request_entry - 1, limit=1
            )
        except DmwError as error:
            if error.code is ErrorCode.THREAD_LOG_INVALID:
                _LOGGER.warning("The log of Run %s can't be read: %s", thread, error.message)
            elif error.code is not ErrorCode.RESOURCE_NOT_FOUND:
                raise
            return None
        payload = entries[0].payload if entries else None
        if isinstance(payload, TurnRequestedPayload) and payload.turn_id == turn.turn_id:
            return payload
        return None

    async def _made_by(self, result: str) -> tuple[str, AgentGeneration] | None:
        """The Run and the agent's turn a result goes back to, through the results a person
        reviewed or a curator carried forward; `None` where one of them is no longer kept."""
        seen: set[str] = set()
        key: str | None = result
        while key is not None and key not in seen:
            seen.add(key)
            try:
                facts = (await self.knowledge.extractions.view(ResultKey.parse(key))).facts
            except DmwError as error:
                if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
                    raise
                return None
            if isinstance(facts.generation, AgentGeneration):
                return facts.thread_id, facts.generation
            key = revision_base(facts)
        return None

    async def _step_skills(self, step: str | None) -> tuple[str, ...]:
        if step is None:
            return ()
        try:
            pinned = await self.content.content.process_items.open_step(VersionRef.parse(step))
        except DmwError as error:
            if error.code not in _NOT_SHOWN:
                raise
            return ()
        definition = pinned.definition
        if not isinstance(definition, AgentStepDefinition):
            return ()
        return tuple(use.skill for use in definition.skills)

    async def _bundles(self, skills: Sequence[str], content_version: str) -> list[str]:
        version = CollectionVersionRef.parse(content_version)
        found: list[str] = []
        for reference in skills:
            try:
                skill = await self.content.content.process_items.open_skill(
                    VersionRef.parse(reference)
                )
            except DmwError as error:
                if error.code not in _NOT_SHOWN:
                    raise
                continue
            # A file the skill bundles may be readable where the skill no longer is: each is asked.
            if await self._readable(reference):
                found.append(reference)
            for bundled in skill.files:
                if isinstance(bundled, BundledArtifact):
                    found.extend(await self._bundled(version, bundled))
        return found

    async def _bundled(self, version: CollectionVersionRef, bundled: BundledArtifact) -> list[str]:
        """The bundled file as the content version resolves it, if it is Markdown."""
        try:
            reference = await self.content.content.process_items.resolve_item(
                version, bundled.artifact, ProjectItemKind.ARTIFACT
            )
        except DmwError as error:
            if error.code not in _NOT_SHOWN:
                raise
            return []
        return [str(reference)] if await self._is_markdown(str(reference)) else []

    async def _readable(self, text: str) -> bool:
        try:
            await self.content.require_readable_item(VersionRef.parse(text))
        except DmwError as error:
            if error.code not in _NOT_SHOWN:
                raise
            return False
        return True

    async def _is_markdown(self, text: str) -> bool:
        if text not in self._markdown:
            self._markdown[text] = await self._reads_markdown(text)
        return self._markdown[text]

    async def _reads_markdown(self, text: str) -> bool:
        if not await self._readable(text):
            return False
        try:
            artifact = await self.content.content.process_items.open_artifact(
                VersionRef.parse(text)
            )
        except DmwError as error:
            if error.code not in _NOT_SHOWN:
                raise
            return False
        return artifact.media_type is ArtifactMediaType.MARKDOWN
