"""Spec: RG's regest tool keeps DMW's seam on Daniel's newest viewer (F84 D-07, B-2):
`term_link(self, node, content, *args, **kwargs)` calls the viewer's own, so its hover
definition stays, and adds the click that asks the app to open the term; a term not of the
model version is left as the viewer made it. The viewer runs only from the pinned bytes
(D-15), and the page comes without its own brand, language switch or vita choice (H-11).

One page shows one entry with what was accepted on it: each statement DMW recorded (K-9) is
put on the fragment that holds its spans, offsets counted in that fragment's text, as Daniel's
viewer reads it: an event as a factoid, an entity as an attestation with its mention's
wording; a statement that only says more about one adds its spans to it. Nothing else is
claimed, and each card opens the statement it shows. Fake viewers stand in for the projection
too: the real one is pinned, never copied. Fictional terms and text only."""

from __future__ import annotations

import hashlib
import html
import json
import re
import sys
import types
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, RDFS

from tests.seed.rg_worked_examples import WORKED_EXAMPLES, worked_example

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from rdflib.term import Node

TOOL: Final = Path(__file__).resolve().parents[2] / "seed/rg/items/tools/render-regests.py"
PERSON: Final = URIRef("https://example.invalid/fictional#Person")
PLACE: Final = URIRef("https://example.invalid/fictional#Place")


class _FakeViewer:
    """The seam as the viewer at the pinned commit has it."""

    def __init__(self, *_args: object, **_kwargs: object) -> None:
        self.calls: list[tuple[object, ...]] = []

    def term_link(self, node: object, content: str, always: bool = False, cls: str = "term") -> str:  # noqa: FBT001, FBT002 - the viewer's own signature
        self.calls.append((node, content, always, cls))
        return f'<span class="{cls}" tabindex="0" data-term="{node}">{content}</span>'


@pytest.fixture
def tool() -> Iterator[types.ModuleType]:
    """The tool's module, with a stand-in for the connector's SDK."""
    sdk = types.ModuleType("dmw_tool_sdk")
    sdk.path_inside = lambda root, relative, _what: Path(root) / relative  # type: ignore[attr-defined]
    for name in ("file_reference", "output_folder", "read_request", "write_result"):
        setattr(sdk, name, None)
    sys.modules["dmw_tool_sdk"] = sdk
    # Compiled from its source, so no bytecode lands beside the seed's items.
    module = types.ModuleType("render_regests")
    exec(compile(TOOL.read_bytes(), str(TOOL), "exec"), module.__dict__)  # noqa: S102 - the reviewed tool
    try:
        yield module
    finally:
        del sys.modules["dmw_tool_sdk"]


def test_a_term_keeps_the_viewers_hover_and_gains_dmws_click(tool: types.ModuleType) -> None:
    viewer = types.SimpleNamespace(Viewer=_FakeViewer)
    shown = tool.dmw_viewer(viewer, frozenset({PERSON}), {})()

    linked = shown.term_link(PERSON, "Person", cls="kind")
    other = shown.term_link(PLACE, "Place", True)  # noqa: FBT003 - the viewer passes it so

    assert shown.calls == [(PERSON, "Person", False, "kind"), (PLACE, "Place", True, "term")]
    assert linked.startswith(f'<span data-dmw-term="{PERSON}" onclick="parent.postMessage(')
    assert 'class="kind" tabindex="0" data-term=' in linked, "the viewer's hover stays"
    assert other == f'<span class="term" tabindex="0" data-term="{PLACE}">Place</span>'


def test_only_the_pinned_bytes_run(tool: types.ModuleType, tmp_path: Path) -> None:
    viewer_file = tmp_path / tool.VIEWER
    viewer_file.parent.mkdir(parents=True)
    viewer_file.write_bytes(b"class Viewer:\r\n    pass\r\n")

    with pytest.raises(SystemExit, match="not the pinned"):
        tool.pinned_viewer(tmp_path)

    lf = hashlib.sha256(b"class Viewer:\n    pass\n").hexdigest()
    setattr(tool, "VIEWER_SHA256", lf)  # noqa: B010 - the pin a test checkout matches
    assert hasattr(tool.pinned_viewer(tmp_path), "Viewer"), "CRLF and LF checkouts match"


