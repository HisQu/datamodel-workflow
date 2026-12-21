"""Which view shows a value of a type, and how (public, Q-132; ADR-0032 D8, Amendment 3):
module B decides; callers serve the view's name."""

from dmw.content.process.datatypes.presentations import (
    EditView,
    InspectView,
    PickView,
    PresentationVia,
    ResolvedPresentation,
    TypePresentation,
    type_presentation,
)
from dmw.content.process.declarations.input_types import route_pick

__all__ = [
    "EditView",
    "InspectView",
    "PickView",
    "PresentationVia",
    "ResolvedPresentation",
    "TypePresentation",
    "route_pick",
    "type_presentation",
]
