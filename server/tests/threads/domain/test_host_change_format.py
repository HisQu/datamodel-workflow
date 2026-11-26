"""Spec: T-8, T-9 and Johannes's 26 Nov 10:50 decision "One stored event": a host change and
the settings it goes with are one stored entry (format 2), and entries stored before it read as
written (format 1), with no migration. Fictional IDs only."""

from __future__ import annotations

import pytest
from pydantic import TypeAdapter, ValidationError

from dmw.threads.domain.entries import (
    EntryPayload,
    HostingChange,
    HostingChangedPayload,
    HostingReason,
)
from dmw.threads.domain.host_change_format import CarriedSettings
from dmw.threads.domain.path_view import fold_path
from tests.threads.log_builder import BINDINGS, CONNECTOR, OUTLINE, LogBuilder, settings

PAYLOAD = TypeAdapter[EntryPayload](EntryPayload)


def test_a_host_change_stored_before_the_format_reads_as_the_host_change_alone() -> None:
    stored = {
        "kind": "hosting_changed",
        "change": "went_live",
        "connector_id": str(CONNECTOR),
        "reason": "attached",
    }

    read = PAYLOAD.validate_python(stored)

    assert isinstance(read, HostingChangedPayload)
    assert (read.format, read.settings) == (1, None)
    assert read.model_dump(mode="json") == stored, "a format 1 entry is stored as before"


def test_the_go_live_with_its_settings_sets_both_in_one_entry() -> None:
    chosen = settings().model_copy(update={"permission_profile": "chosen-profile"})
    log = LogBuilder().started(workflow=False)
    log.appended(
        HostingChangedPayload(
            kind="hosting_changed",
            change=HostingChange.WENT_LIVE,
            connector_id=str(CONNECTOR),
            reason=HostingReason.ATTACHED,
            format=2,
            settings=CarriedSettings(settings=chosen, bindings=BINDINGS),
        )
    )

    view = fold_path(log.entries, OUTLINE, first_own_number=1)

    assert view.attached_connector == str(CONNECTOR)
    assert view.settings.permission_profile == "chosen-profile"
    assert view.last_number == len(log.entries)


@pytest.mark.parametrize(
    "fields",
    [
        {"format": 2},
        {
            "settings": {
                "settings": settings().model_dump(mode="json"),
                "bindings": BINDINGS.model_dump(mode="json"),
            }
        },
    ],
    ids=["format 2 without settings", "settings without format 2"],
)
def test_a_host_change_whose_format_and_settings_disagree_is_refused(
    fields: dict[str, object],
) -> None:
    stored = {
        "kind": "hosting_changed",
        "change": "went_live",
        "connector_id": str(CONNECTOR),
        "reason": "attached",
        **fields,
    }

    with pytest.raises(ValidationError):
        PAYLOAD.validate_python(stored)
