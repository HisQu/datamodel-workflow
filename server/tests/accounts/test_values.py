"""A name an account or project may not have is refused by its rule and, where the rule is a bound,
the bound as a number (NFR-5, #345): a client words both in the reader's language."""

from __future__ import annotations

import pytest

from dmw.accounts.domain.values import DISPLAY_NAME_MAXIMUM_LENGTH, DisplayName
from dmw.kernel.errors import DmwError, ErrorCode


@pytest.mark.parametrize(
    ("typed", "broken"),
    [
        pytest.param("   ", {"rule": "required"}, id="blank"),
        pytest.param(
            "x" * (DISPLAY_NAME_MAXIMUM_LENGTH + 1),
            {"rule": "maximum_length", "limit": DISPLAY_NAME_MAXIMUM_LENGTH},
            id="too long",
        ),
    ],
)
def test_a_refused_name_states_its_rule_and_bound(typed: str, broken: dict[str, object]) -> None:
    with pytest.raises(DmwError) as refused:
        DisplayName.parse(typed)

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details == {"field": "display_name", **broken}
