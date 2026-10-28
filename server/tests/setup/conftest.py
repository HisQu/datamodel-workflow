"""`scripts/` on the import path, and the `mongo` fixture: scripts/local_mongo.py loaded
afresh, as each `just` run loads it."""

from __future__ import annotations

import importlib
import sys
from typing import TYPE_CHECKING

import pytest

from tests.setup.mongo_support import SCRIPTS

if TYPE_CHECKING:
    from types import ModuleType

# As when the justfile runs a script: its sibling modules import from scripts/, whichever test
# of this folder loads it first.
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


@pytest.fixture
def mongo(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    for name in ("local_mongo", "local_settings"):
        sys.modules.pop(name, None)
    return importlib.import_module("local_mongo")
