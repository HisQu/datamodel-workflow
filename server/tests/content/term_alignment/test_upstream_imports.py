"""What an import of a newer upstream version names and changes (open work E3): the version
from one line and the pins, and the pins and modules after the read. Pure; fictional pins."""

from __future__ import annotations

import hashlib

import pytest

from dmw.content.project.item_contents import OntologyModuleContent
from dmw.content.services.project.upstream_import_edits import ImportedFiles
from dmw.content.term_alignment.upstream_imports import (
    ModuleSource,
    PinnedRepository,
    PlannedImport,
    RequestedVersion,
    follow_key,
    is_current,
    legacy_follow_key,
    lost_local_edits,
    pinned_repositories,
    planned_import,
    requested_version,
)
from dmw.content.term_alignment.upstream_modules import (
    UpstreamModule,
    UpstreamModules,
    require_admissible_pins,
    require_one_pin_per_module,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.remote_addresses import remote_identity
from tests.seed.seed_files import item_file_codec

REPOSITORY = "https://github.com/Fictional/Ontology"
STANDARD = "https://github.com/fictional-w3c/time"
OLD = "a" * 40
NEW = "b" * 40


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _no_licence(_pin: UpstreamModule, _text: str) -> None:
    """Files that declare no licence: each pin keeps its own."""


def _pin(number: int, repository: str, path: str, text: str, ref: str | None) -> UpstreamModule:
    return UpstreamModule(
        module=f"019a0000-0000-7000-8000-{number:012d}",
        repository=repository,
        commit=OLD,
        path=path,
        sha256=_sha(text),
        item_sha256="c" * 64,
        ref=ref,
    )


PINS = UpstreamModules(
    modules=(
        _pin(1, REPOSITORY, "src/core.ttl", "core\n", "core"),
        _pin(2, REPOSITORY, "src/geo.ttl", "geo\n", "core"),
        _pin(3, STANDARD, "rdf/time.ttl", "time\n", None),
    )
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", RequestedVersion(REPOSITORY, "core")),
        ("v0.7.0", RequestedVersion(REPOSITORY, "v0.7.0")),
        (f"https://github.com/fictional/ontology/tree/{NEW}", RequestedVersion(REPOSITORY, NEW)),
        (f"{STANDARD}.git main", RequestedVersion(STANDARD, "main")),
        # A link without a scheme and a branch after the repository, as on 3 Dec.
        ("github.com/Fictional/Ontology/offices", RequestedVersion(REPOSITORY, "offices")),
    ],
)
def test_the_version_comes_from_the_line_and_else_from_the_pins(
    text: str, expected: RequestedVersion
) -> None:
    assert requested_version(text, PINS) == expected


@pytest.mark.parametrize(
    "text",
    [
        STANDARD,  # its pin follows no branch or tag
        "https://github.com/Fictional/Other",  # no module is pinned to it
        "git@github.com:Fictional/Other.git main",  # in any of its forms
    ],
)
def test_a_line_that_names_too_little_or_another_repository_is_refused(text: str) -> None:
    """What the line can't be read as is `test_version_references`'s."""
    with pytest.raises(DmwError) as refused:
        requested_version(text, PINS)

    assert refused.value.code is ErrorCode.INVALID_VALUE


def test_only_a_changed_file_changes_its_module_and_every_pin_of_the_repository_moves() -> None:
    files = {"src/core.ttl": b"core\r\nmore\r\n", "src/geo.ttl": b"geo\n"}

    plan = planned_import(
        PINS,
        version=RequestedVersion(REPOSITORY, "v0.7.0"),
        commit=NEW,
        files=files,
        item_sha256=lambda _pin, text: _sha(f"stored {text}"),
        licence_of=_no_licence,
    )

    core, geo, time = plan.pins.modules
    (changed,) = plan.changed
    assert (changed.pin.module, changed.text) == (core.module, "core\nmore\n")
    assert (core.commit, core.ref, core.sha256) == (NEW, "v0.7.0", _sha("core\nmore\n"))
    assert core.item_sha256 == _sha("stored core\nmore\n")
    assert (geo.commit, geo.sha256, geo.item_sha256) == (NEW, _sha("geo\n"), "c" * 64)
    assert time == PINS.modules[2], "another repository's pin stays"


