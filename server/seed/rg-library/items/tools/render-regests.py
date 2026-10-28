# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a17e05-1359-74dd-8b90-55c3032147a8"
# name = "render_regests"
# description = "Render the accepted instance data with the ontology's labels as one HTML page in DMW's design, by HisQu's regest viewer, staged from the project's hosted source and pinned by SHA-256."
# runtime = "python"
# model_use = "none"
#
# [inputs.instance_data]
# accepts = ["text"]
# required = true
# description = "The accepted instance data, as canonical N-Triples."
#
# [inputs.terms]
# accepts = ["term_cards"]
# required = true
# description = "The model version's terms: the viewer reads their labels and definitions, and each becomes a link to its term on the Data model page."
#
# [inputs.viewer]
# accepts = ["source_version"]
# required = true
# description = "HisQu/Ontology-Development at the pinned commit, the project's hosted source, staged for the run: the viewer's one file."
#
# [outputs.page]
# kind = "html_page"
# description = "The viewer's page; its term links ask the app that frames it to open the term."
#
# [limits]
# timeout_seconds = 120
# memory_megabytes = 1024
# output_megabytes = 12
# ///
# /// script
# requires-python = "==3.12.*"
# dependencies = ["rdflib==7.6.0"]
# [tool.uv]
# exclude-newer = "2026-10-20T00:00:00Z"
# ///

"""Daniel's regest viewer (HisQu/Ontology-Development, src/viewer/regest_viewer.py), pinned,
not copied: the tool runs exactly the bytes whose SHA-256 it pins, staged by the connector
from the project's hosted source at the pinned commit (content.md D-18), and changes
nothing upstream. No clone in a workspace is needed (F84 D-15).

Its one seam, `Viewer.term_link`, is extended: the viewer's own hover definition stays, and
a click posts the term's IRI to the app that frames the page, which opens it on the Data
model. The page comes in DMW's design (F84 H-11): no brand, no language switch and no
entity toggle of its own; the app tells it DMW's language and colours; the detail level is
its one control. Johannes, 27 Oct: "The regest tab may use daniels script however we like";
F11 option A."""

import hashlib
import html
import types
from pathlib import Path

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDFS
from dmw_tool_sdk import file_reference, output_folder, path_inside, read_request, write_result

COMMIT = "4afd98e0ff4d73632c26a0666ad95266e95fc351"
"""The commit of HisQu/Ontology-Development the hosted source is bound at; the digest
below is of the viewer's file there."""
VIEWER = "src/viewer/regest_viewer.py"
VIEWER_SHA256 = "2004d53969e51db1207da624cd3927e1985bdf1cedc8d55be886d7574fb89b41"
"""Of the file with LF line ends, so a checkout that writes CRLF matches too."""
POST_TERM = "parent.postMessage({type:'dmw-term',iri:this.dataset.dmwTerm},'*');return false"
EMBEDDED_STYLE = """<style>
  .bar { position: static; background: transparent; border: 0; padding: 4px 24px; }
  .bar .brand, .bar label, .bar .seg[data-key="lang"] { display: none; }
  body { background: var(--bg); color: var(--ink); }
  [data-dmw-term] { cursor: pointer; }
</style>"""
"""What leaves the viewer's toolbar but its vita choice and its detail level (H-11)."""
DISPLAY_LISTENER = """<script>
window.addEventListener('message', function (event) {
  var message = event.data;
  if (event.source !== parent || !message || message.type !== 'dmw-display') return;
  if (message.language === 'de' || message.language === 'en') setKey('lang', message.language);
  var colours = message.colours || {};
  for (var name in colours) {
    if (/^--[a-z]+$/.test(name) && typeof colours[name] === 'string' && colours[name])
      document.documentElement.style.setProperty(name, colours[name]);
  }
});
</script>"""
"""The app that frames the page tells it DMW's language and colours."""


def staged_directory(value):
    """The run folder's copy of the hosted source's files."""
    if not isinstance(value, dict) or value.get("format") != "dmw-local-source-version/1":
        raise SystemExit("The viewer must be a staged source version (dmw-local-source-version/1).")
    directory = value.get("directory")
    if not isinstance(directory, str) or not Path(directory).is_dir():
        raise SystemExit("The staged source version has no folder of files.")
    return Path(directory)


def pinned_viewer(directory):
    path = path_inside(directory, VIEWER, "viewer path")
    source = path.read_bytes().replace(b"\r\n", b"\n")
    digest = hashlib.sha256(source).hexdigest()
    if digest != VIEWER_SHA256:
        raise SystemExit(f"{VIEWER} has SHA-256 {digest}, not the pinned {VIEWER_SHA256}.")
    module = types.ModuleType("regest_viewer")
    module.__file__ = str(path)
    exec(compile(source, str(path), "exec"), module.__dict__)
    return module


def ontology_of(cards, definition):
    """What the viewer reads of the ontology: each term's labels and definition."""
    graph = Graph()
    for card in cards:
        term = URIRef(card["iri"])
        for label in card.get("labels") or []:
            graph.add((term, RDFS.label, Literal(label["text"], lang=label.get("language") or None)))
        if card.get("definition"):
            graph.add((term, definition, Literal(card["definition"])))
    return graph


def dmw_viewer(viewer, terms):
    class DmwViewer(viewer.Viewer):
        def term_link(self, node, content, *args, **kwargs):
            linked = super().term_link(node, content, *args, **kwargs)
            if node not in terms or not linked.startswith("<span "):
                return linked
            iri = html.escape(str(node), quote=True)
            return linked.replace("<span ", f'<span data-dmw-term="{iri}" onclick="{POST_TERM}" ', 1)

    return DmwViewer


def embedded(page):
    """The viewer's page in DMW's design: its toolbar trimmed, the app's display applied."""
    return page.replace("</head>", EMBEDDED_STYLE + "</head>", 1).replace(
        "</body>", DISPLAY_LISTENER + "</body>", 1
    )


def main():
    request = read_request()
    inputs = request["inputs"]
    viewer = pinned_viewer(staged_directory(inputs["viewer"]))
    cards = inputs["terms"]
    data = Graph().parse(data=inputs["instance_data"], format="nt")
    terms = frozenset(URIRef(card["iri"]) for card in cards)
    # Every term of the model version is the viewer's to show; its module is DMW's to name.
    page = dmw_viewer(viewer, terms)(
        data, ontology_of(cards, viewer.DEFINITION), term_modules={term: "" for term in terms}
    ).render()
    path = output_folder("page") / "regests.html"
    path.write_text(embedded(page), encoding="utf-8")
    write_result({"page": {"title": f"Regests, {len(data)} triples", "page": file_reference(path)}})


if __name__ == "__main__":
    main()
