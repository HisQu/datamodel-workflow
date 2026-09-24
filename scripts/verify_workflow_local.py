"""Exercise the actual local checker and thread read API without paid model calls.

Uses the existing isolated WP3 reviewer. Nothing is published or accepted; the
small fictional RDF example is intentionally independent of the Core baseline.
"""

from __future__ import annotations

import hashlib
from typing import Any

import requests

from local_wp2 import API
from verify_wp2_local import request, require
from verify_wp3_local import login


def rdf(path: str, content: str) -> dict[str, str]:
    return {
        "path": path,
        "content": content,
        "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
    }


def candidate() -> dict[str, Any]:
    prefix = "@prefix ex: <https://example.test/> .\n"
    return {
        "closure_sha256": "a"
        * 64,  # Explicitly a draft claim, never a release identity.
        "modules": [
            rdf(
                "example.ttl",
                prefix + "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
                "ex:Person a owl:Class . ex:name a owl:DatatypeProperty .",
            )
        ],
        "abox": rdf("regest.ttl", prefix + 'ex:anna a ex:Person ; ex:name "Anna" .'),
        "shapes": rdf(
            "shapes.ttl",
            prefix + "@prefix sh: <http://www.w3.org/ns/shacl#> .\n"
            "ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; "
            "sh:property [ sh:path ex:name ; sh:minCount 1 ] .",
        ),
        "cqs": [
            {
                "cq_id": "anna-named",
                "question": "Is Anna named in this example?",
                "origin": "synthetic-local-check",
                "revision": "1",
                "module_id": "example",
                "scope": "document",
                "query": 'ASK { <https://example.test/anna> <https://example.test/name> "Anna" }',
                "expected": {
                    "reviewed_revision": "synthetic-mechanics-only",
                    "ask": True,
                },
            }
        ],
    }


def verify(session: requests.Session) -> None:
    require(
        API == "http://127.0.0.1:8012", "This check requires the isolated loopback API."
    )
    login(session)
    request(session, "GET", "/api/threads")
    value = candidate()

    def check() -> dict[str, Any]:
        response: dict[str, Any] = request(
            session,
            "POST",
            "/api/validation/check",
            json=value,
        )
        require(
            response["release_eligible"] is False,
            "A draft must never grant release approval.",
        )
        return response["report"]  # type: ignore[no-any-return]

    report = check()
    require(
        not report["blocking"],
        "Correct synthetic answer and conforming data should pass.",
    )
    print("PASS: correct answer and SHACL-conforming data")

    value["cqs"][0]["expected"]["ask"] = False
    report = check()
    require(
        report["blocking"] and report["cqs"][0]["comparison"]["status"] == "failed",
        "The deliberately wrong expected answer must fail.",
    )
    print("PASS: wrong expected answer is rejected")

    value["cqs"][0]["expected"]["ask"] = True
    value["abox"] = rdf(
        "regest.ttl",
        '@prefix ex: <https://example.test/> . ex:anna a ex:Person ; '
        'ex:name "Anna" ; ex:inventedProperty "not declared" .',
    )
    report = check()
    require(
        report["blocking"] and report["vocabulary"]["status"] == "failed",
        "An undeclared property used only in example data must fail.",
    )
    print("PASS: invented schema in example data is rejected")

    value["cqs"] = []
    value["abox"] = rdf(
        "regest.ttl", "<https://example.test/anna> a <https://example.test/Person> ."
    )
    report = check()
    require(
        report["blocking"] and report["shacl"]["status"] == "failed",
        "A missing explicitly required name must fail SHACL.",
    )
    print("PASS: explicit missing-data constraint is enforced")

    ontology = value["modules"][0]["content"]
    value["modules"] = [rdf("example.ttl", ontology + '\n'
        'ex:anna a owl:NamedIndividual, ex:Person ; ex:name "Ontology example" .')]
    report = check()
    require(
        report["blocking"] and report["shacl"]["status"] == "failed",
        "An ontology example must not supply a missing value in integrated data.",
    )
    print("PASS: ontology examples cannot conceal missing source data")

    value["modules"] = [rdf("example.ttl", ontology + '\n'
        'ex:Petitioner a owl:Class ; '
        '<http://www.w3.org/2000/01/rdf-schema#subClassOf> ex:Person .')]
    value["abox"] = rdf("regest.ttl",
        '<https://example.test/anna> a <https://example.test/Petitioner> .')
    report = check()
    require(
        report["blocking"] and report["shacl"]["status"] == "failed",
        "Subclass instances must still meet their parent class's data requirements.",
    )
    print("PASS: subclass data still receives parent-class SHACL checks")

    value["shapes"] = rdf("shapes.ttl", value["shapes"]["content"] + '\n'
        'ex:Policy sh:entailment <http://www.w3.org/ns/entailment/RDFS> .')
    report = check()
    require(
        report["blocking"] and report["shape_syntax"]["status"] == "failed",
        "Unsupported required inference must not silently pass.",
    )
    print("PASS: unsupported required SHACL inference is rejected")
    print(
        "Local backend checks passed. No model call, publication or historical approval occurred."
    )


if __name__ == "__main__":
    with requests.Session() as client:
        verify(client)