def test_the_page_keeps_his_toolbar_and_tells_the_app_its_height(tool: types.ModuleType) -> None:
    """23 Nov, "use his viewer itself": his regest choice, entity toggle, language and all three
    levels stay; the entity marks wait for his toggle; the frame takes the page's height."""
    page = tool.embedded('<html><head></head><body><div class="bar"></div></body></html>')

    style = page.split("<style>")[1].split("</style>")[0]
    assert ".bar" not in style, "nothing of his toolbar is hidden or restyled"
    assert ".lvl3" not in style, "his Technical level stays"
    script = page.split("<body>")[1]
    assert "entity-bars" not in script, "the entity marks are his toggle's to show"
    assert "dmw-display" in script, "the app tells it DMW's language and colours"
    assert "dmw-presentation-height" in script


def _counts(page: str) -> dict[str, int]:
    """What a reader sees on the page: the cards, their rows (an entity's identifications
    among them), and the marks on the text by their kind."""
    counts = {
        f"{kind} cards": len(re.findall(rf'<article [^>]*class="{kind} item', page))
        for kind in ("stmt", "reading", "entity")
    }
    counts["detail rows"] = len(re.findall(r'class="row[ "]', page))
    for raw in re.findall(r'data-annos="([^"]*)"', page):
        for mark in json.loads(html.unescape(raw)):
            counts[f"{mark['group']} marks"] = counts.get(f"{mark['group']} marks", 0) + 1
    return counts


@pytest.mark.parametrize("name", WORKED_EXAMPLES)
def test_the_page_from_dmws_records_equals_his_viewer_on_his_turtle(
    tool: types.ModuleType, name: str
) -> None:
    """Johannes, 23 Nov, on the doubled statements: "yes we need to make sure we get those
    thigns right". The same statements once each, the clause as a row of its one statement,
    the same entities and marks, the parts' titles, dates and archive references."""
    viewer = tool.pinned_viewer(TOOL.parents[2] / "hosted-sources/Ontology-Development")
    example = worked_example(name)
    entry = "\n".join(example.texts)
    offsets = [entry.index(text) for text in example.texts]
    accepted = Graph()
    for number, recorded in enumerate(example.statements, start=1):
        spans = [
            (offsets[part] + start, offsets[part] + end) for part, start, end in recorded.spans
        ]
        _statement(accepted, number, recorded.triples, spans, entry)
    units = [{"unit": f"d@1#{index}", "text": text} for index, text in enumerate(example.texts)]

    ours, _ = tool.page_of(
        viewer, [], {"unit": "d@1", "text": entry}, units[:1], units[1:], accepted
    )
    native = viewer.Viewer(example.native).render()

    assert _counts(ours) == _counts(native)
    assert _counts(native)["stmt cards"] > 0
    titles = re.findall(r'<section class="source"[^>]*><header><h2>(.*?)</h2>', native)
    assert re.findall(r'<section class="source"[^>]*><header><h2>(.*?)</h2>', ours) == titles
    for meta in re.findall(r'<div class="meta">(.*?)</div></header>', native):
        assert html.unescape(re.sub(r"<[^>]+>", "", meta)).strip() in html.unescape(
            re.sub(r"<[^>]+>", "", ours)
        )


OA: Final = Namespace("http://www.w3.org/ns/oa#")
FCX: Final = Namespace("https://hisqu.de/fcx#")
ENTRY: Final = "Odo Fabelmann\nprov. de par. eccl. Sonstwo vac. per ob. Imme 24 nov. 1413 L 168 277"
"""A fictional entry: its head, then one regest with its date and archive reference, as the
converter cuts them."""
STATEMENTS: Final = "http://example.invalid/id/extractions/t/7/statements/"
ENTITIES: Final = "http://example.invalid/id/extractions/t/7/entities/"


