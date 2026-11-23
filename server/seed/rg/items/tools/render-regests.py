# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a17e05-1359-74dd-8b90-55c3032147a8"
# name = "render_regests"
# description = "Display an RG entry with its accepted annotations and statements as a web page."
# runtime = "python"
# model_use = "none"
#
# [translations."de"]
# name = "render_regests"
# description = "Zeigt einen RG-Eintrag mit seinen angenommenen Annotationen und Aussagen als Webseite an."
#
# [inputs.head]
# accepts = ["text_units"]
# required = true
# description = "The entry's head segment."
#
# [inputs.regests]
# accepts = ["text_units"]
# required = true
# description = "The entry's subentries, the regests, in order."
#
# [inputs.statements]
# accepts = ["text_units"]
# required = true
# description = "What was accepted on the entry's document version, one unit per statement, as canonical N-Triples: each statement with its triples and the spans that say them (knowledge-data K-9). It comes by reference, so its size never limits a run."
#
# [inputs.terms]
# accepts = ["term_cards"]
# required = true
# description = "The model version's terms: the viewer reads their labels and definitions, the page their parents, and each becomes a link to its term on the Data model page."
#
# [inputs.text]
# accepts = ["text_units"]
# required = true
# description = "The entry's whole text, which the spans' offsets count in."
#
# [inputs.viewer]
# accepts = ["source_version"]
# required = true
# description = "Daniel's viewer from the project's hosted source, staged for the run: its one file, pinned by SHA-256."
#
# [outputs.page]
# kind = "html_page"
# description = "The entry's page; its term links and statements ask the app that frames it to open them."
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

"""Daniel's regest viewer (HisQu/Ontology-Development, src/viewer/regest_viewer.py, from
commit 4afd98e0), pinned, not copied into the tool: it runs exactly the bytes whose SHA-256 it
pins, staged by the connector from the project's hosted source (content.md D-18), which RG's
seed carries unchanged (F84 D-15). Nothing upstream changes.

One page shows one entry (F84 D-07, K-08): its head and regests with their text, what was
added on them first, as annotation bars, then the statements. The accepted data has the
statements as DMW records them (K-9): each an annotation whose targets are the spans that say
it, and the triples it says. Where those triples are Daniel's own form (a factoid, a reading or
a mention with its source, the vita and its parts, a conclusion drawn from factoids), the page
keeps them and gives each anchored node the statement's spans, counted in its fragment's text.
A statement in the compact form, which only types what it says, is projected once per node: an
event or state it types becomes a factoid asserting it, an entity an attestation with its
mention, a legal clause a reading. Nothing else is added: no claim the data does not make.

The page is his viewer's own, with its toolbar (23 Nov, "use his viewer itself"): the app tells
it DMW's language and colours, and it tells the app its height, so the frame has no scroller of
its own. A term's click asks the app to open the term on the Data model, a statement's
click to open the statement's result, both beside. Johannes, 27 Oct: "The regest tab may use
daniels script however we like"; F11 option A."""

import hashlib
import html
import types
from pathlib import Path

from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, RDFS
from dmw_tool_sdk import file_reference, output_folder, path_inside, read_request, write_result

