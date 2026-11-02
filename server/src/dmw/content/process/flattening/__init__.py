"""Flattening a Workflow version into one sequence of steps (processes.md P-13, ADR-0043 D5;
the abstract steps built provisionally, awaiting acceptance). Pure but for the definition
reads it is given.

Sub-workflows are replaced by their steps in place; inner keys become
`<outer key>.<inner key>`, recursively. A binding to a sub-workflow's export becomes a
binding to the inner step and part it exports. A step's effective role is `input` when it
or any sub-workflow around it is an input. The plan is a function of the pinned versions
only, so it is the same every time (invariant 6) and nothing new is stored.

Abstract steps (E1): a Workflow that nests one binds it in its `SubWorkflowUse`; a bound
step becomes one flat step at the abstract step's key, a bound Workflow a nested group
there. A parent wires a child's open inputs from its own earlier steps. Every wire is
resolved in the Workflow whose file holds it and carried down by its absolute destination
(`<flat key>.<input>`); a parent fills only what its parts leave open, and every wire it
writes must be taken. An unbound optional abstract step is absent: no flat step, and what
reads it is dropped where it is optional and refused where it is required.

The package: `plan.py` the flat plan's types, `walk.py` the walk, `part_kinds.py` a step's
output parts and their kinds (W-6), which need the pinned tool for a tool step. This module
is its one public face.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.flattening.part_kinds import step_part_kinds, tool_interface
from dmw.content.process.flattening.plan import (
    FLAT_STEP_KEY_PATTERN,
    KEY_SEPARATOR,
    Absent,
    AbstractOrigin,
    BindingSite,
    DefinitionReader,
    FlatSource,
    FlatStep,
    FlatStepKey,
    FlatTree,
    FlatWorkflow,
    PartKinds,
    ResolvedOutcome,
)
from dmw.content.process.flattening.walk import flatten_tree, read_workflow

if TYPE_CHECKING:
    from dmw.content.process.workflows import WorkflowContent
    from dmw.kernel.refs import VersionRef

__all__ = [
    "FLAT_STEP_KEY_PATTERN",
    "KEY_SEPARATOR",
    "Absent",
    "AbstractOrigin",
    "BindingSite",
    "DefinitionReader",
    "FlatSource",
    "FlatStep",
    "FlatStepKey",
    "FlatTree",
    "FlatWorkflow",
    "PartKinds",
    "ResolvedOutcome",
    "flatten_draft",
    "flatten_workflow",
    "step_part_kinds",
    "tool_interface",
]


def flatten_workflow(
    reference: VersionRef, read: DefinitionReader, *, maximum_depth: int
) -> FlatWorkflow:
    """The pinned tree as one sequence; `DEFINITION_INVALID` if a pin does not resolve, a
    binding names no export, a wire is left over or collides, a required abstract step is
    unbound, or the tree is deeper than `maximum_depth`."""
    tree = flatten_tree(read_workflow(reference, read), reference, read, maximum_depth)
    return FlatWorkflow(
        workflow=reference,
        steps=tree.steps,
        exports=tree.exports,
        sub_workflows=tree.sub_workflows,
        resolved_outcomes=tree.resolved_outcomes,
        export_sources=tree.export_sources,
    )


def flatten_draft(
    content: WorkflowContent,
    read: DefinitionReader,
    *,
    maximum_depth: int,
    leave_open: bool = False,
) -> FlatTree:
    """`flatten_workflow` for a Workflow not saved yet, as its validation reads it.
    `leave_open`: its own abstract steps stay open, bound or not, and what reads them is
    left unwired, so the uses of an abstract Workflow are checked on their own (D4)."""
    return flatten_tree(content, None, read, maximum_depth, leave_open=leave_open)
