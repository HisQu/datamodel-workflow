"""`GET /api/content/process-terms` (V23, AR-07): anyone signed in reads the DMW process
ontology's words for its terms; nobody else does. Fictional people only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api import application
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import _project_with_reader

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration

_BINDING = "https://w3id.org/hisqu/dmw/process#Binding"


def test_a_signed_in_reader_reads_the_term_words(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            assert client.get("/api/content/process-terms").status_code == 401
            _, _, _, reader = _project_with_reader(client)
            response = client.get("/api/content/process-terms", headers=reader)
            assert response.status_code == 200, response.text
            body = response.json()
            binding = next(term for term in body["terms"] if term["iri"] == _BINDING)
            assert {"text": "input source", "language": "en"} in binding["labels"]
            assert body["step_kinds"]["human"].endswith("#HumanStepDefinition")
            # What each kind implies on the two step axes (WD-1+3), as module B's table says it.
            assert body["step_kind_axes"]["human"] == {"needs_person": True, "uses_llm": False}
            assert body["step_kind_axes"]["agent"] == {"needs_person": None, "uses_llm": True}
    finally:
        release_test_database(settings)
