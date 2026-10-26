"""Generate the approved model-only demo bootstrap, never a DMW release."""

import json
import subprocess
from contextlib import closing

import httpx2
import pyoxigraph as rdf
from prepare import DEMO, ROOT, api, request

from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
from dmw.kernel.refs import VersionRef

PUBLICATION = "urn:dmw:demo-bootstrap-not-a-dmw-release"
FIXTURE = "urn:dmw:m39:FIXTURE:shapes"


def main():
    project = json.loads((DEMO / "ids.json").read_text())["project"]
    iris = KnowledgeIris("http://localhost:5173/id")
    quads = []
    models = []
    with closing(api()) as client:
        items = request(client, "GET", f"/projects/{project}/content/items?limit=100")["items"]
        for item in items:
            if item["kind"] != "ontology_module":
                continue
            opened = request(client, "GET", "/content/items/" + item["reference"])
            graph = iris.item_version(VersionRef.parse(item["reference"])).value
            models.append(graph)
            for triple in rdf.parse(opened["rdf"]["turtle"], format=rdf.RdfFormat.TURTLE):
                quads.append(
                    rdf.Quad(triple.subject, triple.predicate, triple.object, rdf.NamedNode(graph))
                )
    publication = rdf.NamedNode(PUBLICATION)
    quads.append(
        rdf.Quad(
            publication,
            rdf.NamedNode("http://www.w3.org/2000/01/rdf-schema#label"),
            rdf.Literal("demo bootstrap, not a DMW release"),
            publication,
        )
    )
    for model in models:
        quads.append(
            rdf.Quad(
                publication,
                rdf.NamedNode("http://purl.org/dc/terms/hasPart"),
                rdf.NamedNode(model),
                publication,
            )
        )
    # Publish only models + the explicitly labelled bootstrap envelope, no instances.
    with httpx2.Client(
        base_url="http://127.0.0.1:10216",
        timeout=300,
        headers={"Authorization": "Bearer fictional-rs-trial-token"},
    ) as store:
        for graph in [*models, PUBLICATION]:
            content = rdf.serialize(
                [
                    rdf.Triple(q.subject, q.predicate, q.object)
                    for q in quads
                    if q.graph_name.value == graph
                ],
                format=rdf.RdfFormat.N_TRIPLES,
            )
            response = store.put(
                "/",
                params={"graph": graph},
                content=content,
                headers={"Content-Type": "application/n-triples"},
            )
            response.raise_for_status()
    (DEMO / "bootstrap-model-only.nq").write_bytes(
        rdf.serialize(quads, format=rdf.RdfFormat.N_QUADS)
    )
    for triple in rdf.parse(
        (DEMO / "FIXTURE-rg-shapes.ttl").read_bytes(), format=rdf.RdfFormat.TURTLE
    ):
        quads.append(
            rdf.Quad(triple.subject, triple.predicate, triple.object, rdf.NamedNode(FIXTURE))
        )
    (DEMO / "generator-input.nq").write_bytes(rdf.serialize(quads, format=rdf.RdfFormat.N_QUADS))
    (DEMO / "labels.toml").write_text(
        'ui_languages = ["en"]\n'
        'label_predicates = ["http://www.w3.org/2000/01/rdf-schema#label", '
        '"https://hisqu.de/fco#surfaceForm", '
        '"https://hisqu.de/fco#variantNameForThePerson"]\n'
    )
    command = [
        "uv",
        "run",
        "--no-sync",
        "--directory",
        str(ROOT / "tools/researchspace-config"),
        "python",
        "-m",
        "dmw_researchspace.generate",
        "--release",
        str(DEMO / "generator-input.nq"),
        "--config",
        str(DEMO / "labels.toml"),
        "--publication",
        PUBLICATION,
        "--shapes-graph",
        FIXTURE,
        "--dmw-origin",
        "http://localhost:5173",
        "--output",
        str(ROOT / ".local/researchspace"),
    ]
    for model in models:
        command += ["--model-graph", model]
    subprocess.run(command, cwd=ROOT, check=True)
    subprocess.run(
        [
            "uv",
            "run",
            "--no-sync",
            "--directory",
            str(ROOT / "tools/researchspace-config"),
            "python",
            "-m",
            "dmw_researchspace.install",
            str(ROOT / ".local/researchspace"),
        ],
        cwd=ROOT,
        check=True,
    )
    (DEMO / "bootstrap-receipt.json").write_text(
        json.dumps(
            {
                "publication": PUBLICATION,
                "model_graphs": models,
                "extraction_graphs": [],
                "separately_supplied_shapes_graphs": [FIXTURE],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
