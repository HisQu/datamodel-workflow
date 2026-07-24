from __future__ import annotations

from datetime import datetime, timezone

from src.datamodel_workflow.routes.e2e import _finish_ontology_stage_timing


def test_ontology_stage_timing_declares_its_measurement_boundary(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "src.datamodel_workflow.routes.e2e.time.perf_counter",
        lambda: 15.25,
    )

    timing = _finish_ontology_stage_timing(
        started_at=datetime(2026, 7, 24, tzinfo=timezone.utc),
        started_perf=10.0,
    )

    assert timing["duration_seconds"] == 5.25
    assert timing["scope"] == "ontology_context_resolution_through_worker"
    assert "annotation_generation" in timing["excludes"]
    assert "haiu_retrieval_when_requested" in timing["includes"]