def test_a_named_commit_keeps_the_branch_the_pins_follow() -> None:
    files = {"src/core.ttl": b"core\n", "src/geo.ttl": b"geo\n"}

    plan = planned_import(
        PINS,
        version=RequestedVersion(REPOSITORY, NEW),
        commit=NEW,
        files=files,
        item_sha256=lambda _pin, _text: "unused",
        licence_of=_no_licence,
    )

    assert {(pin.commit, pin.ref) for pin in plan.pins.modules[:2]} == {(NEW, "core")}
    assert plan.changed == ()


@pytest.mark.parametrize(
    "files",
    [
        {"src/core.ttl": b"core\n", "src/geo.ttl": b"geo\n"},  # the pins name this already
        {"src/core.ttl": b"core\n"},  # a pinned path is gone
        {"src/core.ttl": b"\xff", "src/geo.ttl": b"geo\n"},  # not UTF-8
    ],
)
def test_an_import_that_changes_nothing_or_misses_a_file_is_refused(
    files: dict[str, bytes],
) -> None:
    with pytest.raises(DmwError) as refused:
        planned_import(
            PINS,
            version=RequestedVersion(REPOSITORY, "core"),
            commit=OLD,
            files=files,
            item_sha256=lambda _pin, _text: "unused",
            licence_of=_no_licence,
        )

    assert refused.value.code is ErrorCode.INVALID_VALUE


def test_pins_that_write_one_repository_differently_move_together() -> None:
    pins = UpstreamModules(
        modules=(
            _pin(1, REPOSITORY, "src/core.ttl", "core\n", "core"),
            _pin(2, f"{REPOSITORY.lower()}.git", "src/geo.ttl", "geo\n", None),
            _pin(3, f"{REPOSITORY}/", "src/time.ttl", "time\n", None),
        )
    )
    files = {"src/core.ttl": b"core\n", "src/geo.ttl": b"geo\n", "src/time.ttl": b"time\n"}

    version = requested_version("", pins)
    plan = planned_import(
        pins,
        version=version,
        commit=NEW,
        files=files,
        item_sha256=lambda _pin, _text: "unused",
        licence_of=_no_licence,
    )

    assert version == RequestedVersion(REPOSITORY, "core"), "one repository, not three"
    assert [(pin.commit, pin.ref) for pin in plan.pins.modules] == [(NEW, "core")] * 3


def test_a_repository_is_followed_only_when_its_pins_follow_one_branch_or_tag() -> None:
    split = UpstreamModules(
        modules=(
            _pin(1, REPOSITORY, "src/core.ttl", "core\n", "core"),
            _pin(2, REPOSITORY, "src/geo.ttl", "geo\n", "dev"),
            _pin(3, STANDARD, "rdf/time.ttl", "time\n", "main"),
            _pin(4, STANDARD, "rdf/time-entry.ttl", "entry\n", None),
        )
    )

    assert pinned_repositories(PINS) == (
        PinnedRepository(REPOSITORY, "core"),
        PinnedRepository(STANDARD, None),
    ), "a repository whose pins follow nothing is listed, following nothing"
    assert pinned_repositories(split) == (
        PinnedRepository(REPOSITORY, None),
        PinnedRepository(STANDARD, "main"),
    ), (
        "pins of one repository that follow two branches name no one to follow; a pin "
        "written before pins named one follows the others', as a person's import does"
    )
    assert requested_version(STANDARD, split) == RequestedVersion(STANDARD, "main")


