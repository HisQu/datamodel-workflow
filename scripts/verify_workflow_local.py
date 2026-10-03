"""Exercise the actual local checker and thread read API without paid model calls.

Uses the existing isolated local reviewer. Nothing is published or accepted; the
small fictional RDF example is intentionally independent of the Core baseline.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path
from typing import Any

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.local_wp2 import API
from scripts.verify_wp2_local import request, require
from scripts.verify_wp3_local import login

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.datamodel.validation.datasets import (
    DatasetMember,
    dataset_manifest_sha256,
)
from datamodel_workflow.datamodel.validation.models import RdfInput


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


def integration_example() -> dict[str, Any]:
    """Two fictional source records disagree under an explicit single-name shape."""
    members: list[DatasetMember] = []
    payloads: list[dict[str, Any]] = []
    for member_id, name in (("report/a", "Anna"), ("report/b", "Anne")):
        text = f"The recorded name is {name}."
        source = document_reference(
            project_id="synthetic",
            corpus_id="reports",
            document_id=member_id,
            revision="source:1",
            text=text,
        )
        graph = rdf(
            member_id + ".ttl",
            "<https://example.test/anna> a "
            f'<https://example.test/Person> ; <https://example.test/name> "{name}" .',
        )
        member = DatasetMember(
            member_id,
            "artifact:1",
            source,
            RdfInput(graph["path"], graph["content"].encode(), graph["sha256"]),
        )
        members.append(member)
        payloads.append(
            {
                "member_id": member_id,
                "revision": member.revision,
                "source": source.model_dump(mode="json"),
                "rdf": graph,
            }
        )
    contract = candidate()
    del contract["abox"]
    contract["cqs"] = []
    contract["policy"] = {"scope": "corpus", "require_shapes": True}
    contract["shapes"] = rdf(
        "shapes.ttl",
        contract["shapes"]["content"].replace(
            "sh:minCount 1",
            "sh:minCount 1 ; sh:maxCount 1",
        ),
    )
    return {
        "project_id": "synthetic",
        "corpus_id": "reports",
        "contract": contract,
        "snapshot": {
            "revision": "local-example:1",
            "manifest_sha256": dataset_manifest_sha256(members[:1]),
            "members": payloads[:1],
        },
        "changes": [
            {"kind": "add", "member_id": members[1].member_id, "member": payloads[1]}
        ],
    }


def verify_integration(session: requests.Session) -> None:
    value = integration_example()
    first = value["snapshot"]["members"][0]
    second = value["changes"][0]["member"]
    for member in (first, second):
        individual = request(
            session,
            "POST",
            "/api/validation/check",
            json={**value["contract"], "abox": member["rdf"]},
        )
        require(
            individual["report"]["shacl"]["status"] == "passed",
            "Each fictional record should pass its own SHACL check.",
        )

    def check() -> dict[str, Any]:
        result: dict[str, Any] = request(
            session,
            "POST",
            "/api/validation/integration/check",
            json=value,
        )
        require(
            result["release_eligible"] is False
            and result["source_trust"] == "client_supplied_unverified",
            "Draft integration must not confer publication authority.",
        )
        return result

    combined = check()
    require(
        combined["report"]["shacl"]["status"] == "failed",
        "Together the two conflicting names must fail the single-name shape.",
    )
    require(
        check()["check_sha256"] == combined["check_sha256"],
        "Identical integration checks must have the same identity.",
    )
    print(
        "PASS: individually valid records fail the combined SHACL check; replay is stable"
    )

    # Removing a member from the supplied reference dataset is a preview only.
    value["snapshot"] = {
        "revision": "local-example:2",
        "manifest_sha256": combined["composition"]["manifest_sha256"],
        "members": [first, second],
    }
    expected = next(
        member["member_sha256"]
        for member in combined["composition"]["members"]
        if member["member_id"] == "report/b"
    )
    value["changes"] = [
        {"kind": "remove", "member_id": "report/b", "expected_member_sha256": expected}
    ]
    require(
        check()["report"]["shacl"]["status"] == "passed",
        "Previewing removal of the conflicting member should pass.",
    )
    value["changes"][0]["expected_member_sha256"] = "0" * 64
    request(
        session, "POST", "/api/validation/integration/check", expected=422, json=value
    )
    print(
        "PASS: removal preview resolves conflict; stale member fingerprint is rejected"
    )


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
        "@prefix ex: <https://example.test/> . ex:anna a ex:Person ; "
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
    value["modules"] = [
        rdf(
            "example.ttl",
            ontology + "\n"
            'ex:anna a owl:NamedIndividual, ex:Person ; ex:name "Ontology example" .',
        )
    ]
    report = check()
    require(
        report["blocking"] and report["shacl"]["status"] == "failed",
        "An ontology example must not supply a missing value in integrated data.",
    )
    print("PASS: ontology examples cannot conceal missing source data")

    value["modules"] = [
        rdf(
            "example.ttl",
            ontology + "\n"
            "ex:Petitioner a owl:Class ; "
            "<http://www.w3.org/2000/01/rdf-schema#subClassOf> ex:Person .",
        )
    ]
    value["abox"] = rdf(
        "regest.ttl",
        "<https://example.test/anna> a <https://example.test/Petitioner> .",
    )
    report = check()
    require(
        report["blocking"] and report["shacl"]["status"] == "failed",
        "Subclass instances must still meet their parent class's data requirements.",
    )
    print("PASS: subclass data still receives parent-class SHACL checks")

    value["shapes"] = rdf(
        "shapes.ttl",
        value["shapes"]["content"] + "\n"
        "ex:Policy sh:entailment <http://www.w3.org/ns/entailment/RDFS> .",
    )
    report = check()
    require(
        report["blocking"] and report["shape_syntax"]["status"] == "failed",
        "Unsupported required inference must not silently pass.",
    )
    print("PASS: unsupported required SHACL inference is rejected")
    verify_integration(session)
    print(
        "Local backend checks passed. No model call, publication or historical approval occurred."
    )


if __name__ == "__main__":
    with requests.Session() as client:
        verify(client)
