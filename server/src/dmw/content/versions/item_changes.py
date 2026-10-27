"""How one item changed between two versions, and what that means. Pure.

`change_reasons` reads both versions of an item and names each way it changed. Two
judgements share those reasons, so they can never disagree:

- `change_class` is ADR-0028-D2's kind of change, which decides who may merge;
- `version_bump` is ADR-0033-D3's proposed bump (built provisionally, awaiting acceptance):
  patch when the class is `editorial`; minor when something was only added, or the method
  may have changed (a prompt, a step's method, a tool's code); major when something was
  removed or renamed, a signature changed, an input became required, or an input or output
  changed kind.

Steps are judged by their ADR-0032 declarations (`step_declarations`, built provisionally,
awaiting acceptance): what they store, or what is derived from their slots, bindings and
output parts (W-4, W-6). A tool step's tool is not resolved here, so its parameters and
tool outputs are not compared.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.conflicts.model import TermChangeKind
from dmw.content.conflicts.term_changes import term_changes
from dmw.content.ontology.model_graph import ModelGraph, ModuleGraph, model_graph
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.bindings import BINDINGS_SCHEMA
from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.definition_files import parse_definition
from dmw.content.process.label_lists import LabelListContent
from dmw.content.process.lifecycle import LifecycleState
from dmw.content.process.prompts import PromptContent, PromptTemplate
from dmw.content.process.skills import SkillContent
from dmw.content.process.steps import StepContent
from dmw.content.process.tools import ToolContent
from dmw.content.process.workflows import StepUse, WorkflowContent, WorkflowStep
from dmw.content.project.competency_question_files import parse_competency_question
from dmw.content.project.few_shot_example_files import parse_few_shot_example
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.rdf.terms import RDFS_NAMESPACE, SKOS_NAMESPACE, Iri
from dmw.content.rdf.triple_diff import diff_graphs
from dmw.content.versions.semantic_versions import VersionBump, largest_bump
from dmw.kernel.config import ChangeKind
from dmw.kernel.refs import GitObjectId, VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.project.rdf_item_files import RdfItemCodec, StoredRdfItem


class ChangeReason(StrEnum):
    """One way an item changed; the web app says each in words."""

    EDITORIAL = "editorial"
    """Only names, descriptions or annotations (labels, comments, definitions)."""
    LIFECYCLE_CHANGED = "lifecycle_changed"
    RETIRED = "retired"
    TERMS_ADDED = "terms_added"
    TERMS_REMOVED = "terms_removed"
    TERMS_RENAMED = "terms_renamed"
    TERM_SIGNATURES_CHANGED = "term_signatures_changed"
    TERM_HIERARCHY_CHANGED = "term_hierarchy_changed"
    STATEMENTS_CHANGED = "statements_changed"
    SHAPES_ADDED = "shapes_added"
    SHAPES_CHANGED = "shapes_changed"
    PLACEHOLDERS_CHANGED = "placeholders_changed"
    PROMPT_TEXT_CHANGED = "prompt_text_changed"
    STEP_KIND_CHANGED = "step_kind_changed"
    INPUTS_ADDED = "inputs_added"
    REQUIRED_INPUTS_ADDED = "required_inputs_added"
    INPUTS_REMOVED = "inputs_removed"
    INPUTS_BECAME_REQUIRED = "inputs_became_required"
    INPUTS_ACCEPT_LESS = "inputs_accept_less"
    OUTPUTS_ADDED = "outputs_added"
    OUTPUTS_REMOVED = "outputs_removed"
    OUTPUTS_CHANGED_KIND = "outputs_changed_kind"
    STEP_PROMPT_CHANGED = "step_prompt_changed"
    STEP_TOOL_CHANGED = "step_tool_changed"
    STEP_METHOD_CHANGED = "step_method_changed"
    STEPS_ADDED = "steps_added"
    STEPS_REMOVED = "steps_removed"
    STEPS_REORDERED = "steps_reordered"
    STEPS_REPLACED = "steps_replaced"
    STEP_VERSIONS_CHANGED = "step_versions_changed"
    WIRING_CHANGED = "wiring_changed"
    LABELS_ADDED = "labels_added"
    LABELS_REMOVED = "labels_removed"
    LABEL_TERMS_CHANGED = "label_terms_changed"
    LABELS_CHANGED = "labels_changed"
    TOOL_INTERFACE_CHANGED = "tool_interface_changed"
    TOOL_CODE_CHANGED = "tool_code_changed"
    CONTENT_CHANGED = "content_changed"
    ITEMS_ADDED = "items_added"
    ITEMS_REMOVED = "items_removed"
    DOCUMENTS_ADDED = "documents_added"
    DOCUMENTS_REMOVED = "documents_removed"
    DOCUMENTS_CHANGED = "documents_changed"

    @property
    def bump(self) -> VersionBump:
        return _BUMPS.get(self, VersionBump.MINOR)

    @property
    def may_change_method(self) -> bool:
        """Proposed as minor, but major if it changes what the item does (F29, I-7)."""
        return self in _METHOD_REASONS


_BUMPS: Final[Mapping[ChangeReason, VersionBump]] = {
    ChangeReason.EDITORIAL: VersionBump.PATCH,
    ChangeReason.RETIRED: VersionBump.MAJOR,
    ChangeReason.TERMS_REMOVED: VersionBump.MAJOR,
    ChangeReason.TERMS_RENAMED: VersionBump.MAJOR,
    ChangeReason.TERM_SIGNATURES_CHANGED: VersionBump.MAJOR,
    ChangeReason.TERM_HIERARCHY_CHANGED: VersionBump.MAJOR,
    ChangeReason.SHAPES_CHANGED: VersionBump.MAJOR,
    ChangeReason.PLACEHOLDERS_CHANGED: VersionBump.MAJOR,
    ChangeReason.STEP_KIND_CHANGED: VersionBump.MAJOR,
    ChangeReason.REQUIRED_INPUTS_ADDED: VersionBump.MAJOR,
    ChangeReason.INPUTS_REMOVED: VersionBump.MAJOR,
    ChangeReason.INPUTS_BECAME_REQUIRED: VersionBump.MAJOR,
    ChangeReason.INPUTS_ACCEPT_LESS: VersionBump.MAJOR,
    ChangeReason.OUTPUTS_REMOVED: VersionBump.MAJOR,
    ChangeReason.OUTPUTS_CHANGED_KIND: VersionBump.MAJOR,
    ChangeReason.STEPS_REMOVED: VersionBump.MAJOR,
    ChangeReason.STEPS_REORDERED: VersionBump.MAJOR,
    ChangeReason.LABELS_REMOVED: VersionBump.MAJOR,
    ChangeReason.LABEL_TERMS_CHANGED: VersionBump.MAJOR,
    ChangeReason.TOOL_INTERFACE_CHANGED: VersionBump.MAJOR,
    ChangeReason.ITEMS_REMOVED: VersionBump.MAJOR,
    ChangeReason.DOCUMENTS_REMOVED: VersionBump.MAJOR,
}
"""Every other reason is minor."""

_METHOD_REASONS: Final = frozenset(
    {
        ChangeReason.PROMPT_TEXT_CHANGED,
        ChangeReason.STEP_PROMPT_CHANGED,
        ChangeReason.STEP_TOOL_CHANGED,
        ChangeReason.STEP_METHOD_CHANGED,
        ChangeReason.STEP_VERSIONS_CHANGED,
        ChangeReason.STEPS_REPLACED,
        ChangeReason.TOOL_CODE_CHANGED,
    }
)

_CLASS_ORDER: Final = (
    ChangeKind.EDITORIAL,
    ChangeKind.PROCESS,
    ChangeKind.DATA_MODEL,
    ChangeKind.EXECUTABLE,
    ChangeKind.GOVERNANCE,
)
"""ADR-0028-D2: an item's class is the highest that applies."""

