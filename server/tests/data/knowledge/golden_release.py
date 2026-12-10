"""The golden extraction result and the one-member dataset version built from it, with the
digests they had before any later writer changed: tests that must prove existing bytes stay
as they are build on these. All facts are fictional."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.data import (
    CurationDecision,
    CurationDecisionKind,
    DatasetMember,
    DatasetMetadata,
    DatasetRelease,
    ExtractionFacts,
    KnowledgeIris,
    load_provenance_mapping,
)
from dmw.data.knowledge.graphs.packages import extraction_graphs

if TYPE_CHECKING:
    from dmw.data.knowledge.domain.curation import GraphDigests
    from dmw.data.knowledge.graphs.packages import ExtractionGraphs

RESULT_GRAPHS_SHA256: Final = "3afb37842556d4b095e7183b49cb26c6bed0a3f9998528bcab1d8f23b6f061db"
"""Of the canonical N-Quads of the result's two graphs."""
PACKAGE_SHA256: Final = "99605c31d24c92e808ccc0e07b1821a88f31ff83ef905eba5a1c5fa3c7219db4"
"""Of the canonical N-Quads package of the one-member version."""


@dataclass(frozen=True, slots=True)
class GoldenRelease:
    facts: ExtractionFacts
    graphs: ExtractionGraphs
    digests: GraphDigests
    decision: CurationDecision
    release: DatasetRelease


def golden_release() -> GoldenRelease:
    facts = ExtractionFacts.model_validate_json(
        (Path(__file__).parent / "golden/revision_zero.json").read_text()
    )
    assert facts.generation.kind == "agent_turn"
    mapping = load_provenance_mapping("")
    iris = KnowledgeIris("https://example.invalid/id")
    graphs = extraction_graphs(facts, mapping, iris)
    digests = graphs.digests(mapping)
    decision = CurationDecision(
        decision_id="01900000-0000-7000-8000-000000000001",
        extraction=str(facts.source),
        kind=CurationDecisionKind.ACCEPT,
        curator=facts.generation.host,
        comment="",
        at=facts.recorded_at,
    )
    release = DatasetRelease(
        dataset_id="01900000-0000-7000-8000-000000000002",
        number=1,
        project_id=facts.project_id,
        metadata=DatasetMetadata(
            title="Fictional golden", description="", licence="CC0-1.0", keywords=()
        ),
        members=(
            DatasetMember(
                extraction=str(facts.source),
                assertion_digest=digests.assertion,
                provenance_digest=digests.provenance,
                accepted_by=decision.decision_id,
            ),
        ),
        decisions=(decision,),
        mapping=mapping,
        iri_base=iris.base.value,
        created_by=decision.curator,
        created_at=decision.at,
    )
    return GoldenRelease(facts, graphs, digests, decision, release)
