"""Spec: V14: the release's HTML documentation is made by pyLODE in a pinned tool step, from
the module as the release holds it. pyLODE picks any one of a term's labels, so the page is
made from a copy that keeps the English text wherever a term has it in several languages, as
the site's first pages were (HisQu/hisqu.github.io pull request #23); the module itself is
never changed, and only an ontology module is accepted. A stand-in records what pyLODE was
given; the real pyLODE runs in the tool's own environment.

Round B, 29 Oct: the run writes only its outputs and its temporary folder and opens no socket,
so the tool must keep pyLODE's cache and dominate's event-loop check inside that. One test
runs the tool under the connector's own launcher with those grants, beside stand-ins that do
what the two libraries do. Fictional ontology only."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import types
from importlib.resources import files
from pathlib import Path
from typing import Final

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDFS

from dmw.kernel.json_forms import compact_json_text
from dmw.threads.protocol.run_files import RunFile
from dmw.threads.tool_runs.request_document import REQUEST_FORMAT

TOOL: Final = (
    Path(__file__).resolve().parents[2]
    / "seed/library/items/tools/render-ontology-documentation.py"
)
TOOL_SDK: Final = Path(str(files("dmw.threads.tool_runs").joinpath("sdk", "dmw_tool_sdk.py")))
"""The Python SDK the server sends with every run."""
LAUNCHER: Final = (
    Path(__file__).resolve().parents[3] / "connector/tool-launchers/python/dmw_tool_launcher.py"
)
"""The connector's own launcher, which starts a Python tool inside its run's limits."""
MODULE: Final = """@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
<https://example.invalid/fictional#Monk> a owl:Class ;
    rdfs:label "Monk"@en , "Mönch"@de ;
    rdfs:comment "Nur auf Deutsch."@de .
"""
MONK: Final = URIRef("https://example.invalid/fictional#Monk")


@pytest.fixture
def tool(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[types.ModuleType, dict[str, object]]:
    """The tool's module, with stand-ins for the connector's SDK, pyLODE and dominate."""
    seen: dict[str, object] = {}
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))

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
    utils = types.ModuleType("pylode.utils")
    utils.RDF_FOLDER = tmp_path  # type: ignore[attr-defined]
    pylode.utils = utils  # type: ignore[attr-defined]
    dominate = types.ModuleType("dominate")
    dom_tag = types.ModuleType("dominate.dom_tag")
    dominate.dom_tag = dom_tag  # type: ignore[attr-defined]
    stand_ins = {
        "dmw_tool_sdk": sdk,
        "pylode": pylode,
        "pylode.utils": utils,
        "dominate": dominate,
        "dominate.dom_tag": dom_tag,
    }
    for name, stand_in in stand_ins.items():
        monkeypatch.setitem(sys.modules, name, stand_in)
    (tmp_path / "page").mkdir()
    # Compiled from its source, so no bytecode lands beside the seed's items.
    module = types.ModuleType("render_ontology_documentation")
    exec(compile(TOOL.read_bytes(), str(TOOL), "exec"), module.__dict__)  # noqa: S102 - the reviewed tool
    return module, seen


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


_PYLODE_STAND_IN: Final = """
from pathlib import Path

RDF_FOLDER = Path(__file__).parent / "rdf"


def load_background_onts():
    # As pyLODE 3.6.0 does: a cache written beside its own data files.
    (RDF_FOLDER / "refs.pickle").write_bytes(b"cache")
"""
_PYLODE_INIT: Final = """
import dominate.dom_tag
from pylode import utils


class OntPub:
    def __init__(self, ontology, sort_subjects):
        utils.load_background_onts()

    def make_html(self):
        dominate.dom_tag.ask()
        return "<html><title>Fictional</title></html>"
"""
_DOMINATE_STAND_IN: Final = """
from asyncio import get_event_loop


def ask():
    # As dominate 2.9.1 does: it only asks whether a loop runs, and treats RuntimeError as no.
    try:
        get_event_loop().is_running()
    except RuntimeError:
        pass
"""


def test_the_tool_writes_only_where_the_connectors_launcher_lets_a_run_write(
    tmp_path: Path,
) -> None:
    run = tmp_path / "run"
    for folder in ("out", "tmp", "pylode/rdf", "dominate"):
        (run / folder).mkdir(parents=True)
    (run / "pylode/rdf/owl.ttl").write_text("# a background ontology\n", encoding="utf-8")
    (run / "pylode/utils.py").write_text(_PYLODE_STAND_IN, encoding="utf-8")
    (run / "pylode/__init__.py").write_text(_PYLODE_INIT, encoding="utf-8")
    (run / "dominate/__init__.py").write_text("", encoding="utf-8")
    (run / "dominate/dom_tag.py").write_text(_DOMINATE_STAND_IN, encoding="utf-8")
    shutil.copy(TOOL, run / "tool.py")
    shutil.copy(TOOL_SDK, run / "dmw_tool_sdk.py")
    shutil.copy(LAUNCHER, run / "dmw_tool_launcher.py")
    module = {"kind": "ontology_module", "name": "Fictional", "turtle": MODULE}
    (run / "request.json").write_text(
        compact_json_text(
            {
                "format": REQUEST_FORMAT,
                "tool": {"name": "render_ontology_documentation", "ref": "fictional@1"},
                "parameters": {},
                "inputs": {
                    "module": {
                        "value": {
                            "ref": "fictional@1",
                            "kind": "ontology_module",
                            "content": module,
                        }
                    }
                },
                "model": None,
            }
        ),
        encoding="utf-8",
    )
    (run / "run.json").write_text(
        RunFile(
            format="dmw-run/1",
            run_folder=str(run),
            output_folder=str(run / "out"),
            temporary_folder=str(run / "tmp"),
            progress_file=str(run / "tmp" / "progress.json"),
            derived_data_folder=str(run / "tmp"),
            model_folder=str(run / "tmp"),
            workspace=None,
            workspace_files={},
            file_sets={},
        ).model_dump_json(),
        encoding="utf-8",
    )
    environment = {
        **({"SYSTEMROOT": os.environ["SYSTEMROOT"]} if "SYSTEMROOT" in os.environ else {}),
        "DMW_RUN_FOLDER": str(run),
        "DMW_MEMORY_LIMIT_MEGABYTES": "1024",
        "DMW_READ_PATHS": compact_json_text([str(run)]),
        "DMW_WRITE_PATHS": compact_json_text([str(run / "out"), str(run / "tmp")]),
        "TMP": str(run / "tmp"),
        "TEMP": str(run / "tmp"),
        "TMPDIR": str(run / "tmp"),
    }
    errors = run / "stderr.txt"
    with errors.open("w", encoding="utf-8") as stderr:
        # The connector keeps stdin open while the run lasts; closing it ends the run.
        process = subprocess.Popen(
            [sys.executable, "-I", "-B", "-X", "utf8", "dmw_tool_launcher.py", "tool.py"],
            cwd=run,
            env=environment,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=stderr,
        )
        returncode = process.wait(timeout=120)
        assert process.stdin is not None
        process.stdin.close()

    assert returncode == 0, errors.read_text(encoding="utf-8")[-1500:]
    assert (run / "out/page/documentation.html").is_file()
    assert not (run / "pylode/rdf/refs.pickle").exists()
