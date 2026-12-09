"""Preparing a reviewed change set's draft pull request to the upstream repository of the
modules it changes (M6, the ontology loop; built provisionally 2026-12-03, awaiting
Johannes). The pure parts are `upstream_proposals.py` and `upstream_patches.py` in
`dmw.content.term_alignment`.

The pins at the change set's base say, for each changed module, its repository, file and the
commit it was imported from. The Git host reads those files at that commit and at the head of
the branch the pins follow (`UpstreamReads`); the change set's graph delta is applied to each
file as it is at the imported commit (`patched_source`), and a file the branch changed since
is named as moved. Module A's GitHub App opens the pull request; this service writes
nothing.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.content.domain.project_items import CompetencyQuestionVersion
from dmw.content.project.item_files import read_item_file
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.services.change_sets.change_set_heads import touched_items
from dmw.content.services.change_sets.change_set_reads import diff_base
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.version_catalog import searched_modules
from dmw.content.services.project.term_alignments import bound_upstream_modules
from dmw.content.term_alignment.upstream_imports import source_text
from dmw.content.term_alignment.upstream_items import with_upstream_file
from dmw.content.term_alignment.upstream_modules import is_commit
from dmw.content.term_alignment.upstream_patches import patched_source
from dmw.content.term_alignment.upstream_proposals import (
    PreparedUpstreamChange,
    ProposalRecord,
    ProposedFile,
    ProposedQuestion,
    proposal_branch,
    proposal_text,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId
from dmw.kernel.remote_addresses import shown_remote

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.content.git_host.upstream_reads import UpstreamFiles, UpstreamReads
    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.rdf.canonical_graphs import CanonicalGraph
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.term_alignment.upstream_modules import UpstreamModule
    from dmw.kernel.ids import ChangeSetId, ProjectId, UserId


@dataclass(frozen=True, slots=True)
class _ChangedModule:
    pin: UpstreamModule
    base: CanonicalGraph
    head: CanonicalGraph
    base_item: AnyItemContent
    """The module item at the change set's base, which the pinned file is checked against."""


@dataclass(frozen=True, slots=True)
class _Change:
    modules: tuple[_ChangedModule, ...]
    questions: tuple[ProposedQuestion, ...]
    title: str


