"""A reading round to rehearse a validation study in the browser (knowledge-data.md, "As built:
reading rounds"), staged for `just sandbox walk` (`walks/reading-round.json`).

    python -m tests.e2e.reading_round_world --sandbox-stage

Two fictional register entries: Ortwin's vita (a head and two regests) and Berta's (a head and
one). Three results of instance data are recorded, proposed and never decided, as a frozen
extraction run leaves them: one per regest, and some of their statements hold errors planted
on purpose (a wrong date, an office the text does not give, a wrong amount, a wrong kind of
event), so readers have something to refuse. The project has two label lists: the workshop's
error types (M1 to M4, E1 to E4, C1 to C8 and X0) and its completeness classes (O1 to O5). Ada
Fictional, the administrator, curates the project's knowledge data and opens a blind round
through the API over three documents: Ortwin's first regest, Berta's regest, and Ortwin's vita
assembled from both of his regests. Rita, Clara and Theo read in it; they are the project's
Readers. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import timedelta
from functools import partial
from typing import TYPE_CHECKING, Final

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF, RDFS

from dmw.accounts import ProjectRole
from dmw.api.resources import ApplicationResources
from dmw.content.public.project import OntologyModuleContent
from dmw.data import (
    KNOWLEDGE_DATA_CURATION_KIND,
    InstanceDataFacts,
    RecordedEvidence,
    RecordedStatement,
)
from dmw.kernel.instance_iris import LOCAL_ENTITY_NAMESPACE
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient
from tests.api.project_groups import curate_kind
from tests.api.test_pinned_library_reads import _merged
from tests.api.threads_setup import EMAIL, PASSWORD, _ok, build_api_world
from tests.data.knowledge.fictional_facts import agent_facts
from tests.e2e.reading_round_labels import ERROR_TYPES, GERMAN, GERMAN_LIST_NAMES, SLOT_TYPES
from tests.e2e.sandbox_cast import CLARA, RITA, THEO
from tests.e2e.sandbox_seed import (
    Account,
    Membership,
    Seed,
    administrator,
    approved_member,
    staged_in_process,
    text_at,
)
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.seeding.in_process import TestClientTransport
from tests.support import at, each, facts_of

if TYPE_CHECKING:
    from collections.abc import Callable

    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

ORTWIN: Final = (
    "Ortwin Fabelmann, cleric of the diocese of Nirgendwo.\n"
    "1. Asks for the parish church of Sonstwo, vacant by the death of Konrad Beispiel; "
    "granted, 12 May 1468.\n"
    "2. Pays 30 florins for the annates of the parish church of Sonstwo, 3 June 1468."
)
BERTA: Final = (
    "Berta Erfunden, nun of Irgendwo.\n"
    "1. Obtains a dispensation to hold an office in the monastery of Irgendwo, 4 April 1470."
)

MODEL: Final = OntologyModuleContent(
    kind="ontology_module",
    name="Fictional register entries",
    turtle=PREFIXES
    + """
ex:Entity a owl:Class ; rdfs:label "Entity"@en , "Entität"@de .
ex:Act a owl:Class ; rdfs:label "Act or state"@en , "Akt oder Zustand"@de .
ex:Person a owl:Class ; rdfs:label "Person"@en , "Person"@de ; rdfs:subClassOf ex:Entity .
ex:Petition a owl:Class ; rdfs:label "Petition"@en , "Supplik"@de ; rdfs:subClassOf ex:Act .
ex:Dispensation a owl:Class ; rdfs:label "Dispensation"@en , "Dispens"@de ;
    rdfs:subClassOf ex:Act .
ex:Benefice a owl:Class ; rdfs:label "Benefice"@en , "Pfründe"@de ; rdfs:subClassOf ex:Entity .
ex:Diocese a owl:Class ; rdfs:label "Diocese"@en , "Diözese"@de ; rdfs:subClassOf ex:Entity .
ex:Payment a owl:Class ; rdfs:label "Payment"@en , "Zahlung"@de ; rdfs:subClassOf ex:Act .
ex:name a owl:DatatypeProperty ; rdfs:label "name"@en , "Name"@de ; rdfs:domain ex:Person .
ex:office a owl:DatatypeProperty ; rdfs:label "office"@en , "Amt"@de ; rdfs:domain ex:Person .
ex:petitioner a owl:ObjectProperty ; rdfs:label "petitioner"@en , "Bittsteller"@de ;
    rdfs:range ex:Person .
