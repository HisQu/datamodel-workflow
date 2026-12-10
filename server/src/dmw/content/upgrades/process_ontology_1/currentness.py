"""Whether an item version is current for the DMW process ontology 1.0.0 (V21, AR-01): it
names only terms the running release declares, keeps no leftover `inference`, and so does
every version it pins, however far down, as a run reads it. Pure over the stores and the
data types it is given (which a declared default is read against, C1-01); synchronous, for a
worker thread."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, final

from dmw.content.process.definition_references import ReferencePurpose, structured_references
from dmw.content.process.graph import renamed_classes
from dmw.content.process.graph.ontology_core import PROCESS_ONTOLOGY_MENTION, is_process_ontology
from dmw.content.process.graph.vocabulary import PROCESS_NAMESPACE
from dmw.content.process.tools import ToolContent
from dmw.content.project.item_contents import (
    CheckedGraph,
    CompetencyQuestionContent,
    DerivationRuleContent,
    FewShotExampleContent,
    OntologyModuleContent,
    ShapesContent,
)
from dmw.content.project.item_files import read_item_file
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.project_repository import StoredItemFile, list_item_files
from dmw.content.upgrades.process_ontology_1.rewrites import has_leftover_inference
from dmw.content.upgrades.undeclared_process_terms import undeclared_process_terms
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import GitObjectId

if TYPE_CHECKING:
    from collections.abc import Mapping, MutableMapping, Sequence

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.versioning.ports import VersionStore


@final
class KnownAnswers:
    """`reaches_old_terms`'s answers by blob, kept for each type model they were read with:
    a declared default names a version by the data types it is read against (C1-01), so an
    answer is one of the blob and the types. Type models with the same classes share answers."""

    __slots__ = ("_by_model", "_domain_item", "_draft_commit", "_needs_next")

    def __init__(self) -> None:
        self._by_model: dict[str, dict[GitObjectId, bool]] = {}
        self._needs_next: dict[GitObjectId, bool] = {}
        self._domain_item: dict[GitObjectId, bool] = {}
        self._draft_commit: dict[GitObjectId, bool] = {}

    def __len__(self) -> int:
        return (
            sum(len(answers) for answers in self._by_model.values())
            + len(self._needs_next)
            + len(self._domain_item)
            + len(self._draft_commit)
        )

    def clear(self) -> None:
        self._by_model.clear()
        self._needs_next.clear()
        self._domain_item.clear()
        self._draft_commit.clear()

    def of(self, types: TypeModel) -> MutableMapping[GitObjectId, bool]:
        """The answers read with `types`, or with a type model of the same classes."""
        digest = hashlib.sha256()
        for iri, parents in sorted(types.parents.items()):
            digest.update("\t".join((iri, *parents)).encode() + b"\n")
        return self._by_model.setdefault(digest.hexdigest(), {})

    def needs_next(self, blob: GitObjectId, store: VersionStore, codec: ItemFileCodec) -> bool:
        """Whether `blob` itself needs a next version (`needs_next_version`), cached by blob."""
        cached = self._needs_next.get(blob)
        if cached is not None:
            return cached
        content = store.read_blob(blob)
        if content is None:
            return False
        try:
            answer = needs_next_version(content, codec)
        except DmwError:
            answer = False
        self._needs_next[blob] = answer
        return answer

    def is_domain_item(self, blob: GitObjectId, store: VersionStore) -> bool:
        """Whether `blob` is a domain-data-model item (`is_domain_model_item`), cached by blob."""
        cached = self._domain_item.get(blob)
        if cached is not None:
            return cached
        content = store.read_blob(blob)
        if content is None:
            return False
        try:
            answer = is_domain_model_item(content)
        except DmwError:
            answer = False
        self._domain_item[blob] = answer
        return answer

    def develops_process_ontology(
        self,
        store: VersionStore,
        commit: GitObjectId,
        files: Sequence[StoredItemFile],
        codec: ItemFileCodec,
    ) -> bool:
        """Whether `commit` holds a draft of the DMW process ontology as its domain data model
        (J-15 a), cached by commit."""
        cached = self._draft_commit.get(commit)
        if cached is not None:
            return cached
        answer = develops_process_ontology(files, store, codec)
        self._draft_commit[commit] = answer
        return answer


def is_current(  # noqa: PLR0913 - the version, how it is read, and the cache
    store: VersionStore,
    commit: GitObjectId,
    codec: ItemFileCodec,
    known: KnownAnswers,
    others: Sequence[VersionStore] = (),
    *,
    types: TypeModel,
) -> bool:
    """Whether a content version names only terms the running ontology declares, and no
    process item says `inference: none`, in its items and in every version they pin,
    looked up in `store` and `others` (`reaches_old_terms`), read with the version's data
    `types`. A commit that develops the DMW process ontology as its own domain data model
    (J-15 a) keeps its domain-data-model items untouched; its process items and pinned
    libraries are checked as usual. `known` holds each answer by blob and types, which no
    commit changes, so only files new since an earlier answer with alike types are read."""
    stores = (store, *others)
    answers = known.of(types)
    stored_files = list_item_files(store, commit)
    draft = known.develops_process_ontology(store, commit, stored_files, codec)
    for stored in stored_files:
        blob = stored.file.blob
        if draft and known.is_domain_item(blob, store):
            continue
        if known.needs_next(blob, store, codec) or reaches_old_terms(
            blob, stores, codec, answers, types
        ):
            return False
    return True


def reaches_old_terms(
    blob: GitObjectId,
    stores: Sequence[VersionStore],
    codec: ItemFileCodec,
    known: MutableMapping[GitObjectId, bool],
    types: TypeModel,
) -> bool:
    """Whether a pinned version cannot keep its bytes as history, or a version it pins cannot,
    however far down (`_pinned_needs_replacement`): what a run of it reads (AR-01's reachable
    references). Renamed classes (`renamed_classes.py`) are aliased at the type model and
    process graph, so an older pinned definition naming only those stays runnable. A version
    none of `stores` holds, or that does not read as an item, counts as current; `known`
    caches by blob the answers read with these `types` (`KnownAnswers.of`), only answers that
    do not rest on such a version, since a wider set of stores may hold it."""
    return _reaches(blob, stores, codec, known, types) is True


def _reaches(
    blob: GitObjectId,
    stores: Sequence[VersionStore],
    codec: ItemFileCodec,
    known: MutableMapping[GitObjectId, bool],
    types: TypeModel,
) -> bool | None:
    """`reaches_old_terms`, with `None` where the answer rests on a version `stores` lack."""
    cached = known.get(blob)
    if cached is not None:
        return cached
    content = next((found for found in (s.read_blob(blob) for s in stores) if found), None)
    answer = None if content is None else _answer(content, stores, codec, known, types)
    if answer is not None:
        known[blob] = answer
    return answer


def _answer(
    content: bytes,
    stores: Sequence[VersionStore],
    codec: ItemFileCodec,
    known: MutableMapping[GitObjectId, bool],
    types: TypeModel,
) -> bool | None:
    try:
        if _pinned_needs_replacement(content, codec):
            return True
        pins = exact_pins(read_item_file(content).content, types)
    except DmwError:
        return False
    unknown = False
    for pin in pins:
        below = _reaches(pinned_version(pin), stores, codec, known, types)
        if below is True:
            return True
        unknown = unknown or below is None
    return None if unknown else False


def exact_pins(item: AnyItemContent, types: TypeModel) -> list[str]:
    """The exact versions the item depends on (`structured_references`), as a run does: not
    the versions it records it comes from (FR-WF-7). A library pin of a bindings artifact is a
    collection version, which the library closure follows."""
    if isinstance(item, OntologyModuleContent | ShapesContent):
        return []
    references = structured_references(item, {}, purpose=ReferencePurpose.RUN, types=types)
    return sorted({pin for _path, pin in references})


def pinned_version(pin: str) -> GitObjectId:
    return GitObjectId(pin.rsplit("@", 1)[1])


def needs_next_version(content: bytes, codec: ItemFileCodec) -> bool:
    """Whether an item file names a term outside 1.0.0 or keeps a leftover `inference`."""
    return bool(undeclared_process_terms(content, codec)) or has_leftover_inference(
        read_item_file(content).content
    )


def _pinned_needs_replacement(content: bytes, codec: ItemFileCodec) -> bool:
    """Whether an older pinned version cannot keep its bytes as history: it keeps leftover
    `inference`, names an undeclared process term outside the renamed-class aliases
    (`renamed_classes.RENAMED_CLASSES`), or is a tool or RDF/query item whose code, triples
    or SPARQL are not read through the type-model alias."""
    item = read_item_file(content).content
    if has_leftover_inference(item):
        return True
    undeclared = undeclared_process_terms(content, codec)
    if not undeclared:
        return False
    if isinstance(
        item,
        OntologyModuleContent
        | ShapesContent
        | CompetencyQuestionContent
        | FewShotExampleContent
        | ToolContent,
    ):
        return True
    aliased = {iri.removeprefix(PROCESS_NAMESPACE) for iri in renamed_classes.RENAMED_CLASSES}
    return bool(undeclared - aliased)


def develops_process_ontology(
    files: Sequence[StoredItemFile],
    store: VersionStore,
    codec: ItemFileCodec,
    *,
    contents: Mapping[GitObjectId, bytes] | None = None,
) -> bool:
    """Whether `files` hold an own domain ontology module (`graph: model`) declaring the DMW
    process ontology itself (`is_process_ontology`, J-15 a): that project authors the ontology
    as its domain data model, so the process-ontology upgrade never rewrites its domain draft."""
    for stored in files:
        if stored.location.kind is not ProjectItemKind.ONTOLOGY_MODULE:
            continue
        blob = stored.file.blob
        content = store.read_blob(blob) if contents is None else contents.get(blob)
        if content is None or PROCESS_ONTOLOGY_MENTION not in content:
            continue
        try:
            item = read_item_file(content).content
            if (
                isinstance(item, OntologyModuleContent)
                and item.graph is CheckedGraph.MODEL
                and is_process_ontology(codec.rdf.parse(content).graph.triples)
            ):
                return True
        except DmwError:
            continue
    return False


def is_domain_model_item(content: bytes) -> bool:
    """Whether an item belongs to a project's domain data model rather than its process items
    or `graph: process` extensions and checks."""
    item = read_item_file(content).content
    if isinstance(item, OntologyModuleContent | ShapesContent | CompetencyQuestionContent):
        return item.graph is CheckedGraph.MODEL
    return isinstance(item, FewShotExampleContent | DerivationRuleContent)
