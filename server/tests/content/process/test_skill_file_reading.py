"""An upstream `SKILL.md` gives a skill its name, description and instructions, as
`render_skill` writes them (M6, built provisionally 2026-12-07). Pure; fictional skills."""

from __future__ import annotations

import pytest

from dmw.content.process.skill_rendering import SKILL_FILE_NAME, read_skill_file, render_skill
from dmw.content.process.skills import SkillContent
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

BODY = "# Fictional intake\n\nAsk for the competency question first.\n"


def test_a_rendered_skill_reads_back_as_it_was() -> None:
    skill = SkillContent(
        kind="skill",
        name="fictional-intake",
        description='Take a modelling task: the "question" first.',
        files=(),
        body=BODY,
    )
    reference = VersionRef.parse(
        "0192f0e1-0000-7000-8000-000000000001@0123456789abcdef0123456789abcdef01234567"
    )
    rendered = render_skill(reference, skill, {}, ())

    read = read_skill_file(rendered.files[SKILL_FILE_NAME].decode())

    assert (read.name, read.description, read.body) == (skill.name, skill.description, BODY)


@pytest.mark.parametrize(
    "description_lines",
    [
        ["description: Take a modelling task. # a comment"],
        ["description: 'Take a modelling task.'"],
        ['description: "Take a modelling task." # what it is for'],
        ["description: 'Take a modelling task.' # what it is for"],
        ["description: >", "  Take a modelling", "  task."],
        ["description:", "  Take a modelling", "  task."],
    ],
)
def test_a_description_reads_as_one_line_and_other_keys_stay_out(
    description_lines: list[str],
) -> None:
    text = "\n".join(
        [
            "---",
            "name: fictional-intake",
            "license: Fictional",
            "metadata:",
            "  owner: someone",
            *description_lines,
            "allowed-tools: Read",
            "---",
            "",
            BODY,
        ]
    )

    read = read_skill_file(text)

    assert (read.name, read.description, read.body) == (
        "fictional-intake",
        "Take a modelling task.",
        BODY,
    )


@pytest.mark.parametrize(
    "text",
    [
        BODY,
        "---\nname: fictional-intake\n---\n\n" + BODY,
        '---\nname: fictional-intake\ndescription: "unclosed\n---\n\n' + BODY,
        "---\nname: fictional-intake\nnot a key\n---\n\n" + BODY,
    ],
    ids=["no frontmatter", "no description", "broken quote", "no key"],
)
def test_a_file_that_gives_no_name_or_description_is_refused(text: str) -> None:
    with pytest.raises(DmwError) as refused:
        read_skill_file(text)

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details == {"rule": "skill_file"}
