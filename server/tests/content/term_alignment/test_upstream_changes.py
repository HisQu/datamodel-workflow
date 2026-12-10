"""What an import adds to the pinned items and retires from them besides moving the pins (built
provisionally 2026-12-09): the two inputs' lines, the read, the new items and the key. Pure;
fictional pins and files."""

from __future__ import annotations

import hashlib

import pytest

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.project.item_contents import (
    DerivationRuleContent,
    FewShotExampleContent,
    ShapesContent,
)
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.term_alignment.upstream_changes import (
    AddedFile,
    PinChanges,
    pin_changes,
)
from dmw.content.term_alignment.upstream_imports import (
    RequestedVersion,
    follow_key,
    planned_import,
)
from dmw.content.term_alignment.upstream_items import (
    EntryInput,
    new_pinned_item,
    upstream_example_tag,
)
from dmw.content.term_alignment.upstream_modules import UpstreamModule, UpstreamModules
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId

REPOSITORY = "https://github.com/Fictional/Ontology"
OLD = "a" * 40
NEW = "b" * 40
CORE = "019a0000-0000-7000-8000-000000000001"
EXAMPLE = "019a0000-0000-7000-8000-000000000002"
VERSION = RequestedVersion(REPOSITORY, "core")


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _pin(module: str, path: str, text: str) -> UpstreamModule:
    return UpstreamModule(
        module=module,
        repository=REPOSITORY,
        commit=OLD,
        path=path,
        sha256=_sha(text),
        item_sha256="c" * 64,
        ref="core",
    )


PINS = UpstreamModules(
    modules=(_pin(CORE, "src/core.ttl", "core\n"), _pin(EXAMPLE, "src/mockup/a.ttl", "a\n"))
)


def test_the_lines_name_each_file_with_its_kind_and_each_item_by_id() -> None:
    changes = pin_changes(
        "src/shapes/s.ttl as shapes\n\n src/rules/r.rq as RULE \n"
        "src/mockup/dmw/b.ttl as example for 10207996\n",
        f"{EXAMPLE}\n{EXAMPLE}\n",
    )

    assert changes.added == (
        AddedFile("src/shapes/s.ttl", ProjectItemKind.SHAPES, None),
        AddedFile("src/rules/r.rq", ProjectItemKind.DERIVATION_RULE, None),
        AddedFile("src/mockup/dmw/b.ttl", ProjectItemKind.FEW_SHOT_EXAMPLE, "10207996"),
    )
    assert changes.retired == (ItemId.parse(EXAMPLE),), "an item named twice is retired once"
    assert not pin_changes("", "  \n"), "empty inputs change nothing"


@pytest.mark.parametrize(
    ("added", "retired", "field"),
    [
        ("src/a.ttl", "", "add"),  # no kind
        ("src/a.ttl as skill", "", "add"),  # a skill is adopted from its folder
        ("../a.ttl as module", "", "add"),
        ("src/a.ttl as example", "", "add"),  # an example's input is a corpus entry
        ("src/a.ttl as module for 10207996", "", "add"),
        ("src/a.ttl as module\nsrc/a.ttl as shapes", "", "add"),
        ("", "RG III 01482", "retire"),
    ],
)
def test_a_line_the_import_cannot_read_is_refused_naming_its_input(
    added: str, retired: str, field: str
) -> None:
    with pytest.raises(DmwError) as refused:
        pin_changes(added, retired)

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["field"] == field


def test_a_retired_item_loses_its_pin_unread_and_an_added_file_is_read() -> None:
    changes = PinChanges(
        added=(AddedFile("src/mockup/dmw/b.ttl", ProjectItemKind.FEW_SHOT_EXAMPLE, "1"),),
        retired=(ItemId.parse(EXAMPLE),),
    )
    files = {"src/core.ttl": b"core\n", "src/mockup/dmw/b.ttl": b"b\r\n"}

    plan = planned_import(
        PINS,
        version=VERSION,
        commit=NEW,
        files=files,  # the retired example's file is gone upstream
        item_sha256=lambda _pin, _text: "d" * 64,
        licence_of=lambda *_: None,
        changes=changes,
    )

    assert [pin.module for pin in plan.pins.modules] == [CORE]
    assert plan.pins.modules[0].commit == NEW
    assert plan.changed == (), "the module's file did not change"
    assert plan.added == ((changes.added[0], "b\n"),), "read as the pins hash it"


