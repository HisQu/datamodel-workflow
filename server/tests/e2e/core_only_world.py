"""An installation with DMW's own project and no other, for `just sandbox walk` (IM-PROJECTS,
24 Nov: "open the DMW core as an administrator and see why nothing can start there").

    python -m tests.e2e.core_only_world --sandbox-stage

Stages, against the started app: Ada Curator as the first administrator, once the DMW library is
installed, and nothing else: DMW's own project is the only one she can open, so New step there
offers New project. No pages; a walk opens `/workflows`. Fictional people only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from tests.e2e.sandbox_cast import ADA
from tests.e2e.sandbox_seed import Seed, first_administrator, signed_in, staged_over_api

if TYPE_CHECKING:
    from dmw.seeding import DmwApiClient


def _stage(api: DmwApiClient, setup_token: str) -> Seed:
    ada = first_administrator(api, ADA, setup_token)
    signed_in(api, ada).wait_for_dmw_library()
    return Seed({"administrator": ada}, {})


if __name__ == "__main__":
    sys.exit(staged_over_api(_stage))
