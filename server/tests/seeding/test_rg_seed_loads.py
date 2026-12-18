"""The RG seed loads as `just seed-rg` loads it (#286): on the installation of the DMW library
this release ships, its history, its items and its library pin, so drift between the RG seed,
the library and the loader fails the gate instead of the next rehearsal. The corpus is RG's two
worked vitae in place of RG_data, and the saved runs are left out; nothing else is changed. It
loads into a project of its own on the session's one install of the shipped library
(`shipped_library.py`), which it leaves unchanged. Fictional people only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from dmw.seeding.api_client import DMW_LIBRARY_NAME
from tests.api.shipped_library import SHIPPED_LIBRARY_GROUP
from tests.content.versioning.test_change_set_routes import ADMINISTRATOR_EMAIL, PASSWORD
from tests.seed.rg_worked_examples import WORKED_EXAMPLES, worked_example
from tests.seed.test_rg_seed import SEED_DIRECTORY
from tests.seeding.in_process import TestClientTransport

if TYPE_CHECKING:
    from dmw.seeding import ProcessSeed
    from tests.api.shipped_library import ShippedLibraryWorld

pytestmark = pytest.mark.mongo_integration

PROJECT: Final = "RG"
KEYS: Final = {
    "rg-iii-01482-johannes-zadelman": "10301482",
    "rg-vi-02029-henricus-sculteti": "10602029",
}
"""Each worked example's RG key."""


def worked_examples_corpus(seed: ProcessSeed) -> ProcessSeed:
    """The RG seed with the two worked vitae as its whole corpus, under their RG keys, and no
    RG_data source: what a load needs without RG_data."""
    assert seed.corpus is not None
    records = "".join(
        compact_json_text(
            {"key": KEYS[name], "text": "\n".join(worked_example(name).texts), "metadata": {}}
        )
        + "\n"
        for name in WORKED_EXAMPLES
    )
    corpus = replace(seed.corpus, source=None, documents_json_lines=records.encode())
    return replace(seed, corpus=corpus, recorded_documents=())


@pytest.mark.library_install
@pytest.mark.xdist_group(SHIPPED_LIBRARY_GROUP)
def test_the_rg_seed_loads_on_the_shipped_library(
    shipped_library_world: ShippedLibraryWorld,
) -> None:
    """Its items pin the library as the library seed loads it now, although its history pinned
    older library states: the load ends with every layer merged and the project pinning the
    library's latest version."""
    api = DmwApiClient(TestClientTransport(shipped_library_world.client))
    user = api.log_in(ADMINISTRATOR_EMAIL, PASSWORD)
    seed = read_process_seed(SEED_DIRECTORY, without_saved_runs=True)

    report = seed_processes(api, worked_examples_corpus(seed), project_name=PROJECT, user=user)

    assert report.history
    assert all(layer.merged_change_set_ids for layer in report.layers)
    library = api.library_named(DMW_LIBRARY_NAME)
    latest = api.project_content(library.id).latest_version
    assert report.library_pins == (f"{DMW_LIBRARY_NAME} at {latest}",)
