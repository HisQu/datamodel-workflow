"""Adopting an upstream Agent Skills folder makes a skill whose references are Markdown
artifacts it bundles by item ID, with a pin for every file, so the import follows them; a
folder that can't be followed whole is refused, naming the cause (M6, built provisionally
2026-12-07). Pure; a fictional skill and repository."""

from __future__ import annotations

import hashlib
from itertools import count
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.definition_values import FloatingItemSelector
from dmw.content.process.skills import BundledArtifact
from dmw.content.term_alignment.upstream_imports import RequestedVersion
from dmw.content.term_alignment.upstream_modules import UpstreamModules
from dmw.content.term_alignment.upstream_skills import adopted_skill, adoption_key, skill_folder
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.term_alignment.upstream_skills import AdoptedSkill

REPOSITORY: Final = "https://github.com/fictional-group/fictional-skills"
COMMIT: Final = "a" * 40
SKILL: Final = "---\nname: fictional-extraction\ndescription: Extract an entry.\n---\n\n# X\n"
TERMS: Final = "# Terms\n\nUse the head's words.\n"
OFFICE: Final = "# Office\n"
FOLDER: Final = "skills/extraction/"
FILES: Final = {
    f"{FOLDER}SKILL.md": SKILL.encode(),
    f"{FOLDER}references/terms.md": TERMS.encode(),
    f"{FOLDER}references/cases/office.md": b"# Office\r\n",
}
OTHER_PIN: Final = {
    "module": "0192f0e2-0000-7000-8000-0000000000ff",
    "repository": REPOSITORY,
    "commit": "b" * 40,
    "path": "src/core.ttl",
    "sha256": "c" * 64,
    "ref": "main",
}


def _sha(item: str, content: AnyItemContent) -> str:
    return hashlib.sha256(f"{item}{content.kind}".encode()).hexdigest()


def _adopted(
    files: dict[str, bytes] = FILES, *, ref: str = "main", pins: tuple[dict[str, str], ...] = ()
) -> AdoptedSkill:
    numbers = count(1)
    return adopted_skill(
        UpstreamModules.model_validate({"modules": list(pins)}),
        version=RequestedVersion(repository=REPOSITORY, ref=ref),
        folder="skills/extraction",
        commit=COMMIT,
        files=files,
        new_item_id=lambda: f"0192f0e2-0000-7000-8000-{next(numbers):012d}",
        item_sha256=_sha,
    )


def test_a_skill_folder_becomes_a_skill_bundling_its_references_with_a_pin_for_each_file() -> None:
    adopted = _adopted()

    references = dict(adopted.references)
    bundled = {
        file.path: str(file.artifact.item)
        for file in adopted.skill.files
        if isinstance(file, BundledArtifact) and isinstance(file.artifact, FloatingItemSelector)
    }
    assert adopted.skill.name == "fictional-extraction"
    assert {path: references[item].content for path, item in bundled.items()} == {
        "references/cases/office.md": OFFICE,
        "references/terms.md": TERMS,
    }, "each reference is bundled by item ID under its own path, as LF text"
    items: dict[str, AnyItemContent] = {adopted.skill_id: adopted.skill, **references}
    pins = {pin.path: pin for pin in adopted.pins.modules}
    assert {path: pin.module for path, pin in pins.items()} == {
        "skills/extraction/SKILL.md": adopted.skill_id,
        **{f"skills/extraction/{path}": item for path, item in bundled.items()},
    }
    for pin in pins.values():
        expected = (COMMIT, "main", _sha(pin.module, items[pin.module]))
        assert (pin.commit, pin.ref, pin.item_sha256) == expected
    office = pins["skills/extraction/references/cases/office.md"]
    assert office.sha256 == hashlib.sha256(OFFICE.encode()).hexdigest(), "hashed as LF text"


def test_adopting_from_a_commit_follows_no_branch_and_keeps_the_other_pins() -> None:
    adopted = _adopted(ref=COMMIT, pins=(OTHER_PIN,))

    assert adopted.pins.modules[0].path == "src/core.ttl"
    assert {pin.ref for pin in adopted.pins.modules[1:]} == {None}


@pytest.mark.parametrize(
    ("files", "ref", "pins", "cause"),
    [
        ({f"{FOLDER}references/terms.md": b"x"}, "main", (), f"holds no {FOLDER}SKILL.md"),
        ({**FILES, f"{FOLDER}scripts/run.py": b"x"}, "main", (), "scripts/run.py"),
        ({**FILES, f"{FOLDER}references/logo.png": b"x"}, "main", (), "references/logo.png"),
        (FILES, "main", ({**OTHER_PIN, "path": f"{FOLDER}references/terms.md"},), "already"),
        (FILES, "dev", (OTHER_PIN,), "follow main"),
    ],
    ids=["no SKILL.md", "a script", "no Markdown", "pinned already", "another branch"],
)
def test_a_folder_that_cant_be_followed_whole_is_refused_naming_the_cause(
    files: dict[str, bytes], ref: str, pins: tuple[dict[str, str], ...], cause: str
) -> None:
    with pytest.raises(DmwError) as refused:
        _adopted(files, ref=ref, pins=pins)

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert cause in refused.value.message


def test_one_adoption_key_per_repository_folder_and_commit_however_the_address_is_written() -> None:
    plain = RequestedVersion(repository=REPOSITORY, ref="main")
    with_git = RequestedVersion(repository=f"{REPOSITORY}.git", ref="dev")

    assert adoption_key(plain, "skills/x", COMMIT) == adoption_key(with_git, "skills/x", COMMIT)
    assert adoption_key(plain, "skills/x", COMMIT) != adoption_key(plain, "skills/y", COMMIT)


@pytest.mark.parametrize("folder", ["skills/../secrets", "skills/a b", "skills\\x"])
def test_a_folder_is_a_plain_path(folder: str) -> None:
    with pytest.raises(DmwError):
        skill_folder(folder)
    assert skill_folder("/skills/extraction/") == "skills/extraction"