def _viewer() -> types.SimpleNamespace:
    """What the projection reads of the viewer module: its namespaces and entity kinds."""
    fco = Namespace("https://hisqu.de/fco#")
    return types.SimpleNamespace(
        FCO=fco,
        RGO=Namespace("https://hisqu.de/rgo#"),
        C4O=Namespace("http://purl.org/spar/c4o/"),
        ENTITY_KINDS=[
            (fco.Person, ("Persons", "Personen"), "#b5761a"),
            (fco.Institution, ("Institutions", "Institutionen"), "#5f9516"),
            (None, ("Other",), ""),
        ],
        T=lambda en, de: f'<span class="l-en">{en}</span><span class="l-de">{de}</span>',
    )


def _statement(
    graph: Graph,
    number: int,
    triples: Sequence[tuple[Node, Node, Node]],
    spans: list[tuple[int, int]],
    entry: str = ENTRY,
) -> URIRef:
    """One statement as module D records it (K-9): an annotation, its targets with
    document-relative positions and quotes, and its triples."""
    statement = URIRef(f"{STATEMENTS}{number}")
    graph.add((statement, RDF.type, OA.Annotation))
    for index, (start, end) in enumerate(spans, start=1):
        target, position, quote = (URIRef(f"{statement}/t{index}{part}") for part in ("", "p", "q"))
        graph.add((statement, OA.hasTarget, target))
        graph.add((target, OA.hasSelector, position))
        graph.add((target, OA.hasSelector, quote))
        graph.add((position, OA.start, Literal(start)))
        graph.add((position, OA.end, Literal(end)))
        graph.add((quote, OA.exact, Literal(entry[start:end])))
    for index, (subject, predicate, value) in enumerate(triples, start=1):
        reified = URIRef(f"{statement}/triples/{index}")
        graph.add((reified, DCTERMS.isPartOf, statement))
        graph.add((reified, RDF.subject, subject))
        graph.add((reified, RDF.predicate, predicate))
        graph.add((reified, RDF.object, value))
        graph.add((subject, predicate, value))
    return statement


