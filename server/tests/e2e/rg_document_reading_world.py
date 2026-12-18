"""Two seeded RG vitae, accepted, for the walks of DMW's own document reader.

Stage the worked examples' own text and project their anchored RDF into sandbox accepted
results. The project binds RG's view item, as RG does; `generic_document_reading_world` stages
the same vitae without it, so they read in DMW's generic view (document-view.md DV-5). No live
data, LLM or connector is needed.
"""

from __future__ import annotations

import json
from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Final

from rdflib import Graph

from dmw.accounts import ProjectRole
from dmw.api.resources import ApplicationResources
from dmw.data import CurationDecisionKind, InstanceDataFacts, RecordedEvidence, RecordedStatement
from dmw.kernel.ids import UserId
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from tests.api.test_pinned_library_reads import _merged
from tests.api.test_role_item_reads import _created
from tests.content.mongo_support import SETUP_TOKEN
from tests.data.knowledge.fictional_facts import agent_facts
from tests.e2e.sandbox_cast import ADA, KONRAD
from tests.e2e.sandbox_seed import (
    Membership,
    Seed,
    approved_member,
    first_administrator,
    staged_in_process,
    text_at,
)
from tests.seed.rg_worked_examples import WORKED_EXAMPLES, worked_example
from tests.seeding.in_process import TestClientTransport
from tests.support import at, each

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from dmw.seeding import ProcessSeed
    from tests.e2e.sandbox_seed import Account
    from tests.seed.rg_worked_examples import WorkedExample

RG: Final = Path(__file__).resolve().parents[2] / "seed/rg"
KEYS: Final = {
    "rg-iii-01482-johannes-zadelman": "10301482",
    "rg-vi-02029-henricus-sculteti": "10602029",
}
"""Each worked example's RG key; the walk names their pages `document` and `second_document`."""


def _recorded(
    example: WorkedExample, segments: tuple[tuple[str, int], ...]
) -> tuple[RecordedStatement, ...]:
    """The example's statements as accepted, each span on its part's segment of the document."""
    statements = []
    for recorded in example.statements:
        data = Graph()
        for triple in recorded.triples:
            data.add(triple)
        statements.append(
            RecordedStatement(
                triples=tuple(sorted(data.serialize(format="nt").splitlines())),
                evidence=tuple(
                    RecordedEvidence(
                        segment=segments[part][0],
                        start=segments[part][1] + start,
                        end=segments[part][1] + end,
                        quote=example.texts[part][start:end],
                    )
                    for part, start, end in recorded.spans
                ),
                note="",
            )
        )
    return tuple(statements)


def worked_examples_corpus(seed: ProcessSeed) -> ProcessSeed:
    """The RG seed with the two worked vitae as its whole corpus, under their RG keys, and no
    RG_data source: what a load needs without RG_data."""
    assert seed.corpus is not None
    records = "".join(
        compact_json_text(
            {"key": KEYS[name], "text": "\n".join(worked_example(name).texts), "metadata": {}}
        )
        + "\n"
        for name in WORKED_EXAMPLES
    )
    corpus = replace(seed.corpus, source=None, documents_json_lines=records.encode())
    return replace(seed, corpus=corpus, recorded_documents=())


