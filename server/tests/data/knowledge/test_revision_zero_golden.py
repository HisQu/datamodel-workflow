"""Golden bytes from HEAD before M3-3; all facts are fictional."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from dmw.data import (
    CurationDecision,
    CurationDecisionKind,
    CurationState,
    DatasetMember,
    DatasetMetadata,
    DatasetRelease,
    ExtractionFacts,
    ExtractionRecord,
    KnowledgeIris,
    load_provenance_mapping,
)
from dmw.data.knowledge.graphs.packages import extraction_graphs, package_quads
from dmw.data.knowledge.persistence.extractions_mongo import _document
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.json_forms.stored_forms import legacy_sorted_compact_ascii_json_bytes
from dmw.kernel.rdf import canonical_n_quads


def test_revision_zero_bytes_match_head_before_m3_3() -> None:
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
    assert "revision" not in facts.model_dump(mode="json")
    assert str(facts.key) == str(facts.source)
    assert (
        hashlib.sha256(facts.model_dump_json().encode()).hexdigest()
        == "1931f9bc38acec4930ab0b0e6bbd04c9751872b53a8f6a0061dac2a9b305fa3e"
    )
    assert (
        hashlib.sha256(canonical_n_quads([*graphs.assertion, *graphs.provenance])).hexdigest()
        == "69a13af966b23204fdffcd70efa2e5bf6dbd80c595d893882d0af1a3f8aabba1"
    )
    assert (
        hashlib.sha256(canonical_n_quads(package_quads(release, [facts]))).hexdigest()
        == "5599ef5cab564ac019bcafa55b8a4d3c202467fc78200f55dab61a39665f5c28"
    )
    record = ExtractionRecord(
        facts=facts,
        state=CurationState.ACCEPTED,
        digests=digests,
        recorded_at=facts.recorded_at,
        decisions=(decision,),
    )
    # The golden digest's form: values JSON has no form for as text, then the frozen
    # sorted compact form (Q-133).
    plain = json.loads(compact_json_text(_document(record).to_document(), default=str))
    stored = legacy_sorted_compact_ascii_json_bytes(plain)
    assert (
        hashlib.sha256(stored).hexdigest()
        == "684bad1747845112fb1186190e4e4ae937b341f966392388fde436fae18ca4d3"
    )