_ANNOTATION_PREDICATES: Final = frozenset(
    {
        Iri(f"{RDFS_NAMESPACE}label"),
        Iri(f"{RDFS_NAMESPACE}comment"),
        Iri("http://purl.org/dc/terms/description"),
        Iri("http://purl.obolibrary.org/obo/IAO_0000115"),
        *(
            Iri(f"{SKOS_NAMESPACE}{name}")
            for name in (
                "prefLabel",
                "altLabel",
                "hiddenLabel",
                "note",
                "definition",
                "scopeNote",
                "editorialNote",
                "historyNote",
                "changeNote",
                "example",
            )
        ),
    }
)
"""ADR-0028-D2's annotation triples: labels, comments, SKOS labels and notes, descriptions."""

_TERM_REASONS: Final[Mapping[TermChangeKind, ChangeReason]] = {
    TermChangeKind.ADDED: ChangeReason.TERMS_ADDED,
    TermChangeKind.REMOVED: ChangeReason.TERMS_REMOVED,
    TermChangeKind.RENAMED: ChangeReason.TERMS_RENAMED,
    TermChangeKind.SIGNATURE_CHANGED: ChangeReason.TERM_SIGNATURES_CHANGED,
    TermChangeKind.HIERARCHY_CHANGED: ChangeReason.TERM_HIERARCHY_CHANGED,
    TermChangeKind.LABEL_CHANGED: ChangeReason.EDITORIAL,
    TermChangeKind.DEFINITION_CHANGED: ChangeReason.EDITORIAL,
    TermChangeKind.OTHER_CHANGED: ChangeReason.STATEMENTS_CHANGED,
}
_STRUCTURAL_TERM_CHANGES: Final = frozenset(
    {
        TermChangeKind.ADDED,
        TermChangeKind.REMOVED,
        TermChangeKind.RENAMED,
        TermChangeKind.SIGNATURE_CHANGED,
    }
)
_EDITORIAL_FIELDS: Final = frozenset({"name", "description"})