VIEWER = "src/viewer/regest_viewer.py"
VIEWER_SHA256 = "2004d53969e51db1207da624cd3927e1985bdf1cedc8d55be886d7574fb89b41"
"""Of the file with LF line ends, so a checkout that writes CRLF matches too."""
OA = Namespace("http://www.w3.org/ns/oa#")
POST_TERM = "parent.postMessage({type:'dmw-term',iri:this.dataset.dmwTerm},'*');return false"
POST_STATEMENT = (
    "if(event.target.closest('a,button,summary,[data-dmw-term]'))return;"
    "parent.postMessage({type:'dmw-statement',iri:this.dataset.dmwStatement},'*')"
)
EMBEDDED_STYLE = """<style>
  body { background: var(--bg); color: var(--ink); }
  [data-dmw-term], [data-dmw-statement] { cursor: pointer; }
</style>"""
"""The viewer's own page and toolbar (23 Nov: "use his viewer itself"), in DMW's colours."""
DISPLAY_LISTENER = """<script>
(function () {
  var told = false, sent = 0, pending = false, applied = [];
  window.addEventListener('message', function (event) {
    var message = event.data;
    if (event.source !== parent || !message || message.type !== 'dmw-display') return;
    // DMW's language first; the reader's own choice in the toolbar stays after that.
    if (!told && (message.language === 'de' || message.language === 'en')) setKey('lang', message.language);
    told = true;
    var colours = message.theme === 'light' && message.colours || {};
    // Leaving the light theme takes DMW's colours off again.
    applied.forEach(function (name) { document.documentElement.style.removeProperty(name); });
    applied = [];
    for (var name in colours) {
      if (/^--[a-z]+$/.test(name) && typeof colours[name] === 'string' && colours[name]) {
        document.documentElement.style.setProperty(name, colours[name]);
        applied.push(name);
      }
    }
  });
  // The page's height, so the frame grows to it and the app's page is the one that scrolls.
  function report() {
    pending = false;
    var body = document.body, height = Math.ceil(body.getBoundingClientRect().bottom + window.scrollY
      + parseFloat(getComputedStyle(body).marginBottom || '0'));
    if (height > 0 && height !== sent) { sent = height; parent.postMessage({type: 'dmw-presentation-height', height: height}, '*'); }
  }
  new ResizeObserver(function () { if (!pending) { pending = true; requestAnimationFrame(report); } }).observe(document.body);
})();
</script>"""
"""The app that frames the page tells it DMW's language and colours; the page tells its height."""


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


def ancestors(cards):
    """Each term's class with every class above it, from the cards' parents."""
    parents = {URIRef(card["iri"]): {URIRef(p) for p in card.get("parents") or []} for card in cards}
    closure = {}
    for term in parents:
        seen, todo = {term}, [term]
        while todo:
            for parent in parents.get(todo.pop(), ()):
                if parent not in seen:
                    seen.add(parent)
                    todo.append(parent)
        closure[term] = seen
    return closure


class Fragment:
    """A head or regest of the entry: its kind, its text, where it starts in the entry, and its
    node in the page's graph."""

    def __init__(self, kind, text, start):
        self.kind, self.text, self.start, self.node = kind, text, start, None

    def span(self, start, end, quote):
        """The span in this fragment's text, if the entry's span lies in it and says `quote`."""
        local = (start - self.start, end - self.start)
        if 0 <= local[0] < local[1] <= len(self.text) and self.text[local[0]:local[1]] == quote:
            return local
        return None


def fragments(viewer, entry, head, regests):
    """The entry's head and regests, each a fragment found in the entry's text in order."""
    found, cursor = [], 0
    for kind, units in ((viewer.RGO.PetitionerVitaHead, head), (viewer.RGO.Regesta, regests)):
        for unit in units:
            start = entry["text"].find(unit["text"], cursor)
            if start < 0:
                raise SystemExit(f"{unit['unit']} is not in the entry's text.")
            cursor = start + len(unit["text"])
            found.append(Fragment(kind, unit["text"], start))
    return found


def recorded(graph, accepted, entry_fragments):
    """Each accepted statement in order, its triples added to the page's graph: the statement,
    its triples, its note, and its fragment with its spans there. A statement is what reified
    triples are part of, since Daniel's own nodes are Web Annotations too."""
    records = []
    for statement in sorted(set(statements_of(accepted)), key=statement_order):
        triples = sorted(
            (accepted.value(r, RDF.subject), accepted.value(r, RDF.predicate), accepted.value(r, RDF.object))
            for r in accepted.subjects(DCTERMS.isPartOf, statement)
        )
        for triple in triples:
            graph.add(triple)
        note = accepted.value(statement, RDFS.comment)
        records.append((statement, triples, note, *placement(accepted, statement, entry_fragments)))
    return records


def statements_of(accepted):
    return {accepted.value(r, DCTERMS.isPartOf) for r in accepted.subjects(RDF.subject, None)} - {None}


