"""The connector protocol's contract: the shared examples, the exported schema and frame
decoding (connector-protocol.md, Testing)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from pydantic import ValidationError

from dmw.kernel.errors import ErrorCode
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.json_forms.rfc8785 import jcs_text
from dmw.threads.protocol.capabilities import CapabilityReport
from dmw.threads.protocol.codec import (
    CONNECTOR_TO_SERVER_ADAPTER,
    CONNECTOR_TO_SERVER_MESSAGE_TYPES,
    SERVER_TO_CONNECTOR_ADAPTER,
    SERVER_TO_CONNECTOR_MESSAGE_TYPES,
    DecodedConnectorMessage,
    RejectedMessage,
    UnreadableFrame,
    decode_connector_frame,
    turn_input_digest,
)
from dmw.threads.protocol.connector_messages import Heartbeat, TurnFinishedMessage
from dmw.threads.protocol.features import SERVER_FEATURES
from dmw.threads.protocol.schema_export import (
    CONNECTOR_PROTOCOL_DIRECTORY_NAME,
    CONNECTOR_TO_SERVER_SCHEMA_FILE_NAME,
    SERVER_TO_CONNECTOR_SCHEMA_FILE_NAME,
    connector_protocol_schemas,
    schema_file_text,
    write_connector_protocol_schemas,
)
from dmw.threads.protocol.server_messages import TurnStartMessage
from dmw.threads.protocol.tool_runs import (
    ToolRunFinished,
    ToolRunStart,
    sdk_digest,
    tool_run_input_digest,
)
from dmw.threads.protocol.turns import (
    PERSONAL_MEMORY_WRITE_FEATURE,
    MemoryUse,
    PersonalLayerRecord,
    PersonalPlugin,
    PersonalServer,
    TurnStart,
)
from dmw.threads.protocol.values import format_timestamp, parse_timestamp

if TYPE_CHECKING:
    from pydantic import TypeAdapter

SCHEMA_ROOT: Final = Path(__file__).resolve().parents[4] / "schema"
PROTOCOL_DIRECTORY: Final = SCHEMA_ROOT / CONNECTOR_PROTOCOL_DIRECTORY_NAME
EXAMPLES_DIRECTORY: Final = PROTOCOL_DIRECTORY / "examples"
EXAMPLE_FILES: Final = sorted(EXAMPLES_DIRECTORY.glob("*.json"))
VARIANT_SUFFIXES: Final = (".tool_run", ".tool_consent")
"""`<type>.tool_run.json` shows the tool-run payload of a type (feature `tool_runs/2`);
`<type>.tool_consent.json` a tool run waiting for its owner, with the request it waits on
(feature `tool_approvals/1`)."""


def _message_type(path: Path) -> str:
    return next(
        (
            path.stem.removesuffix(suffix)
            for suffix in VARIANT_SUFFIXES
            if path.stem.endswith(suffix)
        ),
        path.stem,
    )


def _example(path: Path) -> dict[str, object]:
    loaded: dict[str, object] = json.loads(path.read_text(encoding="utf-8"))
    return loaded


def _adapters_for(message_type: str) -> list[TypeAdapter[object]]:
    adapters: list[TypeAdapter[object]] = []
    if message_type in SERVER_TO_CONNECTOR_MESSAGE_TYPES:
        adapters.append(SERVER_TO_CONNECTOR_ADAPTER)  # type: ignore[arg-type]
    if message_type in CONNECTOR_TO_SERVER_MESSAGE_TYPES:
        adapters.append(CONNECTOR_TO_SERVER_ADAPTER)  # type: ignore[arg-type]
    return adapters


def test_every_message_type_has_exactly_one_example_named_after_it() -> None:
    example_types = {path.stem for path in EXAMPLE_FILES if _message_type(path) == path.stem}

    assert example_types == SERVER_TO_CONNECTOR_MESSAGE_TYPES | CONNECTOR_TO_SERVER_MESSAGE_TYPES
    assert all(_example(path)["type"] == _message_type(path) for path in EXAMPLE_FILES)


@pytest.mark.parametrize("example_file", EXAMPLE_FILES, ids=lambda path: path.stem)
def test_example_parses_and_writes_back_unchanged(example_file: Path) -> None:
    # Writing back unchanged also catches misspelt optional fields, which parsing ignores.
    example = _example(example_file)

    for adapter in _adapters_for(_message_type(example_file)):
        parsed = adapter.validate_python(example)
        assert adapter.dump_python(parsed, mode="json", by_alias=True) == example


def test_turn_start_example_carries_the_digest_of_its_input() -> None:
    message = TurnStartMessage.model_validate(_example(EXAMPLES_DIRECTORY / "turn.start.json"))

    assert isinstance(message.payload, TurnStart)
    assert message.payload.input_digest == turn_input_digest(message.payload.input)


def test_tool_run_examples_parse_as_tool_runs_with_true_digests() -> None:
    """`tool_runs/2`: the run's digest covers the tool, SDK, request and file sets; the report
    names the SDK by the digest of its files, and its outputs carry no kind."""
    start = TurnStartMessage.model_validate(
        _example(EXAMPLES_DIRECTORY / "turn.start.tool_run.json")
    )
    finished = TurnFinishedMessage.model_validate(
        _example(EXAMPLES_DIRECTORY / "turn.finished.tool_run.json")
    )

    assert isinstance(start.payload, ToolRunStart)
    assert isinstance(finished.payload, ToolRunFinished)
    run = start.payload.run
    assert start.payload.input_digest == tool_run_input_digest(run)
    files = {
        file.name: f"sha256:{hashlib.sha256(file.text.encode()).hexdigest()}"
        for file in run.sdk.files
    }
    report = finished.payload.run_report
    assert report.runtime.sdk_digest == sdk_digest(files)
    assert report.run_digest == run.run_digest
    assert set(report.outputs) == set(run.outputs)
    assert "kind" not in report.outputs["expanded"].model_dump()


def test_agent_turn_payloads_never_parse_as_tool_payloads() -> None:
    message = TurnStartMessage.model_validate(_example(EXAMPLES_DIRECTORY / "turn.start.json"))
    finished = TurnFinishedMessage.model_validate(
        _example(EXAMPLES_DIRECTORY / "turn.finished.json")
    )

    assert isinstance(message.payload, TurnStart)
    assert not isinstance(finished.payload, ToolRunFinished)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (1.0, "1"),
        (1e-05, "0.00001"),
        (1e-07, "1e-7"),
        (1e21, "1e+21"),
        (123456789012345680000.0, "123456789012345680000"),
        (0.1, "0.1"),
        (-2.5, "-2.5"),
        ({"b": [True, None], "a": "Mönch"}, '{"a":"Mönch","b":[true,null]}'),
    ],
)
def test_canonical_json_writes_numbers_as_ecmascript_does(value: object, expected: str) -> None:
    assert jcs_text(value) == expected  # type: ignore[arg-type]


def test_committed_schema_files_equal_a_fresh_export(tmp_path: Path) -> None:
    written = write_connector_protocol_schemas(tmp_path)

    for path in written:
        committed = PROTOCOL_DIRECTORY / path.name
        assert committed.read_bytes() == path.read_bytes(), (
            f"{committed.name} is out of date: run `uv run dmw-export-schemas ../schema`"
        )


def test_schema_export_is_deterministic() -> None:
    first = [schema_file_text(schema) for schema in connector_protocol_schemas().values()]
    second = [schema_file_text(schema) for schema in connector_protocol_schemas().values()]

    assert first == second


def test_schema_lists_every_registered_error_code_and_no_openapi_keywords() -> None:
    text = schema_file_text(connector_protocol_schemas()["connector-to-server.schema.json"])
    problem_code = json.loads(text)["$defs"]["Problem"]["properties"]["code"]

    assert problem_code["enum"] == [code.identifier for code in ErrorCode]
    assert '"discriminator"' not in text


def test_valid_frame_decodes_to_its_message() -> None:
    frame = (EXAMPLES_DIRECTORY / "turn.finished.json").read_text(encoding="utf-8")

    decoded = decode_connector_frame(frame)

    assert isinstance(decoded, DecodedConnectorMessage)
    assert decoded.message.type == "turn.finished"


def test_unknown_message_type_is_rejected_without_closing() -> None:
    example = _example(EXAMPLES_DIRECTORY / "heartbeat.json")
    example["type"] = "fictional.unknown"

    decoded = decode_connector_frame(compact_json_text(example))

    assert isinstance(decoded, RejectedMessage)
    assert decoded.error.code is ErrorCode.MESSAGE_TYPE_UNSUPPORTED
    assert decoded.envelope.message_id == example["message_id"]


def test_server_message_type_from_a_connector_is_unsupported() -> None:
    frame = (EXAMPLES_DIRECTORY / "turn.start.json").read_text(encoding="utf-8")

    decoded = decode_connector_frame(frame)

    assert isinstance(decoded, RejectedMessage)
    assert decoded.error.code is ErrorCode.MESSAGE_TYPE_UNSUPPORTED


def test_payload_that_breaks_its_schema_is_invalid_and_its_values_are_not_echoed() -> None:
    example = _example(EXAMPLES_DIRECTORY / "turn.finished.json")
    payload = example["payload"]
    assert isinstance(payload, dict)
    payload["outcome"] = "failed"  # a failed turn must name its problem
    payload["agent_messages"] = ["fictional secret answer"]

    decoded = decode_connector_frame(compact_json_text(example))

    assert isinstance(decoded, RejectedMessage)
    assert decoded.error.code is ErrorCode.PROTOCOL_MESSAGE_INVALID
    assert "fictional secret answer" not in compact_json_text(dict(decoded.error.details))


@pytest.mark.parametrize("frame", ["not json", "[]", '{"type": "heartbeat"}'])
def test_frame_without_a_valid_envelope_is_unreadable(frame: str) -> None:
    assert isinstance(decode_connector_frame(frame), UnreadableFrame)


def test_timestamps_round_trip_at_millisecond_precision() -> None:
    moment = parse_timestamp("2026-10-19T12:00:00.123Z")

    assert format_timestamp(moment) == "2026-10-19T12:00:00.123Z"
    with pytest.raises(ValueError, match="RFC 3339"):
        parse_timestamp("2026-10-19T12:00:00Z")


def _hello_report() -> dict[str, object]:
    payload = _example(EXAMPLES_DIRECTORY / "connector.hello.json")["payload"]
    assert isinstance(payload, dict)
    report = payload["report"]
    assert isinstance(report, dict)
    return report


def test_a_report_says_agents_at_once_as_a_number_or_null_for_no_limit() -> None:
    """connector.md CN-14: `maximum_concurrent_turns` is the PC owner's agents at once, `null`
    where they set no limit; a connector before PK-2 sends its turn limit, a number too."""
    for value in (None, 5):
        report = CapabilityReport.model_validate(
            {**_hello_report(), "maximum_concurrent_turns": value}
        )
        assert report.maximum_concurrent_turns == value
    with pytest.raises(ValidationError):
        CapabilityReport.model_validate({**_hello_report(), "maximum_concurrent_turns": 0})


def test_a_heartbeat_says_the_free_agent_slots_or_null_for_no_limit() -> None:
    """connector.md CN-14: `free_turn_slots` counts the agent slots free now; `null`: no limit."""
    for value in (None, 0, 3):
        heartbeat = Heartbeat.model_validate({"running_turn_ids": [], "free_turn_slots": value})
        assert heartbeat.free_turn_slots == value
    with pytest.raises(ValidationError):
        Heartbeat.model_validate({"running_turn_ids": [], "free_turn_slots": -1})


SMUGGLED_ADDRESS: Final = "https://provider.example.invalid/device?user_code=FICT-IONAL"


@pytest.mark.parametrize("message_type", ["agent_account.started", "agent_account.changed"])
def test_an_account_report_with_a_field_it_does_not_carry_is_invalid_without_its_value(
    message_type: str,
) -> None:
    """The strict-payload exception (connector-protocol.md, Versioning and features, 7 Nov
    2026), server end: a connector's account report that tries to carry a sign-in address is
    `protocol_message_invalid`; the problem names the field and never its value."""
    example = _example(EXAMPLES_DIRECTORY / f"{message_type}.json")
    payload = example["payload"]
    assert isinstance(payload, dict)
    payload["sign_in_address"] = SMUGGLED_ADDRESS

    decoded = decode_connector_frame(compact_json_text(example))

    assert isinstance(decoded, RejectedMessage)
    assert decoded.error.code is ErrorCode.PROTOCOL_MESSAGE_INVALID
    details = compact_json_text(dict(decoded.error.details))
    assert "sign_in_address" in details
    assert SMUGGLED_ADDRESS not in details


def test_an_account_start_with_a_field_it_does_not_carry_is_invalid() -> None:
    """The same exception, server to connector: no local path rides along with a start."""
    example = _example(EXAMPLES_DIRECTORY / "agent_account.start.json")
    SERVER_TO_CONNECTOR_ADAPTER.validate_python(example)
    payload = example["payload"]
    assert isinstance(payload, dict)
    payload["executable"] = "C:/fictional/agent.exe"

    with pytest.raises(ValidationError):
        SERVER_TO_CONNECTOR_ADAPTER.validate_python(example)


def test_the_account_payloads_carry_exactly_their_fields_and_the_schema_forbids_others() -> None:
    """C1-P2 I6: an ID, the agent's configuration name and closed enums only, so the exported
    schema the connector validates its outbound messages with forbids any other field."""
    schemas = connector_protocol_schemas()
    definitions: dict[str, dict[str, object]] = {}
    for file_name in (SERVER_TO_CONNECTOR_SCHEMA_FILE_NAME, CONNECTOR_TO_SERVER_SCHEMA_FILE_NAME):
        found = schemas[file_name]["$defs"]
        assert isinstance(found, dict)
        definitions.update(found)
    fields = {
        "AgentAccountStart": {"operation_id", "agent_id", "setup", "action"},
        "AgentAccountStarted": {"operation_id", "outcome", "failure"},
        "AgentAccountChanged": {"operation_id", "state", "failure"},
    }
    for name, expected in fields.items():
        definition = definitions[name]
        properties = definition["properties"]
        assert isinstance(properties, dict)
        assert definition["additionalProperties"] is False, name
        assert set(properties) == expected, name


@pytest.mark.parametrize(("state", "failure"), [("failed", None), ("checking", "login_failed")])
def test_an_account_failure_comes_with_failed_and_only_with_it(
    state: str, failure: str | None
) -> None:
    """P1's reasons (lead, 7 Nov 08:15 and 08:17): `failed` always names one, no other state
    has one."""
    example = _example(EXAMPLES_DIRECTORY / "agent_account.changed.json")
    payload = example["payload"]
    assert isinstance(payload, dict)
    example["payload"] = {
        "operation_id": payload["operation_id"],
        "state": state,
        **({} if failure is None else {"failure": failure}),
    }

    decoded = decode_connector_frame(compact_json_text(example))

    assert isinstance(decoded, RejectedMessage)
    assert decoded.error.code is ErrorCode.PROTOCOL_MESSAGE_INVALID


# Spec: agent-profiles.md AP-3 and C1-P2's shape (7 Nov 09:15-09:17, the lead 09:17): the record
# says what DMW switched off, keeps `loaded` for servers that don't know `switched_off` yet, and
# reads a frame or stored entry with only `loaded` as `switched_off = not loaded`, rewriting
# nothing.
def test_a_record_with_only_loaded_reads_switched_off_from_it() -> None:
    server = PersonalServer.model_validate({"name": "fictional-mail", "loaded": False})
    plugin = PersonalPlugin.model_validate(
        {"name": "fictional-format@fictional-market", "version": None, "loaded": True}
    )

    assert (server.switched_off, plugin.switched_off) == (True, False)
    assert server.model_dump(mode="json") == {
        "name": "fictional-mail",
        "loaded": False,
        "switched_off": True,
    }


# Spec: AP-4 and the lead (7 Nov 09:16): Claude Code can't read its own memory without saving
# notes, so an opted-in turn records `memory_write: on`; the connector sends it only to a server
# that agreed `personal_memory_write/1`, which this server lists.
def test_a_record_may_say_the_agent_saved_to_its_own_memory_where_the_feature_is_agreed() -> None:
    record = PersonalLayerRecord.model_validate(
        {
            "instruction_files": [],
            "skills": [],
            "mcp_servers": [{"name": "fictional-notes", "loaded": True, "switched_off": False}],
            "plugins": [],
            "hooks": {},
            "memory_read": "on",
            "memory_write": "on",
        }
    )

    assert record.memory_write is MemoryUse.ON
    assert PERSONAL_MEMORY_WRITE_FEATURE == "personal_memory_write/1"
    assert PERSONAL_MEMORY_WRITE_FEATURE in SERVER_FEATURES
