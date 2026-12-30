"""The input a built-in tool acts on a person's answer by (ADR-0026-D2). An effect finds its
answer by this alone (`authorizing_answer`); a batch runs only the plan a review of its Run
confirmed. So a value given in its place never does, and a saved Workflow wires it to a person's
step (reviews.md R-8)."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.threads.preparation.step_catalogue.batch_catalogue import (
    RUN_PLAN_UNITS,
    RUN_PLAN_UNITS_PLAN,
)
from dmw.threads.preparation.step_catalogue.catalogue import (
    MERGE_CHANGE_SET,
    MERGED_CHANGE_SET_INPUT,
)
from dmw.threads.preparation.step_catalogue.import_merge_catalogue import (
    FINDINGS_ANSWER_INPUT,
    MERGE_CORPUS_IMPORT,
)
from dmw.threads.preparation.step_catalogue.ontology_release_catalogue import (
    CONFIRMED_DOCUMENTATION_INPUT,
    PUBLISH_ONTOLOGY_RELEASE,
)
from dmw.threads.preparation.step_catalogue.release_catalogue import (
    CONFIRMED_REQUEST_INPUT,
    EXPORT_RELEASE,
    RELEASE_DATASET,
)
from dmw.threads.preparation.step_catalogue.upstream_proposal_catalogue import (
    PROPOSE_UPSTREAM_CHANGE,
    PROPOSED_CHANGE_SET_INPUT,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

ANSWERED_INPUTS: Final[Mapping[str, str]] = MappingProxyType(
    {
        str(MERGE_CHANGE_SET): MERGED_CHANGE_SET_INPUT,
        str(MERGE_CORPUS_IMPORT): FINDINGS_ANSWER_INPUT,
        str(PUBLISH_ONTOLOGY_RELEASE): CONFIRMED_DOCUMENTATION_INPUT,
        str(RELEASE_DATASET): CONFIRMED_REQUEST_INPUT,
        str(EXPORT_RELEASE): CONFIRMED_REQUEST_INPUT,
        str(PROPOSE_UPSTREAM_CHANGE): PROPOSED_CHANGE_SET_INPUT,
        str(RUN_PLAN_UNITS): RUN_PLAN_UNITS_PLAN,
    }
)
"""By the tool's text, as a step pins it and a request records it."""
