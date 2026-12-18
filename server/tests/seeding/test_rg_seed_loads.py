"""The RG seed loads as `just seed-rg` loads it (#286): on a fresh installation of the DMW
library this release ships, its history, its items and its library pin, so drift between the
RG seed, the library and the loader fails the gate instead of the next rehearsal. The corpus
is RG's two worked vitae in place of RG_data, and the saved runs are left out; nothing else is
changed. Fictional people only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.entry_point import build_application
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from dmw.seeding.api_client import DMW_LIBRARY_NAME
from tests.api.library_extraction import LIBRARY
from tests.content.mongo_support import SETUP_TOKEN, mongo_test_settings, release_test_database
from tests.e2e.sandbox_cast import ADA
from tests.e2e.sandbox_seed import first_administrator
from tests.seed.rg_worked_examples import WORKED_EXAMPLES, worked_example
from tests.seed.test_rg_seed import SEED_DIRECTORY
from tests.seeding.in_process import TestClientTransport

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.seeding import ProcessSeed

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


def test_the_rg_seed_loads_on_the_shipped_library(tmp_path: Path) -> None:
    """Its items pin the library as the library seed loads it now, although its history pinned
    older library states: the load ends with every layer merged and the project pinning the
    library's latest version."""
    settings = mongo_test_settings(tmp_path)
    server = settings.server.model_copy(update={"dmw_library_seed_directory": LIBRARY})
    application = build_application(settings.model_copy(update={"server": server}))
    try:
        with TestClient(application) as client:
            api = DmwApiClient(TestClientTransport(client))
            ada = first_administrator(api, ADA, SETUP_TOKEN)
            user = api.log_in(ada.person.email, ada.password)
            seed = read_process_seed(SEED_DIRECTORY, without_saved_runs=True)

            report = seed_processes(
                api, worked_examples_corpus(seed), project_name=PROJECT, user=user
            )

            assert report.history
            assert all(layer.merged_change_set_ids for layer in report.layers)
            library = api.library_named(DMW_LIBRARY_NAME)
            latest = api.project_content(library.id).latest_version
            assert report.library_pins == (f"{DMW_LIBRARY_NAME} at {latest}",)
    finally:
        release_test_database(settings)