def vita(viewer, graph, records, entry_fragments):
    """Daniel's vita in the page's graph: the entry and its parts as recorded, where a statement
    types them on the fragment that holds its spans, else blank nodes named by their labels,
    never by an ID the tool would make up (F94). Another result's node for the vita or a part
    becomes the page's, as his viewer reads one vita. The nodes of the vita and its parts, those
    others among them."""
    rgo = viewer.RGO
    vitas = list(dict.fromkeys(
        s for _, triples, *_ in records for s, p, o in triples if p == RDF.type and o == rgo.PetitionerVita
    ))
    for _, triples, _, fragment, _ in records:
        for node, p, cls in triples:
            if fragment is not None and fragment.node is None and p == RDF.type and cls == fragment.kind:
                fragment.node = node
    entry = vitas[0] if vitas else BNode()
    aliases = {other: entry for other in vitas[1:]}
    for _, triples, _, fragment, _ in records:
        for node, p, cls in triples:
            if fragment is not None and p == RDF.type and cls == fragment.kind and node != fragment.node:
                aliases[node] = fragment.node
    for alias, canonical in aliases.items():
        for s, p, o in list(graph.triples((alias, None, None))) + list(graph.triples((None, None, alias))):
            graph.remove((s, p, o))
            graph.add((canonical if s == alias else s, p, canonical if o == alias else o))
    graph.add((entry, RDF.type, rgo.PetitionerVita))
    regests = 0
    for fragment in entry_fragments:
        node = fragment.node = fragment.node or BNode()
        graph.add((node, RDF.type, fragment.kind))
        graph.add((node, RDF.type, viewer.FCO.Fragment))
        graph.add((node, viewer.C4O.hasContent, Literal(fragment.text)))
        if fragment.kind == rgo.PetitionerVitaHead:
            graph.add((entry, rgo.hasVitaHead, node))
            labels = (Literal("Head", lang="en"), Literal("Kopf", lang="de"))
            if (entry, RDFS.label, None) not in graph:
                graph.add((entry, RDFS.label, Literal(fragment.text.split("\n", 1)[0])))
        else:
            regests += 1
            graph.add((entry, rgo.hasRegesta, node))
            labels = (Literal(f"Regest {regests}"),)
        if (node, RDFS.label, None) not in graph:
            for label in labels:
                graph.add((node, RDFS.label, label))
    return {entry} | {fragment.node for fragment in entry_fragments} | set(aliases)


def project(viewer, graph, records, entry_fragments, parts, kinds):
    """Each accepted statement put on the fragment that holds its spans. Daniel's own nodes keep
    their form: the node the statement is about (no other of its triples points to it), if it has
    a source, gets the spans, and a conclusion the viewer draws from its factoids. A
    compact statement that types an event, a state, a clause or an entity shows as such, once
    per node; one that only says more about one adds its spans to it; one about the vita or its
    parts is theirs. Each node the page shows, by the statement it opens, and the statements the
    page cannot show, in order."""
    opens, anchors, placed, not_shown = {}, {}, [], []
    for statement, triples, note, fragment, local in records:
        if fragment is None:
            not_shown.append(statement)
            continue
        objects = {o for _, _, o in triples}
        about = (viewer.FCO.hasSource, viewer.FCO.assertsEvent, viewer.FCO.assertsState)
        own = [s for s, p, _ in triples if s not in objects and p in about]
        about_parts = any(s in parts for s, _, _ in triples)
        identifies = any(p == viewer.FCO.identifiedFrom and s not in objects for s, p, _ in triples)
        for node in dict.fromkeys(own):
            if (node, viewer.FCO.hasSource, None) in graph:
                targets(graph, node, fragment, local)
            opens.setdefault(node, statement)
            attestation = graph.value(node, viewer.FCO.refersToEntityAttestation)
            if attestation is not None and graph.value(attestation, viewer.FCO.attestsEntity) is not None:
                opens.setdefault(graph.value(attestation, viewer.FCO.attestsEntity), statement)
        shown = {} if own or about_parts or identifies else {node: kinds(cls) for node, p, cls in triples if p == RDF.type and kinds(cls)}
        placed.append((statement, triples, fragment, local, bool(own or shown or about_parts), identifies))
        for index, (node, kind) in enumerate(shown.items(), start=1):
            if (node, fragment) in anchors:
                targets(graph, anchors[node, fragment], fragment, local)
                continue
            anchor = URIRef(f"{statement}#{kind}-{index}")
            if kind in ("event", "state"):
                graph.add((anchor, RDF.type, viewer.FCO.Factoid))
                prop = viewer.FCO.assertsEvent if kind == "event" else viewer.FCO.assertsState
                graph.add((anchor, prop, node))
                if note is not None:
                    graph.add((anchor, RDFS.comment, note))
                opens[anchor] = statement
            elif kind == "clause":
                graph.add((anchor, OA.hasBody, node))
                opens[anchor] = statement
            else:
                # The viewer groups an entity by its direct types: the kind class above its own.
                graph.add((node, RDF.type, kinds.entity_class(*graph.objects(node, RDF.type))))
                attestation = URIRef(f"{node}#attestation-{entry_fragments.index(fragment) + 1}")
                graph.add((attestation, RDF.type, viewer.FCO.EntityAttestation))
                graph.add((attestation, viewer.FCO.attestsEntity, node))
                graph.add((attestation, viewer.FCO.hasSource, fragment.node))
                graph.add((anchor, RDF.type, viewer.FCO.ExplicitMention))
                graph.add((anchor, viewer.FCO.refersToEntityAttestation, attestation))
                words = " … ".join(fragment.text[start:end] for start, end in local)
                graph.add((anchor, viewer.FCO.surfaceForm, Literal(words)))
                opens.setdefault(node, statement)
            graph.add((anchor, viewer.FCO.hasSource, fragment.node))
            anchors[node, fragment] = anchor
            targets(graph, anchor, fragment, local)
    entities = sorted({str(node).rsplit("/", 1)[0] + "/" for node, _ in anchors if "/entities/" in str(node)})
    for number, namespace in enumerate(entities, start=1):
        # The agent's own names for its individuals (`entity:<local name>`, K-9).
        graph.bind("entity" if number == 1 else f"entity{number}", Namespace(namespace))
    for statement, triples, fragment, local, drawn, identifies in placed:
        if drawn or identifies and any((None, viewer.FCO.attestsEntity, o) in graph for _, _, o in triples):
            continue
        for subject in dict.fromkeys(s for s, _, _ in triples):
            anchor = anchors.get((subject, fragment))
            if anchor is not None:
                targets(graph, anchor, fragment, local)
                break
        else:
            not_shown.append(statement)
    return opens, sorted(not_shown, key=statement_order)


