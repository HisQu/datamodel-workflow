"""Version references are the core of FAIR linkage (NFR-16): one exact, canonical form."""

from __future__ import annotations

import dataclasses
import uuid
from typing import Final

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef

ITEM_ID_TEXT: Final = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a"
SHA1_OBJECT_ID: Final = "3b18e512dba79e4c8300dd08aeb37f8e728b8dad"
SHA256_OBJECT_ID: Final = "8f434346648f6b96df89dda901c5176b10a6d83961dd3c1ac88b59b2dc327aa4"


@pytest.mark.parametrize("object_id", [SHA1_OBJECT_ID, SHA256_OBJECT_ID])
def test_canonical_form_round_trips(object_id: str) -> None:
    text = f"{ITEM_ID_TEXT}@{object_id}"

    reference = VersionRef.parse(text)

    assert reference.item_id == ItemId.parse(ITEM_ID_TEXT)
    assert reference.version == GitObjectId(object_id)
    assert str(reference) == text
    assert VersionRef.parse(str(reference)) == reference


def test_generated_reference_round_trips() -> None:
    reference = VersionRef(item_id=ItemId.generate(), version=GitObjectId(SHA1_OBJECT_ID))

    assert VersionRef.parse(str(reference)) == reference


def test_equal_references_are_interchangeable_as_keys() -> None:
    first = VersionRef.parse(f"{ITEM_ID_TEXT}@{SHA1_OBJECT_ID}")
    second = VersionRef.parse(f"{ITEM_ID_TEXT}@{SHA1_OBJECT_ID}")
    other_version = VersionRef.parse(f"{ITEM_ID_TEXT}@{SHA256_OBJECT_ID}")

    assert first == second
    assert hash(first) == hash(second)
    assert {first, second, other_version} == {first, other_version}


def test_reference_is_immutable() -> None:
    reference = VersionRef.parse(f"{ITEM_ID_TEXT}@{SHA1_OBJECT_ID}")

    with pytest.raises(dataclasses.FrozenInstanceError):
        reference.version = GitObjectId(SHA256_OBJECT_ID)  # type: ignore[misc]  # the point of the test


@pytest.mark.parametrize(
    ("text", "invalid_part"),
    [
        pytest.param("", None, id="empty"),
        pytest.param(ITEM_ID_TEXT, None, id="no separator"),
        pytest.param(
            f"{ITEM_ID_TEXT}@{SHA1_OBJECT_ID}@{SHA1_OBJECT_ID}", None, id="two separators"
        ),
        pytest.param(f"@{SHA1_OBJECT_ID}", "item_id", id="missing item id"),
        pytest.param(f"{ITEM_ID_TEXT}@", "version", id="missing version"),
        pytest.param(f"{ITEM_ID_TEXT.upper()}@{SHA1_OBJECT_ID}", "item_id", id="uppercase item id"),
        pytest.param(f"{{{ITEM_ID_TEXT}}}@{SHA1_OBJECT_ID}", "item_id", id="braced item id"),
        pytest.param(f"urn:uuid:{ITEM_ID_TEXT}@{SHA1_OBJECT_ID}", "item_id", id="urn item id"),
        pytest.param(
            f"{ITEM_ID_TEXT.replace('-', '')}@{SHA1_OBJECT_ID}",
            "item_id",
            id="item id without hyphens",
        ),
        pytest.param(f"{uuid.uuid4()}@{SHA1_OBJECT_ID}", "item_id", id="item id not version 7"),
        pytest.param(f" {ITEM_ID_TEXT}@{SHA1_OBJECT_ID}", "item_id", id="leading whitespace"),
        pytest.param(f"{ITEM_ID_TEXT}@{SHA1_OBJECT_ID}\n", "version", id="trailing newline"),
        pytest.param(f"{ITEM_ID_TEXT}@{SHA1_OBJECT_ID.upper()}", "version", id="uppercase version"),
        pytest.param(f"{ITEM_ID_TEXT}@{SHA1_OBJECT_ID[:-1]}", "version", id="39 hex characters"),
        pytest.param(f"{ITEM_ID_TEXT}@{SHA1_OBJECT_ID}0", "version", id="41 hex characters"),
        pytest.param(f"{ITEM_ID_TEXT}@{'g' * 40}", "version", id="not hexadecimal"),
        pytest.param(f"{ITEM_ID_TEXT}@{'0' * 40}", "version", id="all-zero object id"),
        pytest.param(f"{ITEM_ID_TEXT}@main", "version", id="branch name instead of object id"),
    ],
)
def test_non_canonical_or_invalid_text_is_rejected(text: str, invalid_part: str | None) -> None:
    with pytest.raises(DmwError) as raised:
        VersionRef.parse(text)

    assert raised.value.code is ErrorCode.INVALID_VERSION_REFERENCE
    assert raised.value.details.get("invalid_part") == invalid_part