def test_an_import_that_only_adds_is_proposed_at_the_pinned_commit() -> None:
    pinned = PINS.model_copy(
        update={"modules": tuple(pin.model_copy(update={"commit": NEW}) for pin in PINS.modules)}
    )
    added = PinChanges(added=(AddedFile("src/rules/r.rq", ProjectItemKind.DERIVATION_RULE, None),))
    files = {"src/core.ttl": b"core\n", "src/mockup/a.ttl": b"a\n", "src/rules/r.rq": b"x"}

    plan = planned_import(
        pinned,
        version=VERSION,
        commit=NEW,
        files=files,
        item_sha256=lambda *_: "",
        licence_of=lambda *_: None,
        changes=added,
    )

    assert plan.pins == pinned
    assert [file.path for file, _text in plan.added] == ["src/rules/r.rq"]
    with pytest.raises(DmwError, match="already name"):
        planned_import(
            pinned,
            version=VERSION,
            commit=NEW,
            files=files,
            item_sha256=lambda *_: "",
            licence_of=lambda *_: None,
        )


@pytest.mark.parametrize(
    ("path", "files", "message"),
    [
        ("src/mockup/a.ttl", {"src/mockup/a.ttl": b"a\n"}, "follow src/mockup/a.ttl already"),
        ("src/new.ttl", {}, "src/new.ttl is not in"),
    ],
)
def test_an_added_file_the_pins_follow_or_the_commit_lacks_is_refused(
    path: str, files: dict[str, bytes], message: str
) -> None:
    changes = PinChanges(added=(AddedFile(path, ProjectItemKind.ONTOLOGY_MODULE, None),))

    with pytest.raises(DmwError, match=message):
        planned_import(
            PINS,
            version=VERSION,
            commit=NEW,
            files={"src/core.ttl": b"core\n", "src/mockup/a.ttl": b"a\n", **files},
            item_sha256=lambda *_: "d" * 64,
            licence_of=lambda *_: None,
            changes=changes,
        )


def test_an_import_with_changes_is_a_change_set_of_its_own() -> None:
    plain = follow_key(PINS, VERSION, NEW)
    retiring = follow_key(PINS, VERSION, NEW, PinChanges(retired=(ItemId.parse(EXAMPLE),)))

    assert plain == follow_key(PINS, VERSION, NEW, PinChanges()), "no changes: the key it had"
    assert retiring != plain


def test_a_new_item_holds_its_file_where_its_kind_keeps_it() -> None:
    entry = EntryInput(text="Fictional head.\n1. Fictional regest.", source=f"{CORE}@{'e' * 40}")

    example = new_pinned_item(
        ProjectItemKind.FEW_SHOT_EXAMPLE,
        "src/mockup/b.ttl",
        "turtle",
        repository=REPOSITORY,
        entry=entry,
    )
    shapes = new_pinned_item(
        ProjectItemKind.SHAPES, "src/shapes/s.ttl", "shapes", repository=REPOSITORY
    )
    rule = new_pinned_item(
        ProjectItemKind.DERIVATION_RULE, "src/r/a.rq", "CONSTRUCT\n", repository=REPOSITORY
    )
    guide = new_pinned_item(
        ProjectItemKind.ARTIFACT, "src/guide/g.md", "# G\n", repository=REPOSITORY
    )

    assert isinstance(example, FewShotExampleContent)
    assert (example.name, example.output_turtle) == ("b.ttl", "turtle")
    assert (example.input_text, example.source) == (entry.text, entry.source)
    assert example.tags == (upstream_example_tag(REPOSITORY),)
    assert isinstance(shapes, ShapesContent)
    assert (shapes.turtle, shapes.recorded_shapes) == ("shapes", ())
    assert isinstance(rule, DerivationRuleContent)
    assert (rule.name, rule.sparql) == ("a.rq", "CONSTRUCT"), "rules run in their names' order"
    assert isinstance(guide, ArtifactContent)
    assert guide.content == "# G\n"


def test_the_examples_of_one_repository_share_one_tag_that_names_it() -> None:
    """However the pins write the address: a step selects them by this tag."""
    tag = upstream_example_tag("https://github.com/HisQu/Ontology-Development")

    assert tag == upstream_example_tag("https://github.com/hisqu/ontology-development/")
    assert tag == "upstream:github.com/hisqu/ontology-development"
    assert tag != upstream_example_tag("https://github.com/HisQu/Other")
