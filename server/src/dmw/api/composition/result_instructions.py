"""The instruction files an extraction result was given (knowledge-data.md, reading rounds;
PRV-183): module D's recorded facts of the result joined with module B's step, skills and files.

Two recorded facts name them, the step version and the content version of the agent's turn that
made the result: the step pins its skills, and a file a skill bundles is the one the project
held at that content version. The Markdown files the turn is recorded to have read come after
them. They are what the agent was given; which rule it applied is recorded nowhere.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dmw.content.public.process import (
    AgentStepDefinition,
    ArtifactMediaType,
    BundledArtifact,
)
from dmw.content.public.project import ProjectItemKind
from dmw.data import AgentGeneration, revision_base
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, ResultKey, VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.api.content_reads import ContentReads
    from dmw.data import KnowledgeData

_NOT_SHOWN = frozenset(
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
    content: ContentReads
    _markdown: dict[str, bool] = field(default_factory=dict)
    """Whether a reference read is a Markdown file the caller may read, asked once each."""

    async def given_to(self, results: Sequence[str]) -> list[str]:
        """The exact version of each instruction file the results' extractions were given, each
        once: a step's skills, each before the files it bundles, then the files read."""
        found: dict[str, None] = {}
        steps: set[tuple[str, str]] = set()
        generations = [
            made for result in results if (made := await self._made_by(result)) is not None
        ]
        for made in generations:
            if made.step is not None and (made.step, made.content_version) not in steps:
                steps.add((made.step, made.content_version))
                found.update(dict.fromkeys(await self._of_step(made.step, made.content_version)))
        for reference in dict.fromkeys(
            read for made in generations for read in made.references_read
        ):
            if await self._is_markdown(reference):
                found.setdefault(reference)
        return list(found)

    async def _made_by(self, result: str) -> AgentGeneration | None:
        """The agent's turn a result goes back to, through the results a person reviewed or a
        curator carried forward; `None` where one of them is no longer kept."""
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
                return facts.generation
            key = revision_base(facts)
        return None

    async def _of_step(self, step: str, content_version: str) -> list[str]:
        items = self.content.content.process_items
        try:
            definition = (await items.open_step(VersionRef.parse(step))).definition
        except DmwError as error:
            if error.code not in _NOT_SHOWN:
                raise
            return []
        if not isinstance(definition, AgentStepDefinition):
            return []
        version = CollectionVersionRef.parse(content_version)
        found: list[str] = []
        for use in definition.skills:
            try:
                skill = await items.open_skill(VersionRef.parse(use.skill))
            except DmwError as error:
                if error.code not in _NOT_SHOWN:
                    raise
                continue
            # A file the skill bundles may be readable where the skill no longer is: each is asked.
            if await self._readable(use.skill):
                found.append(use.skill)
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