@dataclass(frozen=True, slots=True)
class BumpProposal:
    """What DMW proposes for one changed subject, and why (ADR-0033 D3)."""

    bump: VersionBump
    reasons: tuple[ChangeReason, ...]
    """Largest bump first, then by name."""

    @property
    def may_change_method(self) -> bool:
        return any(reason.may_change_method for reason in self.reasons)


def change_reasons(
    kind: ProjectItemKind, base: bytes, head: bytes, *, rdf: RdfItemCodec
) -> frozenset[ChangeReason]:
    """Each way the item changed from `base` to `head`; empty if nothing that counts did."""
    if kind.is_rdf_graph:
        return _rdf_reasons(kind, rdf.parse(base), rdf.parse(head))
    if kind is ProjectItemKind.COMPETENCY_QUESTION:
        before = parse_competency_question(base).content.model_dump()
        after = parse_competency_question(head).content.model_dump()
        return frozenset({ChangeReason.CONTENT_CHANGED}) if before != after else frozenset()
    if kind is ProjectItemKind.FEW_SHOT_EXAMPLE:
        return _field_reasons(
            parse_few_shot_example(base).content.model_dump(),
            parse_few_shot_example(head).content.model_dump(),
        )
    return _definition_reasons(parse_definition(base).content, parse_definition(head).content)


def change_class(
    kind: ProjectItemKind, base: bytes | None, head: bytes | None, *, rdf: RdfItemCodec
) -> ChangeKind:
    """ADR-0028-D2's class of one touched item. An added or removed item is never
    editorial."""
    content = head if head is not None else base
    kind_class = _kind_class(kind, content)
    if base is None or head is None:
        return kind_class
    return _class_of(kind_class, change_reasons(kind, base, head, rdf=rdf))