def test_one_proposal_per_repository_and_commit_and_a_new_branch_is_its_own() -> None:
    fork = RequestedVersion("https://github.com/Fictional/Fork", "core")
    core = RequestedVersion(REPOSITORY, "core")

    assert follow_key(PINS, core, NEW) != follow_key(PINS, fork, NEW)
    assert follow_key(PINS, RequestedVersion(f"{REPOSITORY.lower()}.git", "core"), NEW) == (
        follow_key(PINS, core, NEW)
    ), "one repository, however the pins write it"
    assert follow_key(PINS, RequestedVersion(REPOSITORY, NEW), NEW) == follow_key(
        PINS, core, NEW
    ), "a named commit changes no branch the pins follow"
    assert follow_key(PINS, RequestedVersion(REPOSITORY, "dev"), NEW) != follow_key(
        PINS, core, NEW
    ), "choosing another branch is a change of its own, even at a commit proposed before"


def test_a_file_bound_after_a_proposal_opens_its_own_change_set_for_that_commit() -> None:
    """What one key proposes is the repository's binding (which item follows which file) at
    one commit: a file bound later, from any commit, gets a key of its own, so a change set
    proposed or merged before never stands for it; moving the pins to other commits keeps the
    binding and the key, so an open proposal for a commit is resumed, not doubled."""
    guide = _pin(4, REPOSITORY, "src/guide/extraction.md", "guide\n", "core")
    core = RequestedVersion(REPOSITORY, "core")
    for commit in (OLD, "d" * 40):
        bound = PINS.model_copy(
            update={"modules": (*PINS.modules, guide.model_copy(update={"commit": commit}))}
        )
        assert follow_key(bound, core, NEW) != follow_key(PINS, core, NEW), commit
    moved = PINS.model_copy(
        update={"modules": tuple(pin.model_copy(update={"commit": NEW}) for pin in PINS.modules)}
    )
    held_older = bound.model_copy(
        update={"modules": tuple(pin.model_copy(update={"commit": OLD}) for pin in bound.modules)}
    )

    assert follow_key(moved, core, "e" * 40) == follow_key(PINS, core, "e" * 40)
    assert not is_current(bound, core, OLD), "a pin at another commit makes it new"
    assert is_current(held_older, core, OLD)


def test_two_bindings_never_share_a_key_whatever_their_paths_hold() -> None:
    """Sol round 2: one pin's path could spell out two pins of another binding. Pins built
    without admission (`model_construct`) show the key tells them apart anyway."""
    first, second = PINS.modules[0], PINS.modules[1]
    two = UpstreamModules.model_construct(modules=(first, second))
    spelled = first.model_construct(
        **{**first.model_dump(), "path": f"{first.path}\n{second.module} {second.path}"}
    )
    one = UpstreamModules.model_construct(modules=(spelled,))
    core = RequestedVersion(REPOSITORY, "core")

    assert follow_key(two, core, NEW) != follow_key(one, core, NEW)


@pytest.mark.parametrize("path", ["src/a\nb.ttl", "src/a\tb.ttl", "src/a\x00b.ttl"])
def test_a_pinned_path_holds_no_control_character(path: str) -> None:
    with pytest.raises(ValueError, match="path"):
        UpstreamModule.model_validate({**PINS.modules[0].model_dump(), "path": path})


def test_the_key_a_proposal_was_stored_under_before_bindings_is_still_known() -> None:
    """Keys stored before 3 Dec name the repository (and a branch the pins switch to) and the
    commit, never the binding: an import finds a proposal made under one (Sol round 2)."""
    core = RequestedVersion(REPOSITORY, "core")
    dev = RequestedVersion(REPOSITORY, "dev")

    assert legacy_follow_key(PINS, core, NEW) == (
        f"upstream-follow:{_sha(remote_identity(REPOSITORY))[:16]}:{NEW}"
    )
    assert legacy_follow_key(PINS, dev, NEW) == (
        f"upstream-follow:{_sha(remote_identity(REPOSITORY) + chr(10) + 'dev')[:16]}:{NEW}"
    )
    assert legacy_follow_key(PINS, core, NEW) != follow_key(PINS, core, NEW)


