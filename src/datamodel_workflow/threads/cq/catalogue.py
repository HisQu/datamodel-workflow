"""Pure CQ choices and exact snapshots from a verified pinned closure."""

from __future__ import annotations

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)

import json
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from typing import Any

from datamodel_workflow.core.content_hash import json_sha256
from ...datamodel_snapshots.models import ManifestSource
from ...generation.stages.modelling import ProposedQuestion
from ...validation.models import CompetencyQuestion
from ..context_models import CQQuestionCollection, ResolvedCatalogueCQSource
from .contracts import CatalogueCQSource


@dataclass(frozen=True)
class CatalogueCQModule:
    module_id: str
    source: ManifestSource
    questions: tuple[CompetencyQuestion, ...]


@dataclass(frozen=True)
class PinnedCQCatalogue:
    closure_sha256: str
    modules: tuple[CatalogueCQModule, ...]


# None selects the current verified closure; selected module IDs avoid loading
# unrelated CQ artifacts when resolving a decision or its lineage.
CatalogueReader = Callable[
    [str | None, tuple[str, ...] | None], Awaitable[PinnedCQCatalogue]
]


def _checked_modules(catalogue: PinnedCQCatalogue) -> None:
    module_ids: set[str] = set()
    for module in catalogue.modules:
        if module.module_id in module_ids:
            raise IntegrityViolation("pinned CQ catalogue repeats a module")
        module_ids.add(module.module_id)
        cq_ids: set[str] = set()
        for question in module.questions:
            if question.module_id != module.module_id:
                raise IntegrityViolation("pinned CQ belongs to another module")
            if question.cq_id in cq_ids:
                raise IntegrityViolation("pinned CQ catalogue repeats a question ID")
            cq_ids.add(question.cq_id)


def _proposal(module_id: str, question: CompetencyQuestion) -> ProposedQuestion:
    identity = json_sha256([module_id, question.cq_id])[:24]
    return ProposedQuestion(
        id=f"cq-{identity}",
        question=question.question,
        rationale="Pinned catalogue question for local assessment.",
        scope=question.scope,
    )


def _question_row(question: CompetencyQuestion) -> dict[str, Any]:
    row: dict[str, Any] = json.loads(json.dumps(asdict(question)))
    return row


def catalogue_menu(catalogue: PinnedCQCatalogue) -> dict[str, Any]:
    """Offer local choices without giving a catalogue row release authority."""
    _checked_modules(catalogue)
    modules: list[dict[str, Any]] = []
    for module in catalogue.modules:
        questions: list[dict[str, Any]] = []
        for question in module.questions:
            source = CatalogueCQSource(
                kind="catalogue",
                closure_sha256=catalogue.closure_sha256,
                module_id=module.module_id,
                cq_id=question.cq_id,
            )
            questions.append(
                {
                    "source": source.model_dump(mode="json"),
                    "proposal": _proposal(module.module_id, question).model_dump(
                        mode="json"
                    ),
                    "catalogue_question": _question_row(question),
                }
            )
        modules.append(
            {
                "module_id": module.module_id,
                "source": module.source.model_dump(mode="json"),
                "questions": questions,
            }
        )
    return {"closure_sha256": catalogue.closure_sha256, "modules": modules}


def catalogue_snapshot(
    catalogue: PinnedCQCatalogue,
    source: CatalogueCQSource,
) -> ResolvedCatalogueCQSource:
    """Freeze one complete original row and its one-question local proposal."""
    if catalogue.closure_sha256 != source.closure_sha256:
        raise InvalidRequest(
            "pinned CQ closure differs from the selected closure",
            code="cq.catalogue.closure_mismatch",
        )
    _checked_modules(catalogue)
    module = next(
        (item for item in catalogue.modules if item.module_id == source.module_id), None
    )
    if module is None:
        raise ResourceNotFound("selected pinned CQ module was not found")
    question = next((q for q in module.questions if q.cq_id == source.cq_id), None)
    if question is None:
        raise ResourceNotFound("selected pinned CQ was not found in its module")
    collection = CQQuestionCollection(
        questions=(_proposal(module.module_id, question),)
    )
    return ResolvedCatalogueCQSource(
        kind="catalogue",
        closure_sha256=source.closure_sha256,
        module_id=source.module_id,
        cq_id=source.cq_id,
        catalogue_source=module.source,
        catalogue_question=question,
        collection=collection,
        source_sha256=json_sha256(collection.model_dump(mode="json")),
    )
