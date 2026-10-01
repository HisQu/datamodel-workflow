"""Installed recipe catalogue and names used by current callers."""

from typing import Literal

LegacyTask = Literal["annotation", "datamodel", "extraction"]

BUILTIN_RECIPES: dict[str, str] = {
    "annotation": "annotation",
    "ner_opa": "ner_opa",
    "datamodel": "ner_opa",
    "cq_shacl": "cq_shacl",
    "extraction": "extraction",
    "map": "map",
    "edit_result": "edit_result",
    "cq_decision": "cq_decision",
}

# The current HTTP harness still displays this field; recipes remain the stored identity.
LEGACY_TASKS: dict[str, LegacyTask] = {
    "annotation": "annotation",
    "ner_opa": "datamodel",
    "cq_shacl": "datamodel",
    "extraction": "extraction",
    "map": "extraction",
}