def test_each_accepted_statement_is_put_on_its_fragment_in_the_viewers_form(
    tool: types.ModuleType,
) -> None:
    viewer = _viewer()
    fco, rgo = viewer.FCO, viewer.RGO
    odo, provision = URIRef(f"{ENTITIES}odo"), URIRef(f"{ENTITIES}provision")
    participation = URIRef(f"{ENTITIES}provision_grantee")
    regest_start = ENTRY.index("prov.")
    accepted = Graph()
    named = _statement(accepted, 1, [(odo, RDF.type, fco.Person)], [(0, 3)])
    provided = _statement(
        accepted,
        2,
        [(provision, RDF.type, rgo.ProvisionEvent), (provision, RDF.type, fco.Event)],
        [(regest_start, regest_start + 5)],
    )
    granted = _statement(
        accepted,
        3,
        [
            (provision, fco.hasParticipation, participation),
            (participation, fco.participatingActor, odo),
        ],
        [(ENTRY.index("par. eccl."), ENTRY.index("par. eccl.") + 10)],
    )
    _statement(accepted, 4, [(URIRef(f"{ENTITIES}x"), RDF.type, fco.Person)], [(200, 204)])
    cards = [
        {"iri": str(rgo.ProvisionEvent), "parents": [str(fco.Event)]},
        {"iri": str(fco.Person), "parents": []},
    ]
    graph = Graph()
    head, regest = ENTRY.split("\n")
    fragments = tool.fragments(
        viewer,
        {"unit": "d@1", "text": ENTRY},
        [{"unit": "d@1#head", "text": head}],
        [{"unit": "d@1#subentry.1", "text": regest}],
    )

    records = tool.recorded(graph, accepted, fragments)
    parts = tool.vita(viewer, graph, records, fragments)
    opens, _not_shown = tool.project(
        viewer, graph, records, fragments, parts, tool.kinds_of(viewer, cards)
    )

    head_node, regest_node = (fragment.node for fragment in fragments)
    # F94: the tool names no node itself; the entry and its parts carry labels only.
    assert not any(str(term).startswith("urn:dmw:") for triple in graph for term in triple)
    assert str(graph.value(regest_node, RDFS.label)) == "Regest 1"
    assert str(graph.value(regest_node, viewer.C4O.hasContent)) == regest
    (factoid,) = graph.subjects(fco.assertsEvent, provision)
    assert (factoid, RDF.type, fco.Factoid) in graph
    assert graph.value(factoid, fco.hasSource) == regest_node
    positions = sorted(
        (int(str(graph.value(s, OA.start))), int(str(graph.value(s, OA.end))))
        for target in graph.objects(factoid, OA.hasTarget)
        for s in graph.objects(target, OA.hasSelector)
        if graph.value(s, OA.start) is not None
    )
    assert positions == [(0, 5), (regest.index("par. eccl."), regest.index("par. eccl.") + 10)], (
        "counted in the regest's text; the statement that only adds a participant adds its span"
    )
    (mention,) = graph.subjects(RDF.type, fco.ExplicitMention)
    attestation = graph.value(mention, fco.refersToEntityAttestation)
    assert graph.value(attestation, fco.attestsEntity) == odo
    assert graph.value(attestation, fco.hasSource) == head_node
    assert str(graph.value(mention, fco.surfaceForm)) == "Odo", "the mention's wording"
    assert opens == {factoid: provided, odo: named}, "each card opens its statement"
    assert granted not in opens.values()
    assert (URIRef(f"{ENTITIES}x"), RDF.type, fco.Person) in graph, "its triples stay"
    assert not any(
        graph.value(m, fco.refersToEntityAttestation) is not None
        and graph.value(graph.value(m, fco.refersToEntityAttestation), fco.attestsEntity)
        == URIRef(f"{ENTITIES}x")
        for m in graph.subjects(RDF.type, fco.ExplicitMention)
    ), "a span the text does not say is not drawn"


def _span(text: str) -> tuple[int, int]:
    start = ENTRY.index(text)
    return start, start + len(text)