def version_bump(
    kind: ProjectItemKind, base: bytes, head: bytes, *, rdf: RdfItemCodec
) -> BumpProposal:
    """ADR-0033-D3's proposal for a modified item: patch when its class is editorial,
    otherwise the largest bump of its reasons, minor if none names one."""
    reasons = change_reasons(kind, base, head, rdf=rdf)
    if _class_of(_kind_class(kind, head), reasons) is ChangeKind.EDITORIAL:
        return BumpProposal(VersionBump.PATCH, (ChangeReason.EDITORIAL,))
    counted = reasons - {ChangeReason.EDITORIAL} or frozenset({ChangeReason.CONTENT_CHANGED})
    return proposal_of(counted)


def proposal_of(reasons: frozenset[ChangeReason]) -> BumpProposal:
    """The largest bump of `reasons`, with the reasons in display order."""
    ordered = tuple(sorted(reasons, key=lambda reason: (-reason.bump.size, reason.value)))
    bump = largest_bump(tuple(reason.bump for reason in ordered)) or VersionBump.PATCH
    return BumpProposal(bump, ordered)


def _class_of(kind_class: ChangeKind, reasons: frozenset[ChangeReason]) -> ChangeKind:
    if reasons <= {ChangeReason.EDITORIAL} and kind_class in {
        ChangeKind.PROCESS,
        ChangeKind.DATA_MODEL,
    }:
        return ChangeKind.EDITORIAL
    classes = {kind_class}
    if ChangeReason.LABEL_TERMS_CHANGED in reasons:
        classes.add(ChangeKind.DATA_MODEL)
    if reasons & {ChangeReason.LIFECYCLE_CHANGED, ChangeReason.RETIRED}:
        classes.add(ChangeKind.GOVERNANCE)
    return max(classes, key=_CLASS_ORDER.index)


def _kind_class(kind: ProjectItemKind, content: bytes | None) -> ChangeKind:
    """The class a non-editorial change of this kind has (ADR-0028-D2's table)."""
    if kind is ProjectItemKind.TOOL:
        return ChangeKind.EXECUTABLE
    if kind is ProjectItemKind.ARTIFACT and content is not None:
        artifact = parse_definition(content).content
        if isinstance(artifact, ArtifactContent) and artifact.schema_name == BINDINGS_SCHEMA:
            return ChangeKind.GOVERNANCE
    if kind is ProjectItemKind.SKILL and content is not None:
        skill = parse_definition(content).content
        if isinstance(skill, SkillContent) and any(
            not str(bundled.path).endswith(".md") for bundled in skill.files
        ):
            return ChangeKind.EXECUTABLE
    if kind in {
        ProjectItemKind.ONTOLOGY_MODULE,
        ProjectItemKind.SHAPES,
        ProjectItemKind.COMPETENCY_QUESTION,
    }:
        return ChangeKind.DATA_MODEL
    return ChangeKind.PROCESS


def _rdf_reasons(
    kind: ProjectItemKind, base: StoredRdfItem, head: StoredRdfItem
) -> frozenset[ChangeReason]:
    diff = diff_graphs(base.graph, head.graph)
    if diff.is_empty:
        renamed = base.header.name != head.header.name
        return frozenset({ChangeReason.EDITORIAL}) if renamed else frozenset()
    changed = (*diff.added_triples, *diff.removed_triples)
    annotations_only = all(triple.predicate in _ANNOTATION_PREDICATES for triple in changed)
    if kind is ProjectItemKind.SHAPES:
        if annotations_only:
            return frozenset({ChangeReason.EDITORIAL})
        shapes_at_base = {t.subject for t in base.graph.triples if isinstance(t.subject, Iri)}
        tightened = bool(diff.removed_triples) or any(
            triple.subject in shapes_at_base for triple in diff.added_triples
        )
        return frozenset({ChangeReason.SHAPES_CHANGED if tightened else ChangeReason.SHAPES_ADDED})
    term_kinds = {
        kind for change in term_changes(_model_of(base), _model_of(head)) for kind in change.kinds
    }
    if annotations_only and not term_kinds & _STRUCTURAL_TERM_CHANGES:
        return frozenset({ChangeReason.EDITORIAL})
    reasons = {_TERM_REASONS[term_kind] for term_kind in term_kinds}
    return frozenset(reasons or {ChangeReason.STATEMENTS_CHANGED})


