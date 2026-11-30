"""How DMW compares and shows a Git remote's address (design: Daniel's ontology loop; the
Sol re-check of 89f69b369): one repository however its address is written, by the host's
own rules, and never a credential, query or fragment in text. Pure; fictional addresses."""

from __future__ import annotations

import pytest

from dmw.content.git_host.remote_addresses import UNREADABLE, remote_identity, shown_remote

MARKER = "fictional-marker"


@pytest.mark.parametrize(
    ("address", "shown"),
    [
        (
            f"https://fictional-user:{MARKER}@example.invalid/Team/Letters.git?t={MARKER}#x",
            "example.invalid/Team/Letters.git",
        ),
        ("https://Example.invalid:8443/a.git", "example.invalid:8443/a.git"),
        (f"https://fictional-user:{MARKER}@example.invalid:notaport/a.git", UNREADABLE),
        (f"https://[{MARKER}@example.invalid/a.git", UNREADABLE),
    ],
)
def test_an_address_is_shown_by_host_and_path_only(address: str, shown: str) -> None:
    assert shown_remote(address) == shown


@pytest.mark.parametrize(
    ("left", "right", "same"),
    [
        (
            "https://github.com/Fictional/Ontology",
            "https://GitHub.com/fictional/ontology.git/",
            True,
        ),
        ("https://example.invalid/Team/Letters", "https://EXAMPLE.invalid/Team/Letters/", True),
        ("https://example.invalid/Team/Letters", "https://example.invalid/team/letters", False),
        ("https://example.invalid/team/letters", "https://example.invalid/team/letters.git", False),
        (
            "https://github.com/fictional/ontology",
            "https://github.com/fictional/ontology-fork",
            False,
        ),
    ],
)
def test_one_repository_by_its_host_s_own_rules(left: str, right: str, same: bool) -> None:  # noqa: FBT001
    assert (remote_identity(left) == remote_identity(right)) is same
