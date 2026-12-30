"""The parts an agent step's prompt reads from one project item, as step inputs (Q1 option A;
ADR-0032 amendment 2): which placeholder each input fills and how a run's value is read (public,
Q-132)."""

from dmw.content.process.declarations.item_reads import ItemRead
from dmw.content.process.declarations.item_references import item_read_selector, item_read_version
from dmw.content.process.declarations.part_inputs import selector_inputs
from dmw.content.process.declarations.step_declarations import item_read_inputs

__all__ = [
    "ItemRead",
    "item_read_inputs",
    "item_read_selector",
    "item_read_version",
    "selector_inputs",
]
