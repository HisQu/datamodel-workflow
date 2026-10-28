"""Spec: V14: the release's HTML documentation is made by pyLODE in a pinned tool step, from
the module as the release holds it. pyLODE picks any one of a term's labels, so the page is
made from a copy that keeps the English text wherever a term has it in several languages, as
the site's first pages were (HisQu/hisqu.github.io pull request #23); the module itself is
never changed, and only an ontology module is accepted. A stand-in records what pyLODE was
given; the real pyLODE runs in the tool's own environment. Fictional ontology only."""

from __future__ import annotations

import sys
import types
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDFS

if TYPE_CHECKING:
    from collections.abc import Iterator

TOOL: Final = (
    Path(__file__).resolve().parents[2]
    / "seed/library/items/tools/render-ontology-documentation.py"
)
MODULE: Final = """@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
<https://example.invalid/fictional#Monk> a owl:Class ;
    rdfs:label "Monk"@en , "Mönch"@de ;
    rdfs:comment "Nur auf Deutsch."@de .
"""
MONK: Final = URIRef("https://example.invalid/fictional#Monk")


@pytest.fixture
def tool(tmp_path: Path) -> Iterator[tuple[types.ModuleType, dict[str, object]]]:
    """The tool's module, with stand-ins for the connector's SDK and for pyLODE."""
    seen: dict[str, object] = {}

    class OntPub:
        def __init__(self, ontology: str, *, sort_subjects: bool) -> None:
            seen["turtle"], seen["sorted"] = ontology, sort_subjects

        def make_html(self) -> str:
            return "<html>\r\n<title>Fictional</title></html>"

    sdk = types.ModuleType("dmw_tool_sdk")
    sdk.read_request = lambda: seen["request"]  # type: ignore[attr-defined]
    sdk.output_folder = lambda name: tmp_path / name  # type: ignore[attr-defined]
    sdk.file_reference = lambda path: {"file": path.relative_to(tmp_path).as_posix()}  # type: ignore[attr-defined]
    sdk.write_result = lambda outputs: seen.setdefault("result", outputs)  # type: ignore[attr-defined]
    pylode = types.ModuleType("pylode")
    pylode.OntPub = OntPub  # type: ignore[attr-defined]
    sys.modules["dmw_tool_sdk"], sys.modules["pylode"] = sdk, pylode
    (tmp_path / "page").mkdir()
    # Compiled from its source, so no bytecode lands beside the seed's items.
    module = types.ModuleType("render_ontology_documentation")
    exec(compile(TOOL.read_bytes(), str(TOOL), "exec"), module.__dict__)  # noqa: S102 - the reviewed tool
    try:
        yield module, seen
    finally:
        del sys.modules["dmw_tool_sdk"], sys.modules["pylode"]


def _request(content: dict[str, str]) -> dict[str, object]:
    return {
        "inputs": {"module": {"ref": "fictional@1", "kind": content["kind"], "content": content}}
    }


def test_the_page_is_made_in_english_where_a_term_has_english(
    tool: tuple[types.ModuleType, dict[str, object]], tmp_path: Path
) -> None:
    module, seen = tool
    seen["request"] = _request({"kind": "ontology_module", "name": "Fictional", "turtle": MODULE})

    module.main()

    given = Graph().parse(data=str(seen["turtle"]), format="turtle")
    assert set(given.objects(MONK, RDFS.label)) == {Literal("Monk", lang="en")}
    assert set(given.objects(MONK, RDFS.comment)) == {Literal("Nur auf Deutsch.", lang="de")}
    assert seen["sorted"] is True
    assert seen["result"] == {
        "page": {"title": "Fictional: documentation", "page": {"file": "page/documentation.html"}}
    }
    assert (tmp_path / "page" / "documentation.html").read_bytes() == (
        b"<html>\n<title>Fictional</title></html>"
    )


def test_only_an_ontology_module_is_documented(
    tool: tuple[types.ModuleType, dict[str, object]],
) -> None:
    module, seen = tool
    seen["request"] = _request({"kind": "shapes", "name": "Shapes", "turtle": MODULE})

    with pytest.raises(SystemExit, match="must be an ontology module"):
        module.main()
