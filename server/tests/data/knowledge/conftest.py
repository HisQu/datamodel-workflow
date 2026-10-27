"""Shared fixtures of the knowledge-data tests: a Graph Store stand-in without a token. A test
module that needs a token defines its own `stand_in`."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.data.knowledge.graph_store_stand_in import GraphStoreStandIn
from tests.support import unused_local_port

if TYPE_CHECKING:
    from collections.abc import Iterator


@pytest.fixture
def stand_in() -> Iterator[GraphStoreStandIn]:
    with GraphStoreStandIn(unused_local_port(), token=None) as running:
        yield running