ex:benefice a owl:ObjectProperty ; rdfs:label "benefice"@en , "Pfründe"@de ;
    rdfs:range ex:Benefice .
ex:place a owl:DatatypeProperty ; rdfs:label "place"@en , "Ort"@de .
ex:diocese a owl:ObjectProperty ; rdfs:label "diocese"@en , "Diözese"@de ; rdfs:range ex:Diocese .
ex:date a owl:DatatypeProperty ; rdfs:label "date"@en , "Datum"@de .
ex:payer a owl:ObjectProperty ; rdfs:label "payer"@en , "Zahler"@de ; rdfs:range ex:Person .
ex:amount a owl:DatatypeProperty ; rdfs:label "amount"@en , "Betrag"@de ;
    rdfs:domain ex:Payment .
""",
)

EX: Final = Namespace(FICTIONAL_NAMESPACE)
ENTITY: Final = Namespace(LOCAL_ENTITY_NAMESPACE)

type Triple = tuple[URIRef, URIRef, URIRef | Literal]
type Said = tuple[str, str, tuple[Triple, ...]]
"""A statement: the segment path its words are in, the words, and its triples."""


def _person(local: str, name: str, *more: Triple) -> tuple[Triple, ...]:
    return ((ENTITY[local], RDF.type, EX.Person), (ENTITY[local], EX.name, Literal(name)), *more)


ORTWIN_FIRST: Final[tuple[Said, ...]] = (
    (
        "head",
        "Ortwin Fabelmann",
        _person("ortwin", "Ortwin Fabelmann", (ENTITY.ortwin, EX.diocese, ENTITY.nirgendwo)),
    ),
    (
        "subentry.1",
        "Asks for",
        (
            (ENTITY.petition, RDF.type, EX.Petition),
            (ENTITY.petition, EX.petitioner, ENTITY.ortwin),
        ),
    ),
    (
        "subentry.1",
        "the parish church of Sonstwo",
        (
            (ENTITY.petition, EX.benefice, ENTITY.church),
            (ENTITY.church, RDF.type, EX.Benefice),
            (ENTITY.church, EX.place, Literal("Sonstwo")),
        ),
    ),
    (
        "subentry.1",
        "Konrad Beispiel",
        _person("konrad", "Konrad Beispiel", (ENTITY.konrad, EX.office, Literal("bishop"))),
    ),
    # Planted: the text gives 12 May (C5).
    ("subentry.1", "12 May 1468", ((ENTITY.petition, EX.date, Literal("1468-05-21")),)),
    # Only types and names the diocese Ortwin's card gives as a value: the regest view shows it on
    # that card, with no card of its own, and the round still counts it (C-B29).
    (
        "head",
        "Nirgendwo",
        (
            (ENTITY.nirgendwo, RDF.type, EX.Diocese),
            (ENTITY.nirgendwo, RDFS.label, Literal("Nirgendwo")),
        ),
    ),
)
"""Planted above: Konrad's office (C7, the text gives none) and the date (C5)."""
ORTWIN_SECOND: Final[tuple[Said, ...]] = (
    (
        "subentry.2",
        "Pays",
        ((ENTITY.payment, RDF.type, EX.Payment), (ENTITY.payment, EX.payer, ENTITY.ortwin)),
    ),
    ("subentry.2", "30 florins", ((ENTITY.payment, EX.amount, Literal("300 florins")),)),
    ("subentry.2", "3 June 1468", ((ENTITY.payment, EX.date, Literal("1468-06-03")),)),
)
"""Planted: the amount (C5, the text gives 30)."""
BERTA_FIRST: Final[tuple[Said, ...]] = (
    ("head", "Berta Erfunden", _person("berta", "Berta Erfunden")),
    (
        "subentry.1",
        "Obtains a dispensation",
        ((ENTITY.grant, RDF.type, EX.Petition), (ENTITY.grant, EX.petitioner, ENTITY.berta)),
    ),
    ("subentry.1", "4 April 1470", ((ENTITY.grant, EX.date, Literal("1470-04-04")),)),
)
"""Planted: a dispensation typed as a petition (C1). Not stated at all: that she is a nun,
and the monastery of Irgendwo (missing items)."""


@dataclass(frozen=True, slots=True)
class _Document:
    reference: str
    text: str
    segments: dict[str, int]
    """Each segment path's start in the document's text."""


