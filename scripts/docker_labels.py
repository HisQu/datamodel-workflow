"""The labels on every Docker resource DMW's scripts and tests create.

Each creator names itself as the resource's `dmw.owner`. A gate run exports its own labels once,
in DMW_TEST_DOCKER_LABELS, to everything it runs, and they take the place of the creator's: what
a test makes through product code then carries them too, so the gate's cleanup finds it by the
run and the fleet's container watch by `fleet.job` (F61). Outside a gate run the variable is unset
and the creator's owner label stands alone. Standard library only.
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

ENVIRONMENT_VARIABLE: Final = "DMW_TEST_DOCKER_LABELS"
"""Space-separated KEY=VALUE pairs; `exported` writes it, `owned` reads it. DMW_TEST_, since the
server refuses any other DMW_ variable that names no setting (dmw.kernel.config.loader)."""


def owned(owner: str) -> dict[str, str]:
    """The labels for a resource `owner` creates: its owner, or the exporting gate run's."""
    exported_labels = os.environ.get(ENVIRONMENT_VARIABLE, "").split()
    return {"dmw.owner": owner, **dict(label.split("=", 1) for label in exported_labels)}


def label_arguments(labels: Mapping[str, str]) -> list[str]:
    return [argument for key, value in labels.items() for argument in ("--label", f"{key}={value}")]


@contextmanager
def exported(labels: Mapping[str, str]) -> Iterator[None]:
    """Every process started inside inherits `labels` for what it creates; the earlier value is
    back afterwards."""
    earlier = os.environ.get(ENVIRONMENT_VARIABLE)
    os.environ[ENVIRONMENT_VARIABLE] = " ".join(f"{key}={value}" for key, value in labels.items())
    try:
        yield
    finally:
        if earlier is None:
            del os.environ[ENVIRONMENT_VARIABLE]
        else:
            os.environ[ENVIRONMENT_VARIABLE] = earlier