def _model_of(item: StoredRdfItem) -> ModelGraph:
    """A model of this one module. Its reference names the module's own blob."""
    return model_graph(
        [
            ModuleGraph(
                reference=VersionRef(item_id=item.header.item_id, version=_NO_BLOB),
                name=item.header.name,
                prefixes=item.prefixes,
                graph=item.graph,
            )
        ]
    )


_NO_BLOB: Final = GitObjectId(hashlib.sha1(b"blob 0\0", usedforsecurity=False).hexdigest())
"""The empty blob's ID: the term cards' module reference, which nothing here reads."""


def _field_reasons(
    before: Mapping[str, object], after: Mapping[str, object]
) -> frozenset[ChangeReason]:
    changed = {field for field in {*before, *after} if before.get(field) != after.get(field)}
    if not changed:
        return frozenset()
    if changed <= _EDITORIAL_FIELDS:
        return frozenset({ChangeReason.EDITORIAL})
    return frozenset({ChangeReason.CONTENT_CHANGED})


def _definition_reasons(before: ProcessContent, after: ProcessContent) -> frozenset[ChangeReason]:
    old = _fields(before)
    new = _fields(after)
    changed = {field for field in {*old, *new} if old.get(field) != new.get(field)}
    reasons: set[ChangeReason] = set()
    if "lifecycle" in changed:
        lifecycle = new.get("lifecycle")
        state = lifecycle.get("state") if isinstance(lifecycle, dict) else None
        retired = state in {LifecycleState.RETIRED.value, LifecycleState.WITHDRAWN.value}
        reasons.add(ChangeReason.RETIRED if retired else ChangeReason.LIFECYCLE_CHANGED)
    if changed & _EDITORIAL_FIELDS:
        reasons.add(ChangeReason.EDITORIAL)
    rest = changed - _EDITORIAL_FIELDS - {"lifecycle"}
    if rest:
        reasons |= _kind_reasons(before, after, rest)
    return frozenset(reasons)


def _fields(content: ProcessContent) -> dict[str, object]:
    """Top-level fields of a definition; a step's are its definition's."""
    if isinstance(content, StepContent):
        return content.definition.model_dump()
    return content.model_dump(exclude={"kind"})


def _kind_reasons(
    before: ProcessContent, after: ProcessContent, changed: set[str]
) -> set[ChangeReason]:
    if isinstance(before, PromptContent) and isinstance(after, PromptContent):
        return _prompt_reasons(before, after, changed)
    if isinstance(before, StepContent) and isinstance(after, StepContent):
        return _step_reasons(before, after, changed)
    if isinstance(before, WorkflowContent) and isinstance(after, WorkflowContent):
        return _workflow_reasons(before, after, changed)
    if isinstance(before, LabelListContent) and isinstance(after, LabelListContent):
        return _label_list_reasons(before, after)
    if isinstance(before, ToolContent) and isinstance(after, ToolContent):
        return _tool_reasons(before, after, changed)
    return {ChangeReason.CONTENT_CHANGED}


def _prompt_reasons(
    before: PromptContent, after: PromptContent, changed: set[str]
) -> set[ChangeReason]:
    reasons: set[ChangeReason] = set()
    if "text" in changed:
        placeholders_before = PromptTemplate.parse(before.text).placeholder_names
        placeholders_after = PromptTemplate.parse(after.text).placeholder_names
        reasons.add(
            ChangeReason.PLACEHOLDERS_CHANGED
            if placeholders_before != placeholders_after
            else ChangeReason.PROMPT_TEXT_CHANGED
        )
    if changed - {"text"}:
        reasons.add(ChangeReason.CONTENT_CHANGED)
    return reasons


