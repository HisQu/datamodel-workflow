"""Revision-bound question decisions and explicit bindings for research workflows."""

from typing import TYPE_CHECKING

from .contracts import CQDecisionRequest, SavedArtifactCQSource, ThreadDecisionCQSource

if TYPE_CHECKING:
    from .decisions import (
        load_cq_decision_item,
        save_cq_decision,
        selected_cqs_from_item,
    )


def __getattr__(name: str) -> object:
    """Load command consumers after the dependency-free snapshot contracts."""
    if name in {"load_cq_decision_item", "save_cq_decision", "selected_cqs_from_item"}:
        from . import decisions

        return getattr(decisions, name)
    raise AttributeError(name)


__all__ = [
    "CQDecisionRequest",
    "SavedArtifactCQSource",
    "ThreadDecisionCQSource",
    "load_cq_decision_item",
    "save_cq_decision",
    "selected_cqs_from_item",
]