@final
class UpstreamProposals:
    __slots__ = ("_change_sets", "_context", "_reads")

    def __init__(
        self, context: ContentContext, reads: UpstreamReads, change_sets: ProjectChangeSetService
    ) -> None:
        self._context = context
        self._reads = reads
        self._change_sets = change_sets

    async def prepare(
        self,
        *,
        project_id: ProjectId,
        change_set_id: ChangeSetId,
        reviewed_head: str,
        thread_id: str,
        person: UserId | None,
    ) -> PreparedUpstreamChange | None:
        """The draft pull request for the pinned modules the change set changes at
        `reviewed_head`; `None` when it changes none, or their files hold the change already.
        `INVALID_VALUE` when the modules come from several repositories or commits, or the
        pins follow no branch; the reads' own refusals otherwise (`UpstreamReads.read`)."""
        change = await self._change(change_set_id, GitObjectId.parse(reviewed_head))
        if not change.modules:
            return None
        pin, branch = _one_source(change.modules)
        paths = tuple(module.pin.path for module in change.modules)

        async def at(ref: str) -> UpstreamFiles:
            async def keep(read: UpstreamFiles) -> UpstreamFiles:
                return read

            return await self._reads.read(
                project_id=project_id,
                person=person,
                remote=pin.repository,
                ref=ref,
                paths=paths,
                keep=keep,
            )

        imported = await at(pin.commit)
        followed = await at(branch)
        files = await in_worker_thread(
            lambda: self._files(change.modules, imported.files, followed.files)
        )
        if not files:
            return None
        title, body = proposal_text(
            ProposalRecord(
                thread_id=thread_id,
                change_set_id=str(change_set_id),
                change_set_title=change.title,
            ),
            base_branch=branch,
            base_commit=pin.commit,
            files=files,
            questions=change.questions,
        )
        return PreparedUpstreamChange(
            repository=pin.repository,
            base_branch=branch,
            base_commit=pin.commit,
            branch=proposal_branch(str(change_set_id)),
            files=files,
            title=title,
            body=body,
        )

    async def _change(self, change_set_id: ChangeSetId, head: GitObjectId) -> _Change:
        record, collection = await self._change_sets.project_change_set(change_set_id)
        context = self._context

        def read() -> _Change:
            store = context.open_store(collection.collection_id)
            base = diff_base(store, record, head, context.main_branch)
            touched = touched_items(store, base, head)
            at_base = CollectionVersionRef(collection_id=collection.collection_id, commit=base)
            at_head = CollectionVersionRef(collection_id=collection.collection_id, commit=head)
            bound = bound_upstream_modules(context, at_base)
            changed = {str(location.item_id) for location in touched}
            modules = tuple(
                _changed(pin, self._graph(at_base, pin), self._graph(at_head, pin))
                for pin in (() if bound is None else bound[2].modules)
                if pin.module in changed
            )
            questions = self._questions(at_head, touched)
            return _Change(modules=modules, questions=questions, title=record.title)

        return await in_worker_thread(read)

    def _graph(
        self, version: CollectionVersionRef, pin: UpstreamModule
    ) -> tuple[CanonicalGraph, AnyItemContent]:
        """The module's graph at `version`, and its item. Synchronous."""
        modules = searched_modules(self._context, version)
        reference = modules.stored_item(
            (ProjectItemKind.ONTOLOGY_MODULE,), ItemId.parse(pin.module)
        )
        stored = None if reference is None else modules.read_blob(reference.version)
        if stored is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"The change set removes module {pin.module}, pinned to {pin.path}; DMW proposes "
                "changes to a pinned file, not its removal.",
                details={"rule": "pinned_module_removed", "module": pin.module},
            )
        return self._context.item_files.rdf.parse(stored).graph, read_item_file(stored).content

    def _files(
        self,
        modules: tuple[_ChangedModule, ...],
        imported: Mapping[str, bytes],
        followed: Mapping[str, bytes],
    ) -> tuple[ProposedFile, ...]:
        """Each module's file with the change applied, unless it holds it already.
        Synchronous."""
        rdf = self._context.item_files.rdf
        files: list[ProposedFile] = []
        for module in modules:
            raw = imported.get(module.pin.path)
            text = None if raw is None else source_text(raw, module.pin.path)
            if raw is None or text is None or _sha256(text) != module.pin.sha256:
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    f"{module.pin.path} at {module.pin.commit[:8]} is not the file module "
                    f"{module.pin.module} was imported from.",
                    details={"rule": "pinned_file_differs", "module": module.pin.module},
                )
            self._require_imported(module, text)
            patched = patched_source(
                raw.decode("utf-8"),  # its own line endings, which the pin's hash leaves out
                base=module.base,
                head=module.head,
                syntax=rdf.syntax,
                maximum_triples=rdf.limits.maximum_item_triples,
                path=module.pin.path,
            )
            if patched is None:
                continue
            files.append(
                ProposedFile(
                    path=module.pin.path,
                    content=patched.text.encode(),
                    relaid=patched.relaid,
                    moved=followed.get(module.pin.path) != raw,
                )
            )
        return tuple(files)

    def _require_imported(self, module: _ChangedModule, text: str) -> None:
        """Refuse a module whose item, at the change set's base, was not imported from the
        pinned commit's file: the pin's `item_sha256` names another item than that file gives
        (`with_upstream_file`), so the file is the wrong base for the change; a draft a seed
        loaded from a newer file than its pin names, until its first import. A pin without
        `item_sha256` says nothing to check. Synchronous."""
        pin = module.pin
        if pin.item_sha256 is None:
            return
        item_id = ItemId.parse(pin.module)
        derived = with_upstream_file(pin.module, module.base_item, text)
        if _bytes_sha256(self._context.item_files.serialise(item_id, derived)) != pin.item_sha256:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"Module {pin.module} is not {pin.path} as imported at {pin.commit[:8]}: import "
                "the followed branch first, then propose the change again.",
                details={"rule": "module_not_imported", "module": pin.module},
            )

    def _questions(
        self, version: CollectionVersionRef, touched: Iterable[ItemLocation]
    ) -> tuple[ProposedQuestion, ...]:
        """The competency questions the change set holds at its head, as written.
        Synchronous."""
        modules = searched_modules(self._context, version)
        questions: list[ProposedQuestion] = []
        for location in touched:
            if location.kind is not ProjectItemKind.COMPETENCY_QUESTION:
                continue
            reference = modules.stored_item((location.kind,), location.item_id)
            stored = None if reference is None else modules.read_blob(reference.version)
            if reference is None or stored is None:
                continue
            opened = self._context.item_files.item_version(reference, stored)
            if isinstance(opened, CompetencyQuestionVersion):
                provenance = opened.content.provenance
                identifier = (
                    str(reference.item_id) if provenance is None else provenance.original_id
                )
                questions.append(ProposedQuestion(identifier, str(opened.content.question)))
        return tuple(questions)


def _one_source(modules: tuple[_ChangedModule, ...]) -> tuple[UpstreamModule, str]:
    """The one repository, commit and branch the changed modules were imported from: one pull
    request carries one repository's change, cut from one commit, onto that branch, with one
    change per file."""
    first = modules[0].pin
    source = (first.repository, first.commit, first.ref)
    if any((m.pin.repository, m.pin.commit, m.pin.ref) != source for m in modules):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The change set changes modules imported from several repositories, commits or "
            "branches; propose each source's change in its own change set.",
            details={"rule": "one_upstream_source"},
        )
    paths = [m.pin.path for m in modules]
    if len(set(paths)) != len(paths):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The change set changes several modules imported from one file; DMW proposes one "
            "change per file, so propose them in separate change sets.",
            details={"rule": "one_module_per_file"},
        )
    if first.ref is None or is_commit(first.ref):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            f"The pins of {shown_remote(first.repository)} follow no branch, so a pull request "
            "has no base: import from a branch first.",
            details={"rule": "followed_branch"},
        )
    return first, first.ref


def _changed(
    pin: UpstreamModule,
    base: tuple[CanonicalGraph, AnyItemContent],
    head: tuple[CanonicalGraph, AnyItemContent],
) -> _ChangedModule:
    return _ChangedModule(pin=pin, base=base[0], head=head[0], base_item=base[1])


def _sha256(text: str) -> str:
    return _bytes_sha256(text.encode())


def _bytes_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()