@dataclass(frozen=True, slots=True)
class _Signature:
    """What a step takes and gives: each input's accepted kinds and whether it is
    required, and each output part's kinds (None where the step's tool decides them)."""

    inputs: Mapping[str, tuple[frozenset[str], bool]]
    outputs: Mapping[str, frozenset[str]] | None


def _step_signature(step: StepContent) -> _Signature:
    declarations = step_declarations(step.definition, tool=None)
    inputs = {
        declaration.name: (
            frozenset(kind.value for kind in declaration.kinds),
            declaration.required,
        )
        for declaration in declarations.inputs
    }
    if step.definition.kind == "tool" and declarations.outputs_derived:
        return _Signature(inputs, None)
    outputs = {
        declaration.name: frozenset({declaration.kind.value})
        for declaration in declarations.outputs
    }
    return _Signature(inputs, outputs)


_SIGNATURE_FIELDS: Final = frozenset(
    {"inputs", "input_slots", "output", "response", "declared_inputs", "declared_outputs"}
)


def _step_reasons(before: StepContent, after: StepContent, changed: set[str]) -> set[ChangeReason]:
    if before.definition.kind != after.definition.kind:
        return {ChangeReason.STEP_KIND_CHANGED}
    old = _step_signature(before)
    new = _step_signature(after)
    reasons = _input_reasons(old.inputs, new.inputs)
    if old.outputs is not None and new.outputs is not None:
        reasons |= _output_reasons(old.outputs, new.outputs)
    if "prompt" in changed:
        reasons.add(ChangeReason.STEP_PROMPT_CHANGED)
    if "tool" in changed:
        reasons.add(ChangeReason.STEP_TOOL_CHANGED)
    method = changed - _SIGNATURE_FIELDS - {"prompt", "tool"}
    if method or (changed & _SIGNATURE_FIELDS and not reasons):
        reasons.add(ChangeReason.STEP_METHOD_CHANGED)
    return reasons


def _input_reasons(
    old: Mapping[str, tuple[frozenset[str], bool]], new: Mapping[str, tuple[frozenset[str], bool]]
) -> set[ChangeReason]:
    reasons: set[ChangeReason] = set()
    if old.keys() - new.keys():
        reasons.add(ChangeReason.INPUTS_REMOVED)
    for name in new.keys() - old.keys():
        required = new[name][1]
        reasons.add(ChangeReason.REQUIRED_INPUTS_ADDED if required else ChangeReason.INPUTS_ADDED)
    for name in old.keys() & new.keys():
        (old_kinds, old_required), (new_kinds, new_required) = old[name], new[name]
        if new_required and not old_required:
            reasons.add(ChangeReason.INPUTS_BECAME_REQUIRED)
        if not old_kinds <= new_kinds:
            reasons.add(ChangeReason.INPUTS_ACCEPT_LESS)
        elif new_kinds != old_kinds:
            reasons.add(ChangeReason.INPUTS_ADDED)
    return reasons


def _output_reasons(
    old: Mapping[str, frozenset[str]], new: Mapping[str, frozenset[str]]
) -> set[ChangeReason]:
    reasons: set[ChangeReason] = set()
    if old.keys() - new.keys():
        reasons.add(ChangeReason.OUTPUTS_REMOVED)
    if new.keys() - old.keys():
        reasons.add(ChangeReason.OUTPUTS_ADDED)
    if any(old[name] != new[name] for name in old.keys() & new.keys()):
        reasons.add(ChangeReason.OUTPUTS_CHANGED_KIND)
    return reasons