def test_each_pinned_repository_is_listed_once_with_the_branch_a_check_reads() -> None:
    mixed = UpstreamModules(
        modules=(
            _pin(1, REPOSITORY, "src/core.ttl", "core\n", "core"),
            _pin(2, f"{REPOSITORY.lower()}.git", "src/geo.ttl", "geo\n", None),
            _pin(3, STANDARD, "rdf/time.ttl", "time\n", None),
        )
    )

    assert pinned_repositories(mixed) == (
        PinnedRepository(REPOSITORY, "core"),
        PinnedRepository(STANDARD, None),
    ), "one repository however its pins write it; a pin without a branch follows the others'"


def test_nothing_is_new_only_at_the_pinned_commit_on_the_branch_the_pins_follow() -> None:
    core = RequestedVersion(REPOSITORY, "core")

    assert is_current(PINS, core, OLD)
    assert not is_current(PINS, core, NEW), "a new commit"
    assert not is_current(PINS, RequestedVersion(REPOSITORY, "dev"), OLD), "a new branch"
    assert not is_current(PINS, RequestedVersion(STANDARD, "main"), OLD), (
        "pins that follow no branch yet take the one named"
    )
    assert is_current(PINS, RequestedVersion(STANDARD, OLD), OLD), "a named commit"


BASE = "1" * 64
OURS = "2" * 64
THEIRS = "3" * 64
STORED_BY_IMPORT = "4" * 64
"""What the import stores: the new file and its own change beside it (a name without a number)."""


@pytest.mark.parametrize(
    ("last_imported", "stored", "lost"),
    [
        (BASE, BASE, False),  # no edit in DMW: the new file is taken
        # DMW's edit is in the new file already; the import's own change beside it (a module's
        # name losing its number) is no edit of DMW's
        (BASE, THEIRS, False),
        (BASE, OURS, True),  # DMW's edit is not in the new file: taking it would drop it
        (None, OURS, True),  # a pin without an item hash can't tell: nothing is lost on a guess
        (None, THEIRS, False),  # ... unless the new file gives the stored item exactly
    ],
)
def test_a_new_file_is_never_taken_over_an_edit_made_in_dmw_it_lacks(
    last_imported: str | None, stored: str, *, lost: bool
) -> None:
    old = PINS.modules[0].model_copy(update={"item_sha256": last_imported})
    new = old.model_copy(update={"commit": NEW, "item_sha256": STORED_BY_IMPORT})
    plan = PlannedImport(
        pins=UpstreamModules(modules=(new,)), changed=(ModuleSource(pin=new, text="new\n"),)
    )

    found = lost_local_edits(
        UpstreamModules(modules=(old,)), plan, {old.module: stored}, given=lambda _: THEIRS
    )

    assert found == ((old.module,) if lost else ())


@pytest.mark.parametrize(
    ("kept", "lost"),
    [
        (True, False),  # only what DMW owns changed (a header, a name): the import keeps it
        (False, True),  # the file part itself was edited: the new file drops it
    ],
)
def test_an_edit_beside_the_file_never_blocks_the_next_import(*, kept: bool, lost: bool) -> None:
    old = PINS.modules[0].model_copy(update={"item_sha256": BASE})
    new = old.model_copy(update={"commit": NEW, "item_sha256": STORED_BY_IMPORT})
    plan = PlannedImport(
        pins=UpstreamModules(modules=(new,)), changed=(ModuleSource(pin=new, text="new\n"),)
    )

    found = lost_local_edits(
        UpstreamModules(modules=(old,)),
        plan,
        {old.module: OURS},
        {old.module} if kept else (),
        given=lambda _: THEIRS,
    )

    assert found == ((old.module,) if lost else ())


