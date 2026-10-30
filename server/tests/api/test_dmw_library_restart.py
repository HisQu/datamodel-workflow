"""Spec: every start loads the shipped DMW library (ADR-0037 D1), and over its own installed
state that load changes nothing: it proposes no change set, so none waits refused, and the
library is published again. MongoDB; the shipped library and a fictional administrator."""

from __future__ import annotations

import pytest

from tests.api.shipped_library import SHIPPED_LIBRARY_GROUP, ShippedLibraryStarts


@pytest.mark.mongo_integration
@pytest.mark.library_install
@pytest.mark.xdist_group(SHIPPED_LIBRARY_GROUP)
def test_a_restart_reloads_the_library_over_its_own_state_without_a_change_set(
    shipped_library_starts: ShippedLibraryStarts,
) -> None:
    # Its RDF items are compared as written and stored canonically; the server finds that
    # they change nothing (content.md, As built: a proposal that changes nothing).
    first, second = shipped_library_starts.first, shipped_library_starts.second
    assert second.library == first.library
    assert second.open_change_sets == []
    assert second.merged_change_sets == first.merged_change_sets