def _documents(world: ApiWorld) -> tuple[str, dict[str, _Document]]:
    """Berta's entry added beside Ortwin's (`build_api_world`'s one): the corpus version, and
    both documents by their key."""
    client, headers = world.client, world.headers
    corpus_id, _, head = str(
        at(facts_of(world.thread_body), "bindings", "corpus_version")
    ).partition("@")
    imported = _ok(
        client.post(
            f"/api/corpora/{corpus_id}/imports",
            json={
                "mode": "upsert",
                "expected_version": head,
                "segmentation": None,
                "documents": [{"key": "2/1", "text": BERTA, "metadata": {}}],
            },
            headers=headers,
        )
    )
    version = str(imported["version"])
    listing = _ok(
        client.get(
            f"/api/corpora/{corpus_id}/versions/{version.split('@')[1]}/documents", headers=headers
        )
    )
    documents: dict[str, _Document] = {}
    for entry in each(listing, "documents"):
        reference = text_at(entry, "reference")
        read = _ok(client.get(f"/api/content/documents/{reference}", headers=headers))
        segments = {
            text_at(segment, "path"): int(str(at(segment, "start")))
            for segment in each(read, "segments", "children")
        }
        name = {"1/1": "ortwin", "2/1": "berta"}[text_at(read, "key")]
        documents[name] = _Document(reference, text_at(read, "text"), segments)
    assert set(documents) == {"ortwin", "berta"}, documents
    return version, documents


def _statements(document: _Document, said: tuple[Said, ...]) -> tuple[RecordedStatement, ...]:
    recorded = []
    for path, words, triples in said:
        start = document.text.index(words, document.segments[path])
        graph = Graph()
        for triple in triples:
            graph.add(triple)
        recorded.append(
            RecordedStatement(
                triples=tuple(sorted(graph.serialize(format="nt").splitlines())),
                evidence=(
                    RecordedEvidence(
                        segment=f"{document.reference}#{path}",
                        start=start,
                        end=start + len(words),
                        quote=words,
                    ),
                ),
                note="",
            )
        )
    return tuple(recorded)


def _record(
    client: TestClient,
    world: ApiWorld,
    *,
    corpus_version: str,
    document: _Document,
    said: tuple[Said, ...],
    entry: int,
    entity_root: str | None = None,
    run: dict[str, JsonValue] | None = None,
    days_later: int = 0,
) -> str:
    """One proposed result of instance data about one regest, recorded as an agent's turn
    records it; its key. `run`, a Run's body, records it in that Run, under its Workflow;
    without it, in a fictional Run nobody can open. `days_later` records it that much after
    the sample's time."""
    bindings = at(facts_of(world.thread_body), "bindings")
    model = text_at(bindings, "content_version")
    host = text_at(
        _ok(client.get("/api/accounts/sessions/current", headers=world.headers)), "user", "id"
    )
    sample = agent_facts(output_entry=entry)
    regest = next(path for path, _, _ in said if path != "head")
    in_run: dict[str, str] = {}
    if run is not None:
        in_run = {
            "thread_id": str(run["thread_id"]),
            "workflow": text_at(facts_of(run), "projection", "workflow", "reference"),
        }
    facts = sample.model_copy(
        update={
            "project_id": world.project_id,
            "thread_id": in_run.get("thread_id", sample.thread_id),
            "recorded_at": sample.recorded_at + timedelta(days=days_later),
            "document": document.reference,
            "annotations": (),
            "labels": (),
            "label_list": None,
            "instance_data": InstanceDataFacts(
                model=model, entity_root=entity_root, statements=_statements(document, said)
            ),
            "generation": sample.generation.model_copy(
                update={
                    "host": host,
                    **({"workflow": in_run["workflow"]} if "workflow" in in_run else {}),
                    # The regest its Run was about, as a regest's Run records it.
                    "subject": f"{document.reference}#{regest}",
                    "content_version": model,
                    "corpus_version": corpus_version,
                    "references_read": (document.reference,),
                }
            ),
        }
    )
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    client.portal.call(partial(resources.knowledge.extractions.record, facts))
    return str(facts.key)


