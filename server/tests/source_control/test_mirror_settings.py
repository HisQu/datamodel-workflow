"""A mirror's remote holds no credentials (SC-23), and readers never see one (F24)."""

import pytest

from dmw.content.git_host.mirror import check_mirror_settings
from dmw.content.public.git_host import MirrorIn
from dmw.kernel.errors import DmwError

_WITH_CREDENTIALS = "https://fictional-user:fictional-secret@example.invalid/team/letters.git"


def test_a_remote_with_a_user_or_password_is_refused() -> None:
    with pytest.raises(DmwError) as refused:
        check_mirror_settings(MirrorIn(_WITH_CREDENTIALS, ("main",), None), allow_local=False)
    assert refused.value.details == {"field": "remote", "rule": "no_credentials"}
    check_mirror_settings(
        MirrorIn("https://example.invalid/team/letters.git", ("main",), None), allow_local=False
    )


@pytest.mark.parametrize("broken", ["\0", "\r", "\n"])
def test_a_remote_with_a_line_break_or_nul_is_refused_unnamed(broken: str) -> None:
    # Spec: such a remote never reaches `git`'s arguments or its credential helper's scope.
    remote = f"https://example.invalid/team/let{broken}ters.git"
    with pytest.raises(DmwError) as refused:
        check_mirror_settings(MirrorIn(remote, ("main",), None), allow_local=True)
    assert refused.value.details == {"field": "remote", "rule": "no_control_characters"}
    assert "example.invalid" not in f"{refused.value} {refused.value.details}"


def test_a_stored_remote_is_shown_without_its_credentials() -> None:
    assert MirrorIn(_WITH_CREDENTIALS, ("main",), None).public_remote == (
        "https://example.invalid/team/letters.git"
    )
    assert MirrorIn("https://example.invalid:8443/a.git", ("main",), None).public_remote == (
        "https://example.invalid:8443/a.git"
    )


@pytest.mark.parametrize(
    "unreadable",
    [
        "https://fictional-user:fictional-secret@example.invalid:notaport/a.git",
        "https://[fictional-secret@example.invalid/a.git",
    ],
)
def test_a_remote_no_url_parser_reads_is_refused_unnamed(unreadable: str) -> None:
    # Spec: an address the parser can't read never reaches a parser that raises with it,
    # so no text of it reaches a log or a traceback.
    with pytest.raises(DmwError) as refused:
        check_mirror_settings(MirrorIn(unreadable, ("main",), None), allow_local=False)
    assert refused.value.details == {"field": "remote", "rule": "readable_address"}
    assert "fictional-secret" not in f"{refused.value} {refused.value.details}"
