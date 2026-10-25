"""Golden bytes from HEAD before M3-3, renewed once by the Q-133 digest migration (the
fact's `input_digest` became `sha256-jcs:`); all facts are fictional."""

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
from dmw.kernel.json_forms import compact_json_text, jcs_text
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
        == "7a95ae5852359c0f1b372814830bca1a795ec6b5a51b00194e6861b6a88dcbfd"
    )
    assert (
        hashlib.sha256(canonical_n_quads([*graphs.assertion, *graphs.provenance])).hexdigest()
        == "cda9a8dd51e4755cb1583b2f194554532c999d4fa61398cff5b0a5ee5f4e033e"
    )
    assert (
        hashlib.sha256(canonical_n_quads(package_quads(release, [facts]))).hexdigest()
        == "199b3fe2f3a0f39586072a78eb384f37222036e6b430c96249e36b997a2c4136"
    )
    record = ExtractionRecord(
        facts=facts,
        state=CurationState.ACCEPTED,
        digests=digests,
        recorded_at=facts.recorded_at,
        decisions=(decision,),
    )
    # The golden digest's form: values JSON has no form for as text, then RFC 8785 (Q-133).
    plain = json.loads(compact_json_text(_document(record).to_document(), default=str))
    stored = jcs_text(plain).encode()
    assert (
        hashlib.sha256(stored).hexdigest()
        == "4e3e52ba9615adb2f13d879a1df3c9ab19073cd0c418cf94a9a03740fdb902f5"
    )