def statement_order(statement):
    """Statements in the order their numbers give (`…/statements/<n>`), others after them."""
    number = str(statement).rsplit("/", 1)[-1]
    return (0, int(number), "") if number.isdigit() else (1, 0, str(statement))


def placement(accepted, statement, entry_fragments):
    """The fragment that holds most of the statement's spans, with those spans in its text."""
    spans = []
    for target in accepted.objects(statement, OA.hasTarget):
        values = {}
        for selector in accepted.objects(target, OA.hasSelector):
            for prop in (OA.start, OA.end, OA.exact):
                if accepted.value(selector, prop) is not None:
                    values[prop] = accepted.value(selector, prop)
        if len(values) == 3:
            spans.append((int(values[OA.start]), int(values[OA.end]), str(values[OA.exact])))
    placed = [(f, f.span(*span)) for span in spans for f in entry_fragments if f.span(*span)]
    if not placed:
        return None, []
    fragment = max(entry_fragments, key=lambda f: sum(1 for g, _ in placed if g is f))
    return fragment, sorted({span for f, span in placed if f is fragment})


def targets(graph, anchor, fragment, local):
    """The spans as Web Annotation targets of `anchor`, counted in the fragment's text."""
    known = len(list(graph.objects(anchor, OA.hasTarget)))
    for number, (start, end) in enumerate(local, start=known + 1):
        target = URIRef(f"{anchor}-target-{number}")
        graph.add((anchor, OA.hasTarget, target))
        for selector, values in (
            (URIRef(f"{target}-position"), ((OA.start, start), (OA.end, end))),
            (URIRef(f"{target}-quote"), ((OA.exact, fragment.text[start:end]),)),
        ):
            graph.add((target, OA.hasSelector, selector))
            for prop, value in values:
                graph.add((selector, prop, Literal(value)))


class Kinds:
    """What the page makes of an individual of a class: an event, a state, a legal clause, an
    entity of one of the viewer's own entity kinds, or nothing."""

    def __init__(self, viewer, cards):
        self.viewer, self.closure = viewer, ancestors(cards)
        self.entities = [cls for cls, _, _ in viewer.ENTITY_KINDS if cls is not None]

    def __call__(self, cls):
        above = self.closure.get(cls, {cls})
        if self.viewer.RGO.LegalClause in above:
            return "clause"
        if self.viewer.FCO.Event in above:
            return "event"
        if self.viewer.FCO.State in above:
            return "state"
        return "entity" if self.entity_class(cls) is not None else None

    def entity_class(self, *classes):
        """The viewer's entity kind class at or above `classes`, the first in its order, as it reads one."""
        above = set().union(*(self.closure.get(cls, {cls}) for cls in classes))
        return next((kind for kind in self.entities if kind in above), None)