def stage(client: TestClient, *, with_view: bool = True) -> Seed:
    """RG's ontology modules and the two worked vitae, accepted; RG's view item bound if
    `with_view`."""
    api = DmwApiClient(TestClientTransport(client))
    ada = first_administrator(api, ADA, SETUP_TOKEN)
    user = api.log_in(ada.person.email, ada.password)
    assert client.portal is not None
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)

    examples = {name: worked_example(name) for name in WORKED_EXAMPLES}
    texts = {name: "\n".join(example.texts) for name, example in examples.items()}
    shipped = worked_examples_corpus(read_process_seed(RG, without_saved_runs=True))
    items = tuple(item for item in shipped.items if item.kind.value == "ontology_module")
    subset = replace(
        shipped,
        layers=(replace(shipped.layers[0], items=items),),
        curated_kinds=frozenset(item.kind for item in items),
        history=(),
        libraries=(),
        retired=(),
        retired_runs=(),
        hosted_sources=(),
    )
    report = seed_processes(api, subset, project_name="RG", user=user)
    assert report.corpus is not None
    version = report.corpus.corpus_version
    corpus_path = f"/corpora/{report.corpus.corpus_id}/versions/{version.split('@')[1]}"
    if with_view:
        _bind_view(client, _signed_in(client, ada), report.project_id, ada)
    documents = {}
    for entry in each(api.json("GET", f"{corpus_path}/documents"), "documents"):
        document = text_at(entry, "reference")
        segments = tuple(
            each(api.json("GET", f"/content/documents/{document}"), "segments", "children")
        )
        bounds = [(int(str(at(s, "start"))), int(str(at(s, "end")))) for s in segments]
        (name,) = (
            name
            for name, example in examples.items()
            if [texts[name][start:end] for start, end in bounds] == list(example.texts)
        )
        on = tuple(
            (f"{document}#{text_at(segment, 'path')}", start)
            for segment, (start, _) in zip(segments, bounds, strict=True)
        )
        _accept(
            client,
            resources,
            api,
            project=report.project_id,
            version=version,
            document=document,
            ada=ada,
            statements=_recorded(examples[name], on),
            entry=7 + WORKED_EXAMPLES.index(name),
        )
        documents[name] = document
    reader = approved_member(api, KONRAD, Membership(report.project_id, ProjectRole.CONTRIBUTOR))
    first, second = (f"/documents/{documents[name]}" for name in WORKED_EXAMPLES)
    return Seed({"historian": reader}, {"document": first, "second_document": second})


def _accept(
    client: TestClient,
    resources: ApplicationResources,
    api: DmwApiClient,
    *,
    project: str,
    version: str,
    document: str,
    ada: Account,
    statements: tuple[RecordedStatement, ...],
    entry: int,
) -> None:
    model = api.project_content(project).latest_version
    sample = agent_facts(output_entry=entry)
    facts = sample.model_copy(
        update={
            "project_id": project,
            "document": document,
            "annotations": (),
            "labels": (),
            "label_list": None,
            "instance_data": InstanceDataFacts(model=model, statements=statements),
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
    extractions = resources.knowledge.extractions
    assert client.portal is not None
    client.portal.call(extractions.record, facts)
    client.portal.call(
        partial(
            extractions.decide,
            facts.source,
            kind=CurationDecisionKind.ACCEPT,
            comment="Seeded RG worked example",
            curator=UserId.parse(ada.user_id),
        )
    )


def _bind_view(client: TestClient, headers: dict[str, str], project: str, ada: Account) -> None:
    """RG's own document view, bound as the RG project binds it, so its results read as RG's
    do. The rest of RG's bindings name items this world leaves out."""
    view = json.loads((RG / "items/artifacts/abox-view.json").read_bytes())
    shown = {"name": view["name"], "schema": view["schema"], "content": view["content"]}
    merged = _merged(client, headers, project, ada.user_id, [_created(shown)])
    reference = text_at(each(merged, "items")[0], "new")
    roles: JsonValue = {"abox_view": reference.split("@")[0]}
    bindings: dict[str, JsonValue] = {
        "name": "RG bindings",
        "schema": "dmw-bindings/1",
        "content": {"module": "project", "libraries": {}, "roles": roles},
    }
    _merged(client, headers, project, ada.user_id, [_created(bindings)])


def _signed_in(client: TestClient, ada: Account) -> dict[str, str]:
    session = client.post(
        "/api/accounts/sessions",
        json={"email": ada.person.email, "password": ada.password, "transport": "bearer"},
    )
    assert session.status_code == 201, session.text
    return {"Authorization": f"Bearer {session.json()['session_token']}"}


if __name__ == "__main__":
    raise SystemExit(staged_in_process(stage))