def test_a_regest_keeps_its_date_and_archive_an_institution_its_kind_and_no_statement_is_lost(
    tool: types.ModuleType,
) -> None:
    """Spec: Johannes, 3 Nov, rendering an RG III extraction in the core viewer: (1) a statement
    that types the regest (rgo:Regesta) with its date record and archive reference gives them to
    the regest the page draws, where the viewer reads them; (2) a statement the page cannot show
    is named, never dropped; (3) an institution shows under Institutions: the entity gets the
    viewer's kind class above its own, since the viewer reads direct types only."""
    viewer = _viewer()
    fco, rgo = viewer.FCO, viewer.RGO
    regest, date = URIRef(f"{ENTITIES}regest_1"), URIRef(f"{ENTITIES}regest_1_date")
    church = URIRef(f"{ENTITIES}sonstwo_church")
    accepted = Graph()
    dated = _statement(
        accepted,
        8,
        [
            (regest, RDF.type, rgo.Regesta),
            (regest, RDFS.label, Literal("Regest 1 of Odo")),
            (regest, FCX.dateRecord, date),
            (date, FCX.dateRole, rgo["terminal-date"]),
            (date, FCX.originalExpression, Literal("24 nov. 1413")),
            (regest, rgo.hasLocationInArchive, Literal("L 168 277")),
        ],
        [_span("24 nov. 1413"), _span("L 168 277")],
    )
    institution = _statement(
        accepted, 2, [(church, RDF.type, rgo.EcclesiasticalInstitution)], [_span("par. eccl.")]
    )
    unplaced = _statement(
        accepted, 10, [(URIRef(f"{ENTITIES}x"), RDF.type, fco.Person)], [(300, 304)]
    )
    unanchored = _statement(
        accepted,
        3,
        [(URIRef(f"{ENTITIES}y"), fco.note, Literal("vac. per ob."))],
        [_span("vac. per ob.")],
    )
    cards = [
        {"iri": str(rgo.EcclesiasticalInstitution), "parents": [str(fco.Institution)]},
        {"iri": str(fco.Institution), "parents": []},
        {"iri": str(fco.Person), "parents": []},
    ]
    graph = Graph()
    head, regest_text = ENTRY.split("\n")
    fragments = tool.fragments(
        viewer,
        {"unit": "d@1", "text": ENTRY},
        [{"unit": "d@1#head", "text": head}],
        [{"unit": "d@1#subentry.1", "text": regest_text}],
    )

    records = tool.recorded(graph, accepted, fragments)
    parts = tool.vita(viewer, graph, records, fragments)
    opens, not_shown = tool.project(
        viewer, graph, records, fragments, parts, tool.kinds_of(viewer, cards)
    )

    regest_node = fragments[1].node
    assert graph.value(regest_node, FCX.dateRecord) == date, "the regest's date"
    assert (date, FCX.originalExpression, Literal("24 nov. 1413")) in graph
    assert str(graph.value(regest_node, rgo.hasLocationInArchive)) == "L 168 277"
    assert str(graph.value(regest_node, RDFS.label)) == "Regest 1 of Odo", (
        "the part's recorded title"
    )
    assert (church, RDF.type, fco.Institution) in graph, "under Institutions"
    assert (church, RDF.type, fco.Person) not in graph
    assert opens.get(church) == institution
    assert not_shown == [unanchored, unplaced], "named, in their order"
    assert dated not in not_shown

    page = tool.with_not_shown(viewer, "<main><p>vita</p></main>", not_shown)
    named = page.split("<p>vita</p>")[1]
    assert f'data-dmw-statement="{unplaced}"' in named, "each opens its statement"
    assert "Aussage 3" in named
    assert "Statement 10" in named
    assert tool.with_not_shown(viewer, "<main></main>", []) == "<main></main>"


def test_the_accepted_statements_are_read_as_one_graph(tool: types.ModuleType) -> None:
    """The statements come one unit each, by reference (K-9): together they are what was
    accepted, a triple two statements say read once."""
    person = URIRef(f"{ENTITIES}odo")
    units = []
    for number in (1, 2):
        graph = Graph()
        _statement(graph, number, [(person, RDF.type, PERSON)], [(0, 3)])
        units.append({"unit": f"t#7/statements/{number}", "text": graph.serialize(format="nt")})

    accepted = tool.accepted_graph(units)

    assert set(accepted.subjects(RDF.type, OA.Annotation)) == {
        URIRef(f"{STATEMENTS}1"),
        URIRef(f"{STATEMENTS}2"),
    }
    assert len(list(accepted.triples((person, RDF.type, PERSON)))) == 1


def test_a_compact_statement_said_on_two_parts_shows_once_on_each(tool: types.ModuleType) -> None:
    """Sol R1 S4: an event typed once on the head and twice on the regest is one card on each."""
    viewer = _viewer()
    provision = URIRef(f"{ENTITIES}provision")
    typed = [(provision, RDF.type, viewer.FCO.Event)]
    accepted = Graph()
    _statement(accepted, 1, typed, [_span("Odo")])
    _statement(accepted, 2, typed, [_span("prov.")])
    _statement(accepted, 3, typed, [_span("vac. per ob.")])
    graph = Graph()
    head, regest_text = ENTRY.split("\n")
    fragments = tool.fragments(
        viewer,
        {"unit": "d@1", "text": ENTRY},
        [{"unit": "d@1#head", "text": head}],
        [{"unit": "d@1#subentry.1", "text": regest_text}],
    )
    records = tool.recorded(graph, accepted, fragments)
    parts = tool.vita(viewer, graph, records, fragments)
    tool.project(viewer, graph, records, fragments, parts, tool.kinds_of(viewer, []))

    factoids = list(graph.subjects(viewer.FCO.assertsEvent, provision))
    sources = sorted(str(graph.value(f, viewer.FCO.hasSource)) for f in factoids)
    assert sources == sorted(str(f.node) for f in fragments), "one card on each part"


