"""A tool's item body (GET /content/items/{reference}): a Python tool says which environment
its code's PEP 723 block pins, read from the code by the server's own parser, so the web app
needs no second one. Fictional tools only."""

from __future__ import annotations

from dmw.api.routes.content.project_content.project_bodies import ItemVersionBody
from dmw.content.process.tools import parse_tool
from dmw.content.public.project import ProcessItemVersion
from dmw.kernel.refs import GitObjectId, VersionRef
from tests.content.process.test_ingestion_items import PYTHON_TOOL
from tests.content.process.test_process_item_formats import TOOL_FILE


def _body(tool_file: str) -> dict[str, object]:
    stored = parse_tool(tool_file.encode())
    version = ProcessItemVersion(
        reference=VersionRef(item_id=stored.item_id, version=GitObjectId(f"{1:040x}")),
        content=stored.content,
    )
    return ItemVersionBody.of(version, None).model_dump(mode="json")


def test_a_python_tool_body_names_the_packages_its_code_pins() -> None:
    assert _body(PYTHON_TOOL).get("environment") == {
        "requires_python": "==3.13.*",
        "dependencies": ["dmw-fictional-converter==1.0.0", "pdfplumber==0.11.10"],
        "exclude_newer": "2026-10-01T00:00:00Z",
    }


def test_a_node_tool_body_has_no_python_environment() -> None:
    body = _body(TOOL_FILE)
    assert "environment" in body, "the field is part of every item body"
    assert body["environment"] is None