def kinds_of(viewer, cards):
    return Kinds(viewer, cards)


def opening(page, iri):
    """The viewer's card, which opens the statement it shows when clicked."""
    shown = html.escape(str(iri), quote=True)
    return page.replace("<article ", f'<article data-dmw-statement="{shown}" onclick="{POST_STATEMENT}" ', 1)


def dmw_viewer(viewer, terms, opens):
    class DmwViewer(viewer.Viewer):
        def term_link(self, node, content, *args, **kwargs):
            linked = super().term_link(node, content, *args, **kwargs)
            if node not in terms or not linked.startswith("<span "):
                return linked
            iri = html.escape(str(node), quote=True)
            return linked.replace("<span ", f'<span data-dmw-term="{iri}" onclick="{POST_TERM}" ', 1)

        def render_statement(self, a, ctx):
            shown = super().render_statement(a, ctx)
            return opening(shown, opens[a]) if a in opens else shown

        def render_reading(self, r, ctx):
            shown = super().render_reading(r, ctx)
            return opening(shown, opens[r]) if r in opens else shown

        def render_entity(self, proxy, ctx):
            shown = super().render_entity(proxy, ctx)
            return opening(shown, opens[proxy]) if proxy in opens else shown

    return DmwViewer


def with_not_shown(viewer, page, statements):
    """The page naming the statements it cannot show, each opening its statement: none is lost."""
    if not statements:
        return page
    items = "".join(
        f'<li data-dmw-statement="{html.escape(str(statement), quote=True)}" onclick="{POST_STATEMENT}">'
        f"{viewer.T(f'Statement {number}', f'Aussage {number}')}</li>"
        for statement, number in ((s, str(s).rsplit("/", 1)[-1]) for s in statements)
    )
    heading = viewer.T("Not shown", "Nicht gezeigt")
    return page.replace("</main>", f'<section class="not-shown"><h3>{heading}</h3><ul>{items}</ul></section></main>', 1)


def embedded(page):
    """The viewer's page in DMW's colours, telling the app its height."""
    return page.replace("</head>", EMBEDDED_STYLE + "</head>", 1).replace(
        "</body>", DISPLAY_LISTENER + "</body>", 1
    )


def accepted_graph(statements) -> Graph:
    """What was accepted, the union of its statements: one unit each, read by reference."""
    graph = Graph()
    for unit in statements:
        graph.parse(data=unit["text"], format="nt")
    return graph


def page_of(viewer, cards, entry, head, regests, accepted):
    """The entry's page from what was accepted on it, and how many statements that was."""
    # N-Triples carry no prefixes: the viewer's own and rdflib's, so its Technical level reads alike.
    graph = Graph(bind_namespaces="rdflib")
    for name, namespace in vars(viewer).items():
        if isinstance(namespace, Namespace):
            graph.bind(name.lower(), namespace)
    entry_fragments = fragments(viewer, entry, head, regests)
    records = recorded(graph, accepted, entry_fragments)
    parts = vita(viewer, graph, records, entry_fragments)
    opens, not_shown = project(viewer, graph, records, entry_fragments, parts, kinds_of(viewer, cards))
    terms = frozenset(URIRef(card["iri"]) for card in cards)
    # Every term of the model version is the viewer's to show; its module is DMW's to name.
    page = dmw_viewer(viewer, terms, opens)(
        graph, ontology_of(cards, viewer.DEFINITION), term_modules={term: "" for term in terms}
    ).render()
    return embedded(with_not_shown(viewer, page, not_shown)), len(records)


def main():
    inputs = read_request()["inputs"]
    viewer = pinned_viewer(staged_directory(inputs["viewer"]))
    (entry,) = inputs["text"]
    accepted = accepted_graph(inputs["statements"])
    page, statements = page_of(viewer, inputs["terms"], entry, inputs["head"], inputs["regests"], accepted)
    path = output_folder("page") / "regest.html"
    path.write_text(page, encoding="utf-8")
    write_result({"page": {"title": f"Regest, {statements} accepted statements", "page": file_reference(path)}})


if __name__ == "__main__":
    main()
