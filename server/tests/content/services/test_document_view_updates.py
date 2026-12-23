"""When a change removes or renames terms the project's document view names, its review offers
the view's update in the same change set (#283): a renamed term takes its new name, a removed
term leaves the list that names it. Where that would not clear what the merge refuses, or would
leave no valid view, nothing is offered and a person revises the view. Pure; fictional terms."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.conflicts.model import TermChange, TermChangeKind
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.definition_context import DefinitionProblem
from dmw.content.services.change_sets.document_view_admission import ViewBlock
from dmw.content.services.change_sets.document_view_updates import view_update
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef

if TYPE_CHECKING:
    from pydantic import JsonValue

EX: Final = "https://example.invalid/fictional#"
REFERENCE: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("a" * 40))


def _view(content: JsonValue) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Fictional view",
            "media_type": "application/json",
            "schema": "dmw-abox-view/1",
            "derived_from": [],
            "content": content,
        }
    )


def _block(term: str | None, field: str = "abox_view.evidence.classes.0") -> ViewBlock:
    return ViewBlock(problem=DefinitionProblem(field, "gone"), term=term, role="class")


def _removed(term: str, renamed_to: str | None = None) -> TermChange:
    kinds = (
        (TermChangeKind.REMOVED, TermChangeKind.RENAMED)
        if renamed_to
        else (TermChangeKind.REMOVED,)
    )
    return TermChange(iri=term, kinds=kinds, labels=(), renamed_to=renamed_to)


def test_a_renamed_term_takes_its_new_name_and_a_removed_one_leaves_its_list() -> None:
    view = _view(
        {
            "evidence": {"classes": [f"{EX}Proxy", f"{EX}Mention"], "properties": [f"{EX}name"]},
            "mention_path": [f"{EX}refersTo", f"{EX}attests"],
            "entities": [
                {"classes": [f"{EX}Person"], "title": [{"language": "en", "text": "Persons"}]}
            ],
        }
    )

    update = view_update(
        REFERENCE,
        view,
        [_block(f"{EX}Proxy"), _block(f"{EX}attests", "abox_view.mention_path.1")],
        [_removed(f"{EX}Proxy", renamed_to=f"{EX}Attestation"), _removed(f"{EX}attests")],
    )

    assert update is not None
    assert update.reference == REFERENCE
    assert update.artifact.content == {
        "evidence": {"classes": [f"{EX}Attestation", f"{EX}Mention"], "properties": [f"{EX}name"]},
        "mention_path": [f"{EX}refersTo"],
        "entities": [
            {"classes": [f"{EX}Person"], "title": [{"language": "en", "text": "Persons"}]}
        ],
    }


def test_a_rename_onto_a_term_the_list_names_already_keeps_it_once() -> None:
    view = _view({"evidence": {"classes": [f"{EX}Proxy", f"{EX}Attestation"]}})

    update = view_update(
        REFERENCE,
        view,
        [_block(f"{EX}Proxy")],
        [_removed(f"{EX}Proxy", renamed_to=f"{EX}Attestation")],
    )

    assert update is not None
    assert update.artifact.content == {"evidence": {"classes": [f"{EX}Attestation"]}}


def test_nothing_is_offered_where_a_person_must_revise_the_view() -> None:
    single = _view({"evidence": {"classes": [f"{EX}Mention"]}, "mention_successor": f"{EX}next"})
    only = _view({"evidence": {"classes": [f"{EX}Proxy"]}})
    kept = _view({"evidence": {"classes": [f"{EX}Mention"]}})

    # A removed term that is a field's own value, not one of a list's.
    assert view_update(REFERENCE, single, [_block(f"{EX}next")], [_removed(f"{EX}next")]) is None
    # Leaving it out leaves the view naming nothing, which is no view.
    assert view_update(REFERENCE, only, [_block(f"{EX}Proxy")], [_removed(f"{EX}Proxy")]) is None
    # The term is still in the data model, only no longer in that role: no rename to follow.
    assert view_update(REFERENCE, kept, [_block(f"{EX}Mention")], []) is None
    # The bound item is no view at all.
    assert view_update(REFERENCE, kept, [_block(None, "roles.abox_view")], []) is None
