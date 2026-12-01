"""A pin stored before admission refused credentials (the Sol re-checks of 22aa32874 and
4a7846cd9): every read that shows it, the item's REST body, the item value an agent reads
and the MCP module listing, shows its repository without them, and none fails. Pure;
fictional pins."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.api.mcp.tools.term_reads import ListOntologyModules, ListOntologyModulesInput
from dmw.api.routes.content.project_content.project_bodies import ItemVersionBody
from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import ProcessItemVersion
from dmw.content.public.reviews import UpstreamModules
from dmw.content.services.process.item_resolution import item_content_json
from dmw.content.term_alignment.upstream_modules import UPSTREAM_MODULES_SCHEMA
from dmw.kernel.refs import VersionRef
from tests.api.routes.content.test_ontology_listing_body import PINNED, VERSION, _module

if TYPE_CHECKING:
    from dmw.api.mcp.tool_framework import ToolContext

MARKER = "fictional-marker"
STORED = f"https://fictional-user:{MARKER}@example.invalid/harbour.git?t={MARKER}"
SHOWN = "https://example.invalid/harbour.git"
PIN = {
    "module": PINNED,
    "repository": STORED,
    "commit": "1" * 40,
    "path": "src/harbour.ttl",
    "sha256": "2" * 64,
}


def _artifact(pins: list[object]) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Upstream modules",
            "media_type": "application/json",
            "schema": UPSTREAM_MODULES_SCHEMA,
            "derived_from": [],
            "content": {"modules": pins},
        }
    )


@pytest.mark.parametrize(
    "pins",
    [
        [PIN],
        [PIN, {**PIN, "path": "src/other.ttl"}],  # stored ambiguous, before admission too
        [{**PIN, "commit": "not a commit"}],  # stored off its schema
    ],
)
def test_an_item_read_shows_a_stored_pin_without_its_credentials(pins: list[object]) -> None:
    version = ProcessItemVersion(
        reference=VersionRef.parse(f"{PINNED}@{'3' * 40}"), content=_artifact(pins)
    )

    body = ItemVersionBody.of(version, None).model_dump(mode="json")
    value = item_content_json(version)

    assert body["definition"]["content"]["modules"][0]["repository"] == SHOWN
    assert MARKER not in str(body)
    assert MARKER not in str(value), "an agent's input shows it as the API does"


@pytest.mark.asyncio
async def test_the_mcp_module_listing_shows_a_stored_pin_without_its_credentials() -> None:
    listing = SimpleNamespace(modules=(_module(PINNED, None),), modules_read=())

    async def terms(_version: object, **_options: object) -> object:
        return listing

    async def upstream_pins(_version: object) -> UpstreamModules:
        return UpstreamModules.model_validate({"modules": [PIN]})

    context = SimpleNamespace(
        loaded=SimpleNamespace(
            view=SimpleNamespace(bindings=SimpleNamespace(content_version=str(VERSION)))
        ),
        content=SimpleNamespace(
            ontology=SimpleNamespace(terms=terms),
            term_alignments=SimpleNamespace(upstream_pins=upstream_pins),
        ),
    )

    result = await ListOntologyModules().run(
        cast("ToolContext", context), ListOntologyModulesInput()
    )

    (module,) = result.output.model_dump(mode="json")["modules"]
    assert module["upstream"]["repository"] == SHOWN
    assert MARKER not in str(result.output.model_dump(mode="json"))
