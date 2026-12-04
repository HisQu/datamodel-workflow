"""Identifiers: sortable generation, one canonical text form, kinds kept apart."""

from __future__ import annotations

import threading
import time
import uuid
from typing import TYPE_CHECKING

import pytest

from dmw.kernel import ids
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, ThreadId, UserId

if TYPE_CHECKING:
    from collections.abc import Iterator


def test_generated_identifiers_strictly_increase_within_one_millisecond() -> None:
    generated = [ThreadId.generate() for _ in range(10_000)]

    values = [identifier.value.int for identifier in generated]
    texts = [str(identifier) for identifier in generated]
    assert values == sorted(values)
    assert len(set(values)) == len(values)
    assert texts == sorted(texts), "text order must match generation order"


def test_generated_identifiers_increase_when_the_clock_stands_still_or_goes_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock_readings_nanoseconds: Iterator[int] = iter(
        [5_000_000_000_000_000, 5_000_000_000_000_000, 4_000_000_000_000_000, 5_000_000_000_000_000]
    )
    monkeypatch.setattr(time, "time_ns", lambda: next(clock_readings_nanoseconds))
    generator = ids._Uuid7Generator()  # noqa: SLF001 - a fresh generator isolates this test's clock

    generated = [generator.next_uuid() for _ in range(4)]

    assert [value.int for value in generated] == sorted(value.int for value in generated)
    assert len(set(generated)) == 4


def test_generated_identifier_is_uuid7_with_current_millisecond_timestamp() -> None:
    before_milliseconds = time.time_ns() // 1_000_000
    identifier = ProjectId.generate()
    after_milliseconds = time.time_ns() // 1_000_000

    assert identifier.value.version == 7
    assert identifier.value.variant == uuid.RFC_4122
    assert before_milliseconds <= identifier.value.int >> 80 <= after_milliseconds


def test_identifiers_generated_concurrently_are_unique() -> None:
    generated_per_thread: list[list[UserId]] = [[] for _ in range(8)]

    def generate_into(target: list[UserId]) -> None:
        target.extend(UserId.generate() for _ in range(2_000))

    workers = [
        threading.Thread(target=generate_into, args=(target,)) for target in generated_per_thread
    ]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()

    all_generated = [identifier for target in generated_per_thread for identifier in target]
    assert len(set(all_generated)) == 8 * 2_000


def test_parse_round_trips_the_canonical_form() -> None:
    identifier = ThreadId.generate()

    assert ThreadId.parse(str(identifier)) == identifier


def test_kinds_with_the_same_value_are_not_equal() -> None:
    value = UserId.generate().value
    user_id: object = UserId(value)  # typed as object: mypy already rejects comparing the kinds
    project_id: object = ProjectId(value)

    assert user_id != project_id


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="empty"),
        pytest.param("not-an-identifier", id="garbage"),
        pytest.param(str(uuid.uuid4()), id="uuid version 4"),
        pytest.param("0192F0C1-7A3E-7C4D-9B1A-3F5E6D7C8B9A", id="uppercase"),
        pytest.param("{0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a}", id="braces"),
        pytest.param("0192f0c17a3e7c4d9b1a3f5e6d7c8b9a", id="no hyphens"),
        pytest.param("urn:uuid:0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a", id="urn"),
    ],
)
def test_parse_rejects_anything_but_canonical_uuid7(text: str) -> None:
    with pytest.raises(DmwError) as raised:
        ThreadId.parse(text)

    assert raised.value.code is ErrorCode.INVALID_IDENTIFIER
    assert raised.value.details == {"identifier_kind": "ThreadId"}
