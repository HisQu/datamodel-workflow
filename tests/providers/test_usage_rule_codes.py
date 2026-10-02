"""Caller rules identify precise reservation and allowance failures."""

from datamodel_workflow.connections.usage_policy import (
    UsageLimitExceeded,
    UsageReservation,
    check_usage_allowance,
    calculate_reservation_tokens,
)

from dataclasses import FrozenInstanceError

import pytest


from datamodel_workflow.core.usage import MAX_BSON_INTEGER
from datamodel_workflow.core.errors import InvalidRequest


@pytest.mark.parametrize(
    "arguments,code",
    [
        (("", 0, 1, None), "usage.reservation.invalid_id"),
        (("r" * 121, 0, 1, None), "usage.reservation.invalid_id"),
        (("r", -1, 1, None), "usage.reservation.invalid_estimated_tokens"),
        (("r", True, 1, None), "usage.reservation.invalid_estimated_tokens"),
        (
            ("r", MAX_BSON_INTEGER + 1, 1, None),
            "usage.reservation.invalid_estimated_tokens",
        ),
        (("r", 0, 0, None), "usage.reservation.invalid_output_cap"),
        (("r", 0, True, None), "usage.reservation.invalid_output_cap"),
        (("r", 0, MAX_BSON_INTEGER + 1, None), "usage.reservation.invalid_output_cap"),
        (("r", MAX_BSON_INTEGER, 1, None), "usage.reservation.storage_limit"),
        (("r", 0, None, MAX_BSON_INTEGER + 1), "usage.reservation.storage_limit"),
        (("r", 0, None, None), "generation.output_estimate_required"),
        (("r", 0, None, 0), "generation.output_estimate_required"),
        (("r", 0, None, True), "generation.output_estimate_required"),
    ],
)
def test_reservation_rules_are_explicit(arguments, code):
    with pytest.raises(InvalidRequest) as failure:
        calculate_reservation_tokens(*arguments)
    assert failure.value.code == code


def test_reservation_valid_boundaries_and_frozen_snapshot():
    reservation = UsageReservation(
        reservation_id="r" * 120, estimated_tokens=0, max_output_tokens=1
    )
    assert calculate_reservation_tokens("r" * 120, 0, 1, None) == 1
    assert (
        calculate_reservation_tokens("r", MAX_BSON_INTEGER - 1, 1, None)
        == MAX_BSON_INTEGER
    )
    assert (
        calculate_reservation_tokens("r", 0, MAX_BSON_INTEGER, None) == MAX_BSON_INTEGER
    )
    assert (
        calculate_reservation_tokens("r", 0, None, MAX_BSON_INTEGER) == MAX_BSON_INTEGER
    )
    with pytest.raises(FrozenInstanceError):
        reservation.estimated_tokens = 1


@pytest.mark.parametrize(
    "charged,guard,cap,code",
    [
        ({"reserved_calls": 2}, 1, 5, "usage.limit.calls"),
        ({"guard_tokens": 9}, 2, 5, "usage.limit.tokens"),
        ({}, 1, None, "usage.limit.output_cap_required"),
        ({}, 1, 6, "usage.limit.output_cap"),
        ({"reserved_calls": MAX_BSON_INTEGER}, 1, 5, "usage.counter.storage_limit"),
        ({"guard_tokens": MAX_BSON_INTEGER}, 1, 5, "usage.counter.storage_limit"),
    ],
)
def test_allowance_rules_preserve_worker_reason_and_valid_neighbor(
    charged, guard, cap, code
):
    policy = {"max_calls": 2, "max_estimated_tokens": 10, "max_output_tokens": 5}
    with pytest.raises(UsageLimitExceeded) as failure:
        check_usage_allowance({"usage": {"policy": policy, **charged}}, guard, cap)
    assert failure.value.code == code
    reason = (
        "usage_counter_storage_limit"
        if code == "usage.counter.storage_limit"
        else "connection_usage_limit_exceeded"
    )
    assert str(failure.value) == reason
    check_usage_allowance(
        {"usage": {"policy": policy, "reserved_calls": 1, "guard_tokens": 9}}, 1, 5
    )


def test_unconfigured_allowance_and_managed_output_still_dispatch():
    check_usage_allowance({}, 1, None)
    check_usage_allowance(
        {
            "usage": {
                "policy": {
                    "max_calls": 1,
                    "max_estimated_tokens": 1,
                    "max_output_tokens": None,
                }
            }
        },
        1,
        None,
    )
