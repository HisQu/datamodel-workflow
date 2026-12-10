"""Golden bytes from HEAD before M3-3, renewed by the Q-133 digest migration (the fact's
`input_digest` became `sha256-jcs:`) and by W-13 (the graphs write declared `dmwt:` terms and
the kernel's run IRIs; the facts' bytes stay); all facts are fictional."""

from __future__ import annotations

import hashlib
import json

from dmw.data import CurationState, ExtractionRecord
from dmw.data.knowledge.graphs.packages import package_quads
from dmw.data.knowledge.persistence.extractions_mongo import _document
from dmw.kernel.json_forms import compact_json_text, jcs_text
from dmw.kernel.rdf import canonical_n_quads
from tests.data.knowledge.golden_release import (
    PACKAGE_SHA256,
    RESULT_GRAPHS_SHA256,
    golden_release,
)


def test_revision_zero_bytes_match_head_before_m3_3() -> None:
    golden = golden_release()
    facts, graphs, digests, decision = golden.facts, golden.graphs, golden.digests, golden.decision
    assert facts.generation.kind == "agent_turn"
    assert "revision" not in facts.model_dump(mode="json")
    assert str(facts.key) == str(facts.source)
    assert (
        hashlib.sha256(facts.model_dump_json().encode()).hexdigest()
        == "7a95ae5852359c0f1b372814830bca1a795ec6b5a51b00194e6861b6a88dcbfd"
    )
    assert (
        hashlib.sha256(canonical_n_quads([*graphs.assertion, *graphs.provenance])).hexdigest()
        == RESULT_GRAPHS_SHA256
    )
    assert (
        hashlib.sha256(canonical_n_quads(package_quads(golden.release, [facts]))).hexdigest()
        == PACKAGE_SHA256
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
        == "8bef1ae80bdb4189f8ca4571ad68a4bd589f567273d140e4c62b23534c9040b3"
    )
