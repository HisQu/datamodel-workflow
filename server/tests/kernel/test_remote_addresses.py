"""How DMW reads, shows, admits and compares a Git remote's address (design: Daniel's
ontology loop; the Sol rounds on 89f69b369 and 22aa32874). One rule for module A's GitHub
locator, module B's pins and its corpus seeds: one repository however its address is
written, by the host's own rules; never a credential, query or fragment in text. Pure;
fictional addresses."""

from __future__ import annotations

import pytest

from dmw.kernel.remote_addresses import (
    UNREADABLE,
    file_at_commit,
    github_repository,
    plain_remote,
    public_remote,
    remote_identity,
    shown_remote,
)

MARKER = "fictional-marker"


@pytest.mark.parametrize(
    ("address", "shown"),
    [
        (
            f"https://fictional-user:{MARKER}@example.invalid/Team/Letters.git?t={MARKER}#x",
            "example.invalid/Team/Letters.git",
        ),
        ("https://Example.invalid:8443/a.git", "example.invalid:8443/a.git"),
        ("https://[2001:db8::1]:8443/a.git", "[2001:db8::1]:8443/a.git"),
        (f"https://fictional-user:{MARKER}@example.invalid:notaport/a.git", UNREADABLE),
        (f"https://[{MARKER}@example.invalid/a.git", UNREADABLE),
        (f"urn:fictional:{MARKER}", UNREADABLE),
        (f"mailto:fictional-user:{MARKER}@example.invalid", UNREADABLE),
    ],
)
def test_an_address_is_shown_by_host_and_path_only(address: str, shown: str) -> None:
    assert shown_remote(address) == shown
    assert MARKER not in shown_remote(address)


@pytest.mark.parametrize(
    ("address", "public"),
    [
        (
            f"HTTPS://fictional-user:{MARKER}@Example.invalid/Team/Letters.git?t={MARKER}#x",
            "https://example.invalid/Team/Letters.git",
        ),
        ("https://[2001:db8::1]:8443/a.git", "https://[2001:db8::1]:8443/a.git"),
        (f"https://fictional-user:{MARKER}@example.invalid:notaport/a.git", UNREADABLE),
        (f"urn:fictional:{MARKER}", UNREADABLE),
    ],
)
def test_a_reader_follows_an_address_without_its_credentials(address: str, public: str) -> None:
    """What a pin stored before admission refused credentials shows its readers: an address
    they can open, never a user, password, query or fragment."""
    assert public_remote(address) == public


@pytest.mark.parametrize(
    ("address", "plain"),
    [
        ("https://github.com/Fictional/Ontology", True),
        ("file:///home/fictional/upstream.git", True),
        ("https://fictional-user@example.invalid/a.git", False),
        ("https://example.invalid/a.git?token=x", False),
        ("https://example.invalid/a.git#main", False),
        ("https://example.invalid:notaport/a.git", False),
        ("urn:fictional:ontology", False),
        ("https://", False),
    ],
)
def test_a_pinned_repository_is_a_plain_address(address: str, *, plain: bool) -> None:
    assert plain_remote(address) is plain


@pytest.mark.parametrize(
    ("left", "right", "same"),
    [
        (
            "https://github.com/Fictional/Ontology",
            "https://GitHub.com/fictional/ontology.git/",
            True,
        ),
        (
            "https://github.com/fictional/ontology",
            "https://github.com/fictional/ontology-fork",
            False,
        ),
        (
            "https://github.com/fictional/ontology",
            "https://github.com/fictional/ontology.GIT",
            False,
        ),
        ("https://example.invalid/Team/Letters", "https://EXAMPLE.invalid/Team/Letters/", True),
        ("https://example.invalid/Team/Letters", "https://example.invalid/team/letters", False),
        ("https://example.invalid/team/letters", "https://example.invalid/team/letters.git", False),
        ("https://[2001:db8::1]:8443/a", "https://[2001:db8::1:8443]/a", False),
        ("https://example.invalid/a?project=1", "https://example.invalid/a?project=2", False),
    ],
)
def test_one_repository_by_its_host_s_own_rules(left: str, right: str, *, same: bool) -> None:
    assert (remote_identity(left) == remote_identity(right)) is same


@pytest.mark.parametrize(
    ("path", "repository"),
    [
        ("/Fictional/Ontology", ("Fictional", "Ontology")),
        ("/Fictional/Ontology.git/", ("Fictional", "Ontology")),
        ("/Fictional/Ontology.GIT", ("Fictional", "Ontology.GIT")),
        ("/Fictional", None),
        ("/Fictional/Ontology/tree/main", None),
    ],
)
def test_github_names_a_repository_by_owner_and_name(
    path: str, repository: tuple[str, str] | None
) -> None:
    """One rule for module A's locator and module B's identity: `.git` is dropped as Git
    writes it, lowercase; anything but two segments names no repository."""
    assert github_repository(path) == repository


# Johannes, 16 Dec 20:42, on an imported item's page: "Yes pls solve it so that the original file
# is viewable by the link but the dmw functionality under the hood works as expected".
@pytest.mark.parametrize(
    ("address", "expected"),
    [
        (
            "https://github.com/Fictional-Team/Ontology.git",
            "https://github.com/Fictional-Team/Ontology/blob/0123abc/src/core%20module.ttl",
        ),
        (
            "ssh://git@github.com/Fictional-Team/Ontology",
            "https://github.com/Fictional-Team/Ontology/blob/0123abc/src/core%20module.ttl",
        ),
        ("https://gitlab.example.invalid/team/ontology.git", None),  # a host DMW doesn't know
        ("https://github.com/only-an-owner", None),
        ("not an address", None),
    ],
)
def test_a_pinned_files_link_opens_it_at_its_commit(address: str, expected: str | None) -> None:
    assert file_at_commit(address, "0123abc", "/src/core module.ttl") == expected