def _workflow_reasons(
    before: WorkflowContent, after: WorkflowContent, changed: set[str]
) -> set[ChangeReason]:
    reasons: set[ChangeReason] = set()
    old_steps = {step.key: step for step in before.steps}
    new_steps = {step.key: step for step in after.steps}
    if old_steps.keys() - new_steps.keys():
        reasons.add(ChangeReason.STEPS_REMOVED)
    if new_steps.keys() - old_steps.keys():
        reasons.add(ChangeReason.STEPS_ADDED)
    kept_before = [step.key for step in before.steps if step.key in new_steps]
    kept_after = [step.key for step in after.steps if step.key in old_steps]
    if kept_before != kept_after:
        reasons.add(ChangeReason.STEPS_REORDERED)
    wiring = False
    for key in kept_before:
        old_pin, new_pin = _pinned(old_steps[key]), _pinned(new_steps[key])
        if old_pin.item_id != new_pin.item_id:
            reasons.add(ChangeReason.STEPS_REPLACED)
        elif old_pin != new_pin:
            reasons.add(ChangeReason.STEP_VERSIONS_CHANGED)
        wiring = wiring or _wiring(old_steps[key]) != _wiring(new_steps[key])
    if before.exports.keys() - after.exports.keys():
        reasons.add(ChangeReason.OUTPUTS_REMOVED)
    if after.exports.keys() - before.exports.keys():
        reasons.add(ChangeReason.OUTPUTS_ADDED)
    rewired_exports = any(
        before.exports[name] != after.exports[name]
        for name in before.exports.keys() & after.exports.keys()
    )
    if wiring or rewired_exports:
        reasons.add(ChangeReason.WIRING_CHANGED)
    if changed - {"steps", "exports"}:
        reasons.add(ChangeReason.CONTENT_CHANGED)
    return reasons or {ChangeReason.WIRING_CHANGED}


def _pinned(step: WorkflowStep) -> VersionRef:
    return VersionRef.parse(step.step if isinstance(step, StepUse) else step.workflow)


def _wiring(step: WorkflowStep) -> object:
    if isinstance(step, StepUse):
        return (step.role, step.start, step.input_bindings)
    return step.role


def _label_list_reasons(before: LabelListContent, after: LabelListContent) -> set[ChangeReason]:
    reasons: set[ChangeReason] = set()
    old = {label.key: label for label in before.labels}
    new = {label.key: label for label in after.labels}
    if old.keys() - new.keys():
        reasons.add(ChangeReason.LABELS_REMOVED)
    if new.keys() - old.keys():
        reasons.add(ChangeReason.LABELS_ADDED)
    for key in old.keys() & new.keys():
        if old[key] == new[key]:
            continue
        if old[key].ontology_terms != new[key].ontology_terms:
            reasons.add(ChangeReason.LABEL_TERMS_CHANGED)
        else:
            reasons.add(ChangeReason.LABELS_CHANGED)
    return reasons or {ChangeReason.CONTENT_CHANGED}


def _tool_reasons(before: ToolContent, after: ToolContent, changed: set[str]) -> set[ChangeReason]:
    reasons: set[ChangeReason] = set()
    for field in ("inputs", "parameters", "outputs"):
        if field not in changed:
            continue
        old: dict[str, object] = getattr(before, field)
        new: dict[str, object] = getattr(after, field)
        kept = old.keys() & new.keys()
        if old.keys() - new.keys() or any(old[name] != new[name] for name in kept):
            reasons.add(ChangeReason.TOOL_INTERFACE_CHANGED)
        elif new.keys() - old.keys():
            added = ChangeReason.OUTPUTS_ADDED if field == "outputs" else ChangeReason.INPUTS_ADDED
            reasons.add(added)
    if "code" in changed:
        reasons.add(ChangeReason.TOOL_CODE_CHANGED)
    if changed - {"inputs", "parameters", "outputs", "code"}:
        reasons.add(ChangeReason.CONTENT_CHANGED)
    return reasons
