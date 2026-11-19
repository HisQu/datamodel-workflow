# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a1838a-2fe3-73c9-9488-2fae1fe59cfb"
# name = "render_ontology_documentation"
# description = "Create an ontology module's documentation page, with English labels where available."
# runtime = "python"
# model_use = "none"
#
# [translations."de"]
# name = "render_ontology_documentation"
# description = "Erstellt die Dokumentationsseite eines Ontologiemoduls mit verfügbaren englischen Bezeichnungen."
# input_labels = {"module" = "Modul"}
# input_descriptions = {"module" = "Das Ontologiemodul in der Version, die veröffentlicht wird."}
# output_labels = {"page" = "Dokumentationsseite"}
# output_descriptions = {"page" = "Die Dokumentation des Moduls als eine Seite: Metadaten, Klassen, Eigenschaften und Individuen."}
#
# [inputs.module]
# label = "Module"
# accepts = ["item"]
# required = true
# description = "The ontology module at the version being released."
#
# [outputs.page]
# label = "Documentation page"
# kind = "html_page"
# description = "The module's documentation as one page: its metadata, classes, properties and individuals."
#
# [limits]
# timeout_seconds = 300
# memory_megabytes = 1024
# output_megabytes = 32
# ///
# /// script
# requires-python = "==3.13.*"
# dependencies = [
#   "pylode==3.6.0",
#   "annotated-doc==0.0.5",
#   "anyio==4.15.1",
#   "certifi==2026.10.18",
#   "click==8.5.0",
#   "colorama==0.4.6",
#   "dominate==2.9.1",
#   "h11==0.16.0",
#   "html5lib==1.1",
#   "html5rdf==1.2.1",
#   "httpcore==1.0.9",
#   "httpx==0.28.1",
#   "idna==3.20",
#   "kurra==3.0.5",
#   "lark==1.3.1",
#   "markdown==3.11.2",
#   "markdown-it-py==4.2.0",
#   "mdurl==0.1.2",
#   "owlrl==7.6.2",
#   "packaging==26.3",
#   "prettytable==3.18.0",
#   "pygments==2.21.0",
#   "pyparsing==3.3.3",
#   "pyshacl==0.40.1",
#   "rdflib==7.6.0",
#   "rich==15.0.0",
#   "rich-click==1.9.9",
#   "shacl-rules==0.1.5",
#   "shellingham==1.5.4",
#   "six==1.17.0",
#   "sparqlib==0.5.0",
#   "tqdm==4.70.1",
#   "typer==0.27.3",
#   "typing-extensions==4.16.0",
#   "wcwidth==0.9.2",
#   "webencodings==0.6.1",
# ]
#
# [tool.uv]
# exclude-newer = "2026-10-20T00:00:00Z"
# ///
"""Render an ontology module's documentation with pyLODE (BSD-3-Clause), pinned above with
everything it loads. pyLODE 3.6.0 imports a function kurra 3.1.0 removed, so kurra stays at
3.0.5, as in the pull request below.

The page is what a release publishes beside its Turtle file (V14). pyLODE has no language
choice and picks any one of a term's labels, so the page is made from a copy that keeps only
the English label or comment wherever a term has one in several languages; the module itself
is never changed. This is the logic of `scripts/dmw-vocabulary-docs.py` in HisQu/hisqu.github.io
pull request #23, which made the site's first pages by hand.

A run may write only its outputs and its temporary folder, and opens no socket. Two library
habits break that, and the tool works around each where it happens:
- pyLODE caches its background ontologies as a pickle inside its installed package, and
  handles only a missing folder there; the tool points it at a copy of those files in the
  run's temporary folder.
- dominate, which writes pyLODE's HTML, calls `asyncio.get_event_loop()` only to ask whether
  a loop runs; on Windows that makes a loop whose self-pipe binds a socket. The tool gives it
  `asyncio.get_running_loop`, which answers the same question and opens nothing.
"""

import asyncio
import shutil
import tempfile
from pathlib import Path

import dominate.dom_tag
import pylode.utils
from pylode import OntPub
from rdflib import Graph, Literal

from dmw_tool_sdk import file_reference, output_folder, read_request, write_result

DOCUMENTATION_LANGUAGE = "en"


def module_turtle(value: object) -> str:
    """The Turtle of the `item` input, which must be an ontology module."""
    content = value.get("content") if isinstance(value, dict) else None
    if not isinstance(content, dict) or content.get("kind") != "ontology_module":
        raise SystemExit("The module input must be an ontology module.")
    turtle = content.get("turtle")
    if not isinstance(turtle, str) or not turtle.strip():
        raise SystemExit("The ontology module holds no Turtle.")
    return turtle


def english_only(graph: Graph) -> Graph:
    for subject, predicate in set(graph.subject_predicates()):
        values = list(graph.objects(subject, predicate))
        languages = {value.language for value in values if isinstance(value, Literal)}
        if DOCUMENTATION_LANGUAGE not in languages:
            continue
        for value in values:
            if isinstance(value, Literal) and value.language not in (None, DOCUMENTATION_LANGUAGE):
                graph.remove((subject, predicate, value))
    return graph


def background_folder_in_temporary() -> None:
    """pyLODE's background ontologies, copied where this run may write their cache."""
    folder = Path(tempfile.mkdtemp(prefix="pylode-"))
    for source in Path(pylode.utils.RDF_FOLDER).glob("*.ttl"):
        shutil.copyfile(source, folder / source.name)
    pylode.utils.RDF_FOLDER = folder


def no_event_loop_for_dominate() -> None:
    """dominate asks whether an event loop runs; it treats `RuntimeError` as "none"."""
    dominate.dom_tag.get_event_loop = asyncio.get_running_loop


def main() -> None:
    request = read_request()
    background_folder_in_temporary()
    no_event_loop_for_dominate()
    graph = english_only(Graph().parse(data=module_turtle(request["inputs"]["module"]), format="turtle"))
    html = OntPub(graph.serialize(format="turtle"), sort_subjects=True).make_html()
    path = output_folder("page") / "documentation.html"
    path.write_bytes(html.replace("\r\n", "\n").encode("utf-8"))
    name = request["inputs"]["module"]["content"].get("name") or "Ontology module"
    write_result({"page": {"title": f"{name}: documentation"[:200], "page": file_reference(path)}})


if __name__ == "__main__":
    main()
