"""A fictional RG entry for the walk of the regest view's entity marks (issue #256).

Its accepted result has the shapes RG's extraction writes: a person and a benefice each with an
`fco:ExplicitMention` reaching it through `fco:refersToEntityAttestation` and
`fco:attestsEntity`; an institution and a place with an attestation on their words but no mention
(a result of 27 Nov 16:00 had attestations and no mentions); and one claim, a provision with
its participation. Each statement stands on its own words. RG's ontology modules and view item
are the seed's (`rg_document_reading_world`). No live data, LLM or connector; fictional people,
places and texts only.

    python -m tests.e2e.rg_entity_words_world --sandbox-stage
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import partial
from typing import TYPE_CHECKING, Final

from dmw.api.resources import ApplicationResources
from dmw.data import (
    CurationDecisionKind,
    InstanceDataFacts,
    RecordedEvidence,
    RecordedStatement,
)
from dmw.kernel.ids import UserId
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from tests.content.mongo_support import SETUP_TOKEN
from tests.data.knowledge.fictional_facts import agent_facts
from tests.e2e.rg_document_reading_world import RG, _bind_view, _signed_in
from tests.e2e.sandbox_cast import ADA
from tests.e2e.sandbox_seed import (
    Account,
    Seed,
    first_administrator,
    staged_in_process,
    text_at,
)
from tests.seeding.in_process import TestClientTransport
from tests.support import at, each

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

    from dmw.kernel.refs import ThreadEntryRef

HEAD: Final = "Ortwin Fabelmann cler. Sonstwo dioc."
REGEST: Final = "Ortwin prov. de vic. in eccl. Nirgendburg. vac. p. o. Henrici Ungenannt"
FCO: Final = "https://hisqu.de/fco#"
RGO: Final = "https://hisqu.de/rgo#"
TYPE: Final = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
LABEL: Final = "http://www.w3.org/2000/01/rdf-schema#label"
ENTRY: Final = 7


def _iri(name: str) -> str:
    return f"<{name}>" if name.startswith("http") else f"<https://example.invalid/rgi/{name}>"


def _fact(subject: str, predicate: str, value: str) -> str:
    return f"{_iri(subject)} {_iri(predicate)} {_iri(value)} ."


def _said(subject: str, predicate: str, text: str) -> str:
    return f'{_iri(subject)} {_iri(predicate)} "{text}" .'


def _attested(n: int, entity: str, text: str) -> tuple[str, ...]:
    """An attestation of `entity` in `text`, naming its text as RG's do."""
    attestation = f"attestation{n}"
    return (
        _fact(attestation, TYPE, f"{FCO}EntityAttestation"),
        _fact(attestation, f"{FCO}attestsEntity", entity),
        _fact(attestation, f"{FCO}hasSource", text),
        _fact(attestation, f"{FCO}hasCoherenceContext", "vita"),
    )


def _mentioned(n: int, entity: str, text: str, words: str) -> tuple[str, ...]:
    """A mention of `entity` and its attestation in one statement."""
    mention = f"mention{n}"
    return (
        _fact(mention, TYPE, f"{FCO}ExplicitMention"),
        _fact(mention, f"{FCO}hasSource", text),
        _fact(mention, f"{FCO}hasCoherenceContext", "vita"),
        _fact(mention, f"{FCO}refersToEntityAttestation", f"attestation{n}"),
        _said(mention, f"{FCO}surfaceForm", words),
        *_attested(n, entity, text),
    )


