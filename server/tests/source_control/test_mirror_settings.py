"""A mirror's remote holds no credentials (SC-23), and readers never see one (F24)."""

import pytest

from dmw.content.git_host.mirror import check_mirror_settings
from dmw.content.public.git_host import MirrorIn
from dmw.kernel.errors import DmwError

_WITH_CREDENTIALS = "https://fictional-user:fictional-secret@example.invalid/team/letters.git"


@pytest.mark.parametrize(
    ("remote", "allow_local", "rule", "hidden"),
    [
        (_WITH_CREDENTIALS, False, "no_credentials", "fictional-secret"),
        # Spec: such a remote never reaches `git`'s arguments or its credential helper's scope.
        *(
            (
                f"https://example.invalid/team/let{broken}ters.git",
                True,
                "no_control_characters",
                "example.invalid",
            )
            for broken in ("\0", "\r", "\n")
        ),
        # Spec: an address the parser can't read never reaches a parser that raises with it,
        # so no text of it reaches a log or a traceback.
        (
            "https://fictional-user:fictional-secret@example.invalid:notaport/a.git",
            False,
            "readable_address",
            "fictional-secret",
        ),
        (
            "https://[fictional-secret@example.invalid/a.git",
            False,
            "readable_address",
            "fictional-secret",
        ),
        ("https://example.invalid/team/letters.git", False, None, None),
    ],
)
def test_a_remote_with_a_user_or_password_is_refused(
    remote: str, *, allow_local: bool, rule: str | None, hidden: str | None
) -> None:
    settings = MirrorIn(remote, ("main",), None)
    if rule is None:
        check_mirror_settings(settings, allow_local=allow_local)
        return
    with pytest.raises(DmwError) as refused:
        check_mirror_settings(settings, allow_local=allow_local)
    assert refused.value.details == {"field": "remote", "rule": rule}
    assert hidden is not None
    assert hidden not in f"{refused.value} {refused.value.details}"
