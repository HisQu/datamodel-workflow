"""The committed error metadata must remain an exact export of the kernel registry, which
decides for every client whether trying again helps and which codes carry a typed cause."""

from pathlib import Path

from dmw.kernel.error_schema import error_codes_schema, write_error_codes_schema


def test_the_registry_decides_retry_and_cause_for_its_clients() -> None:
    schema = error_codes_schema()
    properties = schema["properties"]
    definitions = schema["$defs"]
    assert isinstance(properties, dict)
    assert isinstance(definitions, dict)

    assert properties["connector_busy"]["const"]["retry_helps"] is True
    assert properties["capability_mismatch"]["const"]["retry_helps"] is False
    assert properties["agent_failed"]["const"]["cause"] == "AgentFailedCause"
    assert "cause" not in properties["content_limit_exceeded"]["const"]
    usage_limit = definitions["AgentFailedCause"]["properties"]["limit"]["anyOf"][0]
    assert definitions[usage_limit["$ref"].removeprefix("#/$defs/")]["enum"] == [
        "five_hour",
        "weekly",
        "rate",
        "usage",
    ]


def test_committed_error_metadata_matches_registry(tmp_path: Path) -> None:
    exported = write_error_codes_schema(tmp_path)
    committed = Path(__file__).resolve().parents[3] / "schema" / exported.name
    assert committed.read_bytes() == exported.read_bytes(), (
        "Error metadata drifted: run npm --prefix connector run protocol:generate"
    )