def _label_list(
    name: str,
    labels: tuple[tuple[str, str, str, str], ...],
    terms: Callable[[str], list[JsonValue]] = lambda _: [],
) -> dict[str, JsonValue]:
    german = {key: GERMAN[key] for key, *_ in labels}
    translation: dict[str, JsonValue] = {
        "name": GERMAN_LIST_NAMES[name],
        "description": "",
        "label_names": {key: texts[0] for key, texts in german.items()},
        "label_descriptions": {key: texts[1] for key, texts in german.items()},
        "label_guidelines": {key: texts[2] for key, texts in german.items()},
    }
    return {
        "operation": "create",
        "content": {
            "kind": "label_list",
            "name": name,
            "description": "",
            "labels": [
                {
                    "key": key,
                    "name": label,
                    "description": description,
                    "guidelines": guidelines,
                    "examples": [],
                    "ontology_terms": terms(key),
                }
                for key, label, description, guidelines in labels
            ],
            "translations": {"de": translation},
        },
    }


def _statement_class(client: TestClient, world: ApiWorld) -> str:
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    return resources.knowledge.extractions.statement_class(world.project_id)


def _attached(statement_class: str, key: str) -> list[JsonValue]:
    """What an error type attaches to, by its family (the owner, 14 Dec: "each error class can
    only be at their attached ones, and we have one other that always works"): M to the marked
    words, which every statement has (the project's statement class); E to an entity; C to an
    act or state; X0 to nothing, so it applies everywhere."""
    family = {"m": statement_class, "e": str(EX.Entity), "c": str(EX.Act)}
    return [family[key[0]]] if key[0] in family else []


@dataclass(frozen=True, slots=True)
class Prepared:
    """A project ready for a reading round: its documents' results and both label lists."""

    world: ApiWorld
    administrator: Account
    readers: dict[str, Account]
    corpus_version: str
    documents: dict[str, _Document]
    first: str
    """The result keys: Ortwin's first regest, his second, and Berta's."""
    second: str
    bertas: str
    error_types: str
    slot_types: str


def prepared(client: TestClient, *, in_its_run: bool = False) -> Prepared:
    """The world before its round. `in_its_run` records the results in the world's Run, so
    they name a Run its people can open."""
    world = build_api_world(client, model=(MODEL,), entry=ORTWIN)
    ada = administrator(world)
    corpus_version, documents = _documents(world)
    ortwin, berta = documents["ortwin"], documents["berta"]
    record = partial(
        _record,
        client,
        world,
        corpus_version=corpus_version,
        run=world.thread_body if in_its_run else None,
    )
    first = record(document=ortwin, said=ORTWIN_FIRST, entry=7)
    # Revision 0: the key is the entry, its lineage's first (Q-118 (b)).
    second = record(document=ortwin, said=ORTWIN_SECOND, entry=9, entity_root=first)
    bertas = record(document=berta, said=BERTA_FIRST, entry=11)
    errors, slots = (
        text_at(
            each(_merged(client, world.headers, world.project_id, ada.user_id, [edit]), "items")[0],
            "new",
        )
        for edit in (
            _label_list(
                "Error types", ERROR_TYPES, partial(_attached, _statement_class(client, world))
            ),
            _label_list("Slot types", SLOT_TYPES),
        )
    )
    curate_kind(client, world.headers, world.project_id, ada.user_id, KNOWLEDGE_DATA_CURATION_KIND)
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(EMAIL, PASSWORD)
    readers = {
        name: approved_member(api, person, Membership(world.project_id, ProjectRole.READER))
        for name, person in (("rita", RITA), ("clara", CLARA), ("theo", THEO))
    }
    return Prepared(
        world, ada, readers, corpus_version, documents, first, second, bertas, errors, slots
    )


def stage(client: TestClient) -> Seed:
    ready = prepared(client)
    world, readers = ready.world, ready.readers
    first, second = ready.first, ready.second
    opened = _ok(
        client.post(
            f"/api/projects/{world.project_id}/knowledge-data/reading-rounds",
            json={
                "title": "Pilot round: two regests and a vita",
                "annotators": [account.user_id for account in readers.values()],
                "documents": [
                    {"sources": [first]},
                    {"sources": [ready.bertas]},
                    {
                        "sources": [first, second],
                        "document": ready.documents["ortwin"].reference,
                        "assembled": True,
                    },
                ],
                "error_types": ready.error_types,
                "comment_required_for": ["x0"],
                "slot_types": ready.slot_types,
            },
            headers=world.headers,
        ),
        201,
    )
    round_id = text_at(opened, "round_id")
    pages = {"documents": "/documents", "round": f"/documents/reading-rounds/{round_id}"}
    pages |= {f"document-{n}": f"{pages['round']}/{n}" for n in (1, 2, 3)}
    pages["run"] = f"/threads/{world.thread_id}"
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the round
    return Seed({"administrator": ready.administrator, **readers}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(stage))
