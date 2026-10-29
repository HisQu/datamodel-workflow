"""Why an item's version changed: each `ChangeReason`, with the bump it proposes on its
own (ADR-0033-D3, built provisionally, awaiting acceptance) and whether it may change what
the item does. `item_changes` names the reasons; this module only says what each weighs.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.versions.semantic_versions import VersionBump

if TYPE_CHECKING:
    from collections.abc import Mapping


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
    GRAPH_CHANGED = "graph_changed"
    """An ontology module now extends the other model: the domain model or the process
    ontology (its `graph` header, ADR-0029 V-c)."""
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
    ChangeReason.GRAPH_CHANGED: VersionBump.MAJOR,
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
