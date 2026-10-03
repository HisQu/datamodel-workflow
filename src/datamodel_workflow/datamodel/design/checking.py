"""Frozen writable-source and evidence requirements shared by draft checkers."""

from typing import Literal

from datamodel_workflow.core.context import SourcePath
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.datamodel.design.proposals import AssertionRef


class DraftEditScope(FrozenModel):
    target_module_path: SourcePath
    owned_namespaces: tuple[str, ...]
    target_shapes_path: SourcePath | None = None
    target_cqs_path: SourcePath | None = None
    schema_term_mode: Literal["extend_owned", "existing_only"] | None = None


class EvidenceRequirements(FrozenModel):
    interpretation_allowed: bool = False
    required_assertions: tuple[AssertionRef, ...] | None = None