def _statements(head: tuple[str, int], regest: tuple[str, int]) -> tuple[RecordedStatement, ...]:
    """The accepted result: the texts, the entities each on its words, and the provision."""

    def on(segment: tuple[str, int], text: str, words: str) -> tuple[RecordedEvidence, ...]:
        start = segment[1] + text.index(words)
        return (
            RecordedEvidence(segment=segment[0], start=start, end=start + len(words), quote=words),
        )

    benefice, institution, place = (
        "vic. in eccl. Nirgendburg.",
        "eccl. Nirgendburg.",
        "Nirgendburg.",
    )
    shaped = (
        ((_fact("head", TYPE, f"{RGO}PetitionerVitaHead"),), on(head, HEAD, HEAD)),
        ((_fact("regest1", TYPE, f"{RGO}Regesta"),), on(regest, REGEST, REGEST)),
        (
            (_fact("vita", TYPE, f"{RGO}PetitionerVita"), _said("vita", LABEL, "Ortwin Fabelmann")),
            on(head, HEAD, HEAD),
        ),
        (
            (
                *_mentioned(1, "ortwin", "head", "Ortwin Fabelmann"),
                _fact("ortwin", TYPE, f"{FCO}Person"),
                _said("ortwin", LABEL, "Ortwin Fabelmann"),
            ),
            on(head, HEAD, "Ortwin Fabelmann"),
        ),
        (
            (
                *_mentioned(2, "vicarage", "regest1", benefice),
                _fact("vicarage", TYPE, f"{RGO}Benefice"),
                _fact("vicarage", f"{RGO}attachedToInstitution", "church"),
            ),
            on(regest, REGEST, benefice),
        ),
        (
            (
                *_attested(3, "church", "regest1"),
                _fact("church", TYPE, f"{FCO}Institution"),
                _fact("church", f"{RGO}locatedIn", "burg"),
            ),
            on(regest, REGEST, institution),
        ),
        (
            (
                *_attested(4, "burg", "regest1"),
                _fact("burg", TYPE, f"{FCO}Place"),
                _said("burg", LABEL, "Nirgendburg"),
            ),
            on(regest, REGEST, place),
        ),
        (
            (
                _fact("factoid5", TYPE, f"{FCO}Factoid"),
                _fact("factoid5", f"{FCO}assertsEvent", "provision5"),
                _fact("provision5", TYPE, f"{RGO}ProvisionEvent"),
                _fact("provision5", f"{FCO}hasParticipation", "participation5"),
                _fact("participation5", f"{FCO}participatingActor", "ortwin"),
                _fact("participation5", f"{FCO}inRole", "vicarage"),
            ),
            on(regest, REGEST, f"prov. de {benefice}"),
        ),
    )
    return tuple(
        RecordedStatement(triples=tuple(sorted(triples)), evidence=evidence, note="")
        for triples, evidence in shaped
    )


@dataclass(frozen=True, slots=True)
class RecordedEntry:
    """The RG project with the fictional entry's result recorded, proposed and not decided."""

    api: DmwApiClient
    administrator: Account
    project_id: str
    document: str
    result: str
    """The result's key, as a reading round names it."""
    source: ThreadEntryRef
    """The thread entry that recorded it, as a curation decision names it."""


def recorded(client: TestClient) -> RecordedEntry:
    """RG's ontology modules and view, the fictional entry, and its result, recorded."""
    api = DmwApiClient(TestClientTransport(client))
    ada = first_administrator(api, ADA, SETUP_TOKEN)
    user = api.log_in(ada.person.email, ada.password)
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    shipped = read_process_seed(RG, without_saved_runs=True)
    items = tuple(item for item in shipped.items if item.kind.value == "ontology_module")
    assert shipped.corpus is not None
    record = compact_json_text({"key": "10999999", "text": f"{HEAD}\n{REGEST}", "metadata": {}})
    subset = replace(
        shipped,
        corpus=replace(shipped.corpus, source=None, documents_json_lines=f"{record}\n".encode()),
        layers=(replace(shipped.layers[0], items=items),),
        curated_kinds=frozenset(item.kind for item in items),
        history=(),
        libraries=(),
        retired=(),
        retired_runs=(),
        hosted_sources=(),
        recorded_documents=(),
    )
    report = seed_processes(api, subset, project_name="RG", user=user)
    assert report.corpus is not None
    version = report.corpus.corpus_version
    _bind_view(client, _signed_in(client, ada), report.project_id, ada)
    listed = api.json(
        "GET", f"/corpora/{report.corpus.corpus_id}/versions/{version.split('@')[1]}/documents"
    )
    (document,) = (text_at(entry, "reference") for entry in each(listed, "documents"))
    head, regest = (
        (f"{document}#{text_at(segment, 'path')}", int(str(at(segment, "start"))))
        for segment in each(
            api.json("GET", f"/content/documents/{document}"), "segments", "children"
        )
    )
    model = api.project_content(report.project_id).latest_version
    sample = agent_facts(output_entry=ENTRY)
    facts = sample.model_copy(
        update={
            "project_id": report.project_id,
            "document": document,
            "annotations": (),
            "labels": (),
            "label_list": None,
            "instance_data": InstanceDataFacts(model=model, statements=_statements(head, regest)),
            "generation": sample.generation.model_copy(
                update={
                    "host": ada.user_id,
                    "subject": document,
                    "content_version": model,
                    "corpus_version": version,
                    "references_read": (document,),
                }
            ),
        }
    )
    assert client.portal is not None
    client.portal.call(partial(resources.knowledge.extractions.record, facts))
    return RecordedEntry(api, ada, report.project_id, document, str(facts.key), facts.source)


def stage(client: TestClient) -> Seed:
    """The recorded entry, its result accepted, so the Documents page draws it: what that page
    shows by default."""
    entry = recorded(client)
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    client.portal.call(
        partial(
            resources.knowledge.extractions.decide,
            entry.source,
            kind=CurationDecisionKind.ACCEPT,
            comment="Fictional RG entry for the entity marks walk",
            curator=UserId.parse(entry.administrator.user_id),
        )
    )
    return Seed(
        {"administrator": entry.administrator}, {"document": f"/documents/{entry.document}"}
    )


if __name__ == "__main__":
    raise SystemExit(staged_in_process(stage))