def test_a_second_results_vita_and_parts_are_the_pages_own(tool: types.ModuleType) -> None:
    """Sol R1 S2, R2 N1: another accepted result names the same vita and regest by its own
    local names; the page shows one vita, and that result's factoid on the page's regest."""
    viewer = tool.pinned_viewer(TOOL.parents[2] / "hosted-sources/Ontology-Development")
    example = worked_example(WORKED_EXAMPLES[0])
    entry = "\n".join(example.texts)
    offsets = [entry.index(text) for text in example.texts]

    def other(node: Node) -> Node:
        return URIRef(f"{node}-b") if str(node).startswith("urn:dmw:entity:") else node

    regest, factoid = (
        URIRef(f"urn:dmw:entity:{n}")
        for n in ("Regest_RG_III_01482_1", "Factoid_Provision_Zadelman")
    )
    second = [
        s
        for s in example.statements
        if any(t[0] in (regest, factoid) or t[2] == regest for t in s.triples)
        and not any(
            t[0] != regest and t[1] == RDF.type and str(t[2]).endswith("PetitionerVita")
            for t in s.triples
        )
    ]
    vita = [
        s
        for s in example.statements
        if any(str(t[2]).endswith("#PetitionerVita") for t in s.triples)
    ]
    accepted = Graph()
    for number, recorded in enumerate((*example.statements, *second, *vita), start=1):
        renamed = number > len(example.statements)
        triples = [tuple(map(other, t)) for t in recorded.triples] if renamed else recorded.triples
        spans = [
            (offsets[part] + start, offsets[part] + end) for part, start, end in recorded.spans
        ]
        _statement(accepted, number, triples, spans, entry)  # type: ignore[arg-type]
    units = [{"unit": f"d@1#{index}", "text": text} for index, text in enumerate(example.texts)]

    ours, _ = tool.page_of(
        viewer, [], {"unit": "d@1", "text": entry}, units[:1], units[1:], accepted
    )

    native = viewer.Viewer(example.native).render()
    assert len(re.findall(r"<option ", ours)) == len(re.findall(r"<option ", native)), "one vita"
    assert _counts(ours)["stmt cards"] > _counts(native)["stmt cards"], "its factoid shows"
    assert 'class="not-shown"' not in ours


def test_an_identification_with_no_entity_on_the_page_is_named(tool: types.ModuleType) -> None:
    """Sol R2 N2: an identification shows as a row of an entity the page draws; with none,
    it is named under "Not shown", never lost."""
    viewer = _viewer()
    fco = viewer.FCO
    identification, evidence = URIRef(f"{ENTITIES}identification"), URIRef(f"{ENTITIES}evidence")
    accepted = Graph()
    said = _statement(
        accepted,
        1,
        [
            (identification, fco.identifiedFrom, evidence),
            (evidence, fco.evidencesEntity, URIRef(f"{ENTITIES}odo")),
        ],
        [_span("Odo")],
    )
    graph = Graph()
    head, regest_text = ENTRY.split("\n")
    fragments = tool.fragments(
        viewer,
        {"unit": "d@1", "text": ENTRY},
        [{"unit": "d@1#head", "text": head}],
        [{"unit": "d@1#subentry.1", "text": regest_text}],
    )
    records = tool.recorded(graph, accepted, fragments)
    parts = tool.vita(viewer, graph, records, fragments)

    _opens, not_shown = tool.project(
        viewer, graph, records, fragments, parts, tool.kinds_of(viewer, [])
    )

    assert not_shown == [said]
