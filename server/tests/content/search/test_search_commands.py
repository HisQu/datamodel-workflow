"""What Simeon's search-field commands mean in DMW's one search (`commands.py`), checked
without a corpus: his parser reads them (his package's tests own the grammar); DMW types the
result, finds his header and subentry in the corpus's split rule, and adds them to the
request's filter, refusing a contradiction. The search itself is in the behaviour cases."""

from __future__ import annotations

import pytest

from dmw.content.public.corpus import (
    AttachedKind,
    AttachedWith,
    LabelNamed,
    NothingAttached,
    SearchScoring,
)
from dmw.content.search.commands import (
    DevelopedForm,
    LabelCommand,
    SegmentRole,
    read_commands,
    segment_types_by_role,
    with_commands,
)
from dmw.kernel.errors import DmwError
from tests.content.fictional_corpora import REGISTER_SEGMENTATION

_ROLES = {SegmentRole.LEADING: frozenset({"head"}), SegmentRole.REPEATED: frozenset({"subentry"})}


def test_his_commands_are_read_into_dmws_settings() -> None:
    commands = read_commands(
        "/type:annotated benefice /scoring:constant /search_ontology "
        "/header_label:[person,place=Sonstwo] /subentry_label:place"
    )
    assert commands.words == "benefice"
    assert commands.form is DevelopedForm.ANNOTATED
    assert commands.scoring is SearchScoring.CONSTANT
    assert commands.in_statements
    assert commands.labels == (
        LabelCommand("person", SegmentRole.LEADING, None),
        LabelCommand("place", SegmentRole.LEADING, "Sonstwo"),
        LabelCommand("place", SegmentRole.REPEATED, None),
    )
    assert read_commands("/clear").clear
    assert read_commands("/type:all benefice").form is None


def test_his_parsers_refusal_is_a_plain_invalid_value() -> None:
    with pytest.raises(DmwError) as refused:
        read_commands("/type=raw benefice")
    assert refused.value.message == "Use ':' instead of '=' to assign search directive values."


def test_header_and_subentry_are_the_document_rules_leading_and_repeated_children() -> None:
    assert segment_types_by_role([REGISTER_SEGMENTATION]) == _ROLES


def test_commands_add_to_the_requests_filter() -> None:
    requested = AttachedWith(
        frozenset({AttachedKind.EXTRACTION_RESULT}), frozenset(), frozenset(), accepted_only=True
    )
    combined = with_commands(
        requested, read_commands("/type:annotated /header_label:person"), _ROLES
    )
    assert combined == AttachedWith(
        frozenset({AttachedKind.EXTRACTION_RESULT, AttachedKind.ANNOTATION}),
        frozenset(),
        frozenset(),
        accepted_only=True,
        named=frozenset({LabelNamed("person", frozenset({"head"}))}),
    )
    assert with_commands(None, read_commands("/type:raw a"), _ROLES) == NothingAttached(
        accepted_only=False
    )
    assert with_commands(requested, read_commands("a"), _ROLES) is requested


@pytest.mark.parametrize(
    ("requested", "query"),
    [
        (NothingAttached(accepted_only=False), "/type:annotated a"),
        (NothingAttached(accepted_only=False), "/header_label:person"),
        (None, "/type:raw /header_label:person"),
    ],
)
def test_nothing_attached_beside_a_kind_or_label_is_refused(
    requested: NothingAttached | None, query: str
) -> None:
    with pytest.raises(DmwError):
        with_commands(requested, read_commands(query), _ROLES)


def test_a_raw_command_agrees_with_a_raw_or_accepted_only_filter() -> None:
    """Sol r1 R5: `/type:raw` beside the same filter, or only "accepted data only", combines."""
    raw = read_commands("/type:raw a")
    nothing = NothingAttached(accepted_only=True)
    assert with_commands(nothing, raw, _ROLES) is nothing
    accepted = AttachedWith(frozenset(), frozenset(), frozenset(), accepted_only=True)
    assert with_commands(accepted, raw, _ROLES) == nothing


def test_corpora_that_give_one_segment_type_both_roles_refuse_a_label_command() -> None:
    """Sol r1 R2: one corpus's subentry would count as the other's header."""
    swapped = REGISTER_SEGMENTATION.model_copy(
        update={
            "rules": {
                "entry": REGISTER_SEGMENTATION.rules["entry"].model_copy(
                    update={"leading_segment_type": "subentry", "repeated_segment_type": "head"}
                )
            }
        }
    )
    with pytest.raises(DmwError):
        segment_types_by_role([REGISTER_SEGMENTATION, swapped])


def test_a_label_beside_a_raw_filter_and_command_is_refused() -> None:
    """Sol r2: `/type:raw` with a label stays a contradiction, whatever the request's filter."""
    with pytest.raises(DmwError):
        with_commands(
            NothingAttached(accepted_only=False),
            read_commands("/type:raw /header_label:person a"),
            _ROLES,
        )


def test_corpora_that_split_their_entries_differently_refuse_a_label_command() -> None:
    """Sol r2: a header in one corpus nested in another's subentry would count as a header."""
    other = REGISTER_SEGMENTATION.model_copy(
        update={
            "rules": {
                "entry": REGISTER_SEGMENTATION.rules["entry"].model_copy(
                    update={"leading_segment_type": None}
                )
            }
        }
    )
    with pytest.raises(DmwError):
        segment_types_by_role([REGISTER_SEGMENTATION, other])
    assert segment_types_by_role([REGISTER_SEGMENTATION, REGISTER_SEGMENTATION]) == _ROLES
