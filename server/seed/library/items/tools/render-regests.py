# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a17ce3-fdc6-79e5-9ae0-177063041370"
# name = "render_regests"
# description = "Render the accepted instance data with the ontology's labels as one HTML page, by HisQu's regest viewer, pinned by commit and SHA-256 in a clone in the workspace."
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
# [parameters.checkout]
# type = "string"
# pattern = "^[^\\n]{1,200}$"
# default = "Ontology-Development"
# description = "The folder, relative to the workspace, of a clone of HisQu/Ontology-Development at the pinned commit."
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
not copied: the tool runs exactly the bytes whose SHA-256 it pins, from a clone at the pinned
commit, and changes nothing upstream. Its one seam, `Viewer.term_link`, is overridden so a
term link posts the term's IRI to the app that frames the page, instead of opening the
Turtle file it is defined in. Johannes, 27 Oct: "The regest tab may use daniels script
however we like"; F11 option A."""

import hashlib
import html
import types
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDFS
from dmw_tool_sdk import file_reference, output_folder, path_inside, pinned_checkout, read_request, write_result

COMMIT = "946e76d4e2723184f05eb52eecf8fa79cfe29f19"
VIEWER = "src/viewer/regest_viewer.py"
VIEWER_SHA256 = "e132851374772728d4fcb68599dea70d4a6309f21f88c41acb411a38ead27be8"
"""Of the file with LF line ends, so a checkout that writes CRLF matches too."""
POST_TERM = "parent.postMessage({type:'dmw-term',iri:this.dataset.dmwTerm},'*');return false"


def pinned_viewer(checkout):
    path = path_inside(checkout, VIEWER, "viewer path")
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
        def term_link(self, node, content):
            if node not in terms:
                return content
            iri = html.escape(str(node), quote=True)
            title = html.escape(self.curie(node), quote=True)
            return (f'<a class="ontology" href="#" data-dmw-term="{iri}" title="{title}" '
                    f'onclick="{POST_TERM}">{content}</a>')

    return DmwViewer


def main():
    request = read_request()
    viewer = pinned_viewer(pinned_checkout(request["parameters"]["checkout"], COMMIT))
    cards = request["inputs"]["terms"]
    data = Graph().parse(data=request["inputs"]["instance_data"], format="nt")
    terms = frozenset(URIRef(card["iri"]) for card in cards)
    page = dmw_viewer(viewer, terms)(data, ontology_of(cards, viewer.DEFINITION)).render()
    path = output_folder("page") / "regests.html"
    path.write_text(page, encoding="utf-8")
    write_result({"page": {"title": f"Regests, {len(data)} triples", "page": file_reference(path)}})


if __name__ == "__main__":
    main()
