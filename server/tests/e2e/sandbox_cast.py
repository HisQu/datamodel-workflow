"""The sandbox's fictional cast, one for the staged worlds and the sandbox tool's own seeds, and
the one maker of their passwords; standard library only, as the tool imports it on bare Python.
A held stack's people all get HELD_PASSWORD (Johannes, 15 Dec: "stop rotating passwords!",
"password can be demo"); walks, tests and rehearsals keep new ones. No server image holds
server/tests (server/Dockerfile), and only this file names the value (test_sandbox_cast.py)."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from typing import Final

HELD_VARIABLE: Final = "SANDBOX_HELD"  # "1" only in a held stack's seed (sandbox tool)
HELD_PASSWORD: Final = "demodemodemo"  # noqa: S105 - "demo" to the shipped minimum length, 12


@dataclass(frozen=True, slots=True)
class Person:
    """A fictional person a world can make."""

    email: str
    name: str


ADA: Final = Person("ada.curator@example.invalid", "Ada Curator")
"""The first administrator."""
KONRAD: Final = Person("konrad.quellenfeld@example.invalid", "Konrad Quellenfeld")
"""An approved historian."""
RITA: Final = Person("rita.lesefeld@example.invalid", "Rita Lesefeld")
BRUNO: Final = Person("bruno.beispiel@example.invalid", "Bruno Beispiel")
"""A project administrator, who may release under the shipped defaults (F17)."""
CLARA: Final = Person("clara.muster@example.invalid", "Clara Muster")
"""A reader of the project."""
THEO: Final = Person("theo.textkritik@example.invalid", "Theo Textkritik")
"""The reading round's third reader."""


def new_password(*, held: bool | None = None) -> str:
    """HELD_PASSWORD for a held stack's seed (`held`, else HELD_VARIABLE), otherwise a new one."""
    if held is None:
        held = os.environ.get(HELD_VARIABLE) == "1"
    return HELD_PASSWORD if held else f"Fictional-{secrets.token_hex(8)}-Walk!"
