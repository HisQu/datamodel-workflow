"""What a person's line names of an upstream repository (3 Dec, Daniel's and Johannes's
session): every usual repository form reads as one repository, a link into it names its ref
too, and anything else is refused naming the part DMW could not read. Pure; fictional
repositories."""

from __future__ import annotations

import pytest

from dmw.content.term_alignment.version_references import VersionReference, version_reference
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

REPOSITORY = "https://github.com/Fictional/Ontology"
SHA = "b" * 40


@pytest.mark.parametrize(
    "text",
    [
        "https://github.com/Fictional/Ontology",
        "https://github.com/Fictional/Ontology.git",
        "https://github.com/Fictional/Ontology/",
        "http://github.com/Fictional/Ontology",
        "https://www.github.com/Fictional/Ontology",
        "github.com/Fictional/Ontology",
        "www.github.com/Fictional/Ontology.git",
        "git@github.com:Fictional/Ontology.git",
        "git@github.com:Fictional/Ontology",
        "ssh://git@github.com/Fictional/Ontology.git",
        "git://github.com/Fictional/Ontology.git",
    ],
)
def test_every_usual_form_of_a_github_repository_names_it(text: str) -> None:
    assert version_reference(text) == VersionReference(REPOSITORY, None)


@pytest.mark.parametrize(
    ("text", "ref"),
    [
        ("https://github.com/Fictional/Ontology/tree/offices-and-status", "offices-and-status"),
        ("github.com/Fictional/Ontology/tree/feature/offices/", "feature/offices"),
        ("https://github.com/Fictional/Ontology/tree/feature%2Foffices", "feature/offices"),
        ("https://github.com/Fictional/Ontology/tree/issues", "issues"),
        (f"https://github.com/Fictional/Ontology/commit/{SHA}", SHA),
        ("https://github.com/Fictional/Ontology/commits/main", "main"),
        ("https://github.com/Fictional/Ontology/releases/tag/v1.2.0", "v1.2.0"),
        ("https://github.com/Fictional/Ontology/archive/v1.2.0.zip", "v1.2.0"),
        ("https://github.com/Fictional/Ontology/archive/refs/tags/v1.2.0.tar.gz", "v1.2.0"),
        ("https://github.com/Fictional/Ontology/archive/refs/heads/main.zip", "main"),
        # As Johannes typed it on 3 Dec: one segment that is no GitHub page is the branch.
        ("github.com/Fictional/Ontology/offices-and-status", "offices-and-status"),
    ],
)
def test_a_link_into_a_github_repository_names_its_branch_tag_or_commit(
    text: str, ref: str
) -> None:
    assert version_reference(text) == VersionReference(REPOSITORY, ref)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", VersionReference(None, None)),
        ("v0.7.0", VersionReference(None, "v0.7.0")),
        ("feature/offices", VersionReference(None, "feature/offices")),
        ("git@github.com:Fictional/Ontology.git main", VersionReference(REPOSITORY, "main")),
        (
            "https://github.com/Fictional/Ontology/tree/old main",
            VersionReference(REPOSITORY, "main"),
        ),
        # Another host's address stays as written: its SSH and HTTPS forms are its own.
        (
            "git@git.example.org:team/ontology.git",
            VersionReference("ssh://git@git.example.org/team/ontology.git", None),
        ),
        (
            "ssh://git@git.example.org:2222/team/ontology.git",
            VersionReference("ssh://git@git.example.org:2222/team/ontology.git", None),
        ),
        (
            "https://www.example.invalid/team/ontology.git",
            VersionReference("https://www.example.invalid/team/ontology.git", None),
        ),
        (
            "https://git.example.org:8443/team/ontology/ v2",
            VersionReference("https://git.example.org:8443/team/ontology", "v2"),
        ),
    ],
)
def test_a_ref_alone_another_host_or_an_address_and_a_ref(
    text: str, expected: VersionReference
) -> None:
    assert version_reference(text) == expected


def test_a_long_branch_name_still_reads() -> None:
    # Only a refusal withholds a long word; a long branch name is read as written.
    branch = "offices-and-status-for-the-new-project"
    assert version_reference(branch) == VersionReference(None, branch)


@pytest.mark.parametrize(
    ("text", "unread"),
    [
        ("https://github.com/Fictional/Ontology/blob/main/core.ttl", "blob/main/core.ttl"),
        ("https://github.com/Fictional/Ontology/pulls", "pulls"),
        ("https://github.com/Fictional", "github.com/Fictional"),
        ("main:refs/heads/x", "main:refs/heads/x"),
        ("main https://github.com/Fictional/Ontology", "main"),
        (
            "https://github.com/Fictional/Ontology https://github.com/Fictional/Other",
            "github.com/Fictional/Other",
        ),
        ("a b c", "c"),
        # An address that carries a credential is refused without repeating it.
        ("https://git.example.org/team/ontology?token=x", "git.example.org/team/ontology"),
        ("https://someone:secret@github.com/Fictional/Ontology", "github.com/Fictional/Ontology"),
        (
            "x y https://someone:secret@github.com/Fictional/Ontology",
            "github.com/Fictional/Ontology",
        ),
        ("main https://someone:secret@git.example.org/o", "git.example.org/o"),
        ("git@github.com:Fictional/Ontology.git https://a:b@x.example/c", "x.example/c"),
        # Address-like text DMW can't show without its user part is withheld, never quoted.
        ("https://user:tok@", "…"),
        ("https://user:tok@[unclosed/o/n", "…"),
        ("user:tok@host", "…"),
        ("main user:tok@host", "main"),  # the second word is never quoted
        # A word that may be an access token is withheld, beside a link or alone.
        ("https://github.com/Fictional/Ontology ghp_" + "a1B2" * 9, "…"),
        ("github_pat_" + "A" * 22 + "_" + "b" * 59, "…"),
        ("glpat-Abcdefghij0123456789", "…"),
        ("a b " + "x" * 30, "…"),
        # Short refs and paths stay readable.
        ("https://github.com/Fictional/Ontology feature..x", "feature..x"),
        # SSH's fixed `git` user is no credential; any other user part is refused unquoted.
        ("deploy@git.example.org:team/ontology.git", "git.example.org/team/ontology.git"),
        ("ssh://deploy@github.com/Fictional/Ontology", "github.com/Fictional/Ontology"),
        # A commit link names a commit: a branch name there is no commit.
        ("https://github.com/Fictional/Ontology/commit/review-v2", "commit/review-v2"),
        # A page word alone could be the page or a branch: "/tree/issues" says which.
        ("https://github.com/Fictional/Ontology/issues", "issues"),
    ],
)
def test_what_cannot_be_read_is_refused_naming_the_part(text: str, unread: str) -> None:
    with pytest.raises(DmwError) as refused:
        version_reference(text)

    assert refused.value.code is ErrorCode.REPOSITORY_REFERENCE_UNREADABLE
    assert refused.value.details == {"unread": unread}
    # The message is logged too: it quotes what the cause quotes, never a user part.
    assert f"“{unread}”" in str(refused.value)
    assert "ghp_" not in str(refused.value)
    assert "github_pat_" not in str(refused.value)
    assert not {"tok", "secret", "deploy", "someone"} & set(
        str(refused.value).replace("@", " ").replace(":", " ").split()
    )