FILE = "@prefix fo: <http://example.invalid/fo#> .\nfo:Monk a fo:Class .\n"
EDIT = "fo:Abbot a fo:Class .\n"


@pytest.mark.parametrize(
    ("new_file", "lost"),
    [
        (FILE + EDIT, False),  # the edit made in DMW went upstream: the import drops nothing
        (FILE + "fo:Prior a fo:Class .\n", True),  # the new file lacks it: taking it drops it
    ],
)
def test_a_module_named_with_a_number_and_edited_in_dmw_takes_a_file_that_holds_the_edit(
    new_file: str, *, lost: bool
) -> None:
    item_id = ItemId.generate()
    codec = item_file_codec()

    def module(turtle: str) -> OntologyModuleContent:
        return OntologyModuleContent(kind="ontology_module", name="Fictional 1.2.0", turtle=turtle)

    def stored_sha256(content: OntologyModuleContent) -> str:
        return hashlib.sha256(codec.serialise(item_id, content)).hexdigest()

    edited = module(FILE + EDIT)
    files = ImportedFiles(codec, {str(item_id): (item_id, edited)})
    old = UpstreamModule(
        module=str(item_id),
        repository=REPOSITORY,
        commit=OLD,
        path="fictional.ttl",
        sha256=_sha(FILE),
        item_sha256=stored_sha256(module(FILE)),
    )
    new = old.model_copy(
        update={
            "commit": NEW,
            "sha256": _sha(new_file),
            "item_sha256": files.item_sha256(old, new_file),
        }
    )
    plan = PlannedImport(
        pins=UpstreamModules(modules=(new,)), changed=(ModuleSource(pin=new, text=new_file),)
    )

    found = lost_local_edits(
        UpstreamModules(modules=(old,)),
        plan,
        {old.module: stored_sha256(edited)},
        given=files.given,
    )

    stored_by_import = files.imported(old.module, new_file)
    assert isinstance(stored_by_import, OntologyModuleContent)
    assert stored_by_import.name == "Fictional", "the import still drops the number"
    assert found == ((old.module,) if lost else ())


@pytest.mark.parametrize(
    ("repository", "rule"),
    [
        ("https://fictional-user:fictional-marker@example.invalid/a.git", "plain_repository"),
        ("https://example.invalid/a.git?token=fictional-marker", "plain_repository"),
        ("urn:fictional:fictional-marker", "plain_repository"),
        (REPOSITORY, None),
    ],
)
def test_a_pin_names_a_plain_address_and_never_a_credential(
    repository: str, rule: str | None
) -> None:
    """Credentials come from external connections: a pin that names one is refused when it
    is written, by its module, never by its address."""
    pins = UpstreamModules(modules=(_pin(1, repository, "src/core.ttl", "core\n", "core"),))

    if rule is None:
        require_admissible_pins(pins)
        return
    with pytest.raises(DmwError) as refused:
        require_admissible_pins(pins)
    assert (refused.value.code, (refused.value.details or {}).get("rule")) == (
        ErrorCode.DEFINITION_INVALID,
        rule,
    )
    assert "fictional-marker" not in str(refused.value)


def test_one_module_follows_one_pin() -> None:
    """Two pins for one module would let the edit guard read one and the import take the
    other: they are refused when written, and an import or a check of them refuses too."""
    pin = _pin(1, REPOSITORY, "src/core.ttl", "core\n", "core")
    twice = UpstreamModules(modules=(pin, pin.model_copy(update={"path": "src/other.ttl"})))

    with pytest.raises(DmwError) as written:
        require_admissible_pins(twice)
    with pytest.raises(DmwError) as read:
        require_one_pin_per_module(twice)

    assert (written.value.details or {}).get("rule") == "one_pin_per_module"
    assert (read.value.details or {}).get("rule") == "one_pin_per_module"
