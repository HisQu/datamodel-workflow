from __future__ import annotations

from datetime import datetime, timezone

from src.datamodel_workflow.routes.e2e import (
    _finish_ontology_stage_timing,
    _ontology_pipeline_failure_detail,
)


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
    excluded_steps = timing["excludes"]
    included_steps = timing["includes"]
    assert isinstance(excluded_steps, list)
    assert isinstance(included_steps, list)
    assert "annotation_generation" in excluded_steps
    assert "haiu_retrieval_when_requested" in included_steps


def test_pipeline_failure_marks_model_context_overflow_non_retryable() -> None:
    detail = _ontology_pipeline_failure_detail(
        http_request=None,
        pipeline_error=(
            "The number of tokens to keep from the initial prompt is greater "
            "than the context length."
        ),
        ontology_stage_timing={"duration_seconds": 3.0},
    )

    assert detail["failure_code"] == "model_context_window_exceeded"
    assert detail["non_retryable"] is True
    assert "number of tokens to keep" in str(detail["pipeline_error"])


def test_pipeline_failure_marks_safety_margin_context_overflow_non_retryable() -> None:
    """Treat the predictive-budget guard as a terminal capacity result."""
    pipeline_error = (
        "Internal server error during ontology design: Prompt and safety "
        "margin exhaust the model context window."
    )

    detail = _ontology_pipeline_failure_detail(
        http_request=None,
        pipeline_error=pipeline_error,
        ontology_stage_timing={"duration_seconds": 3.0},
    )

    assert detail["failure_code"] == "model_context_window_exceeded"
    assert detail["non_retryable"] is True
    assert detail["pipeline_error"] == pipeline_error


def test_pipeline_failure_leaves_transient_failure_retryable() -> None:
    detail = _ontology_pipeline_failure_detail(
        http_request=None,
        pipeline_error="Provider is temporarily unavailable.",
        ontology_stage_timing={"duration_seconds": 600.0},
    )

    assert detail["failure_code"] == "ontology_generation_failed"
    assert detail["non_retryable"] is False
