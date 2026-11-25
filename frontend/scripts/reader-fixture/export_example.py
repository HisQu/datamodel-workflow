"""Write a recorded worked example as the API answers DMW's reader asks for (reader fixture).

Run from `server/` with the server's Python:
`python ../frontend/scripts/reader-fixture/export_example.py <name> <out.json>`.
The statements are the example's own recorded triples with their evidence spans; the terms are the
project's ontology modules as the term listing returns them (labels, parents, kind). Nothing is
read from a database.
"""

import sys
from pathlib import Path

from rdflib import Graph, URIRef
from rdflib.namespace import OWL, RDF, RDFS
from tests.seed.rg_worked_examples import worked_example

from dmw.kernel.json_forms import compact_json_text

KINDS = {
    OWL.Class: "class",
    OWL.ObjectProperty: "object_property",
    OWL.DatatypeProperty: "datatype_property",
    OWL.AnnotationProperty: "annotation_property",
    OWL.NamedIndividual: "individual",
}


def main(name: str, out: Path) -> None:
    example = worked_example(name)
    offsets, at = [], 0
    for text in example.texts:
        offsets.append(at)
        at += len(text) + 1
    statements = []
    for number, statement in enumerate(example.statements, 1):
        graph = Graph()
        for triple in statement.triples:
            graph.add(triple)
        statements.append(
            {
                "number": number,
                "iri": "",
                "note": "",
                "triples": sorted(graph.serialize(format="nt").splitlines()),
                "evidence": [
                    {
                        "segment": f"doc@v#{part}",
                        "segmentIri": "",
                        "start": offsets[part] + start,
                        "end": offsets[part] + end,
                        "quote": example.texts[part][start:end],
                    }
                    for part, start, end in statement.spans
                ],
            }
        )
    ontology = Graph()
    for module in Path("seed/rg/rg-derived/items/ontology-modules").glob("*.ttl"):
        ontology.parse(module)
    terms = []
    for subject in sorted({s for s in ontology.subjects() if isinstance(s, URIRef)}):
        kind = next((KINDS[t] for t in ontology.objects(subject, RDF.type) if t in KINDS), None)
        if kind is None:
            continue
        terms.append(
            {
                "iri": str(subject),
                "kind": kind,
                "definition": None,
                "domain": [],
                "range": [],
                "module": "fixture@c",
                "labels": [
                    {"text": str(label), "language": label.language}
                    for label in ontology.objects(subject, RDFS.label)
                ],
                "parents": [
                    str(o)
                    for p in (RDFS.subClassOf, RDFS.subPropertyOf)
                    for o in ontology.objects(subject, p)
                    if isinstance(o, URIRef)
                ],
            }
        )
    out.write_text(
        compact_json_text(
            {
                "texts": list(example.texts),
                "offsets": offsets,
                "statements": statements,
                "terms": terms,
            }
        ),
        encoding="utf-8",
    )
    sys.stdout.write(f"{len(statements)} statements, {len(terms)} terms -> {out}\n")


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))
