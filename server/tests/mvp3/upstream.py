"""Invented Fabelbach register, its upstream Git history, and its editable RDF model."""

from __future__ import annotations

import shutil
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Final

from dmw.content.public.project import OntologyModuleContent, ShapesContent
from dmw.data import ResultKey
from dmw.kernel.checks import InferenceMode
from dmw.kernel.json_forms import compact_json_text, readable_json_bytes
from dmw.seeding import read_process_seed, seed_processes
from tests.api.library_extraction import WORKFLOW as EXTRACTION_FIXTURE
from tests.api.routes.data.test_instance_data_routes import PREFIX_LINES, _statement
from tests.api.routes.threads.test_threads_routes import MCP_HEADERS
from tests.content.corpus.test_corpus_lookup_routes import ADMINISTRATOR_EMAIL, PASSWORD
from tests.fictional_ontologies import PREFIXES
from tests.mvp3.live_stack import Result
from tests.source_control.live_git import commit_file, new_local_repository
from tests.support import at, each, waiting_request
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.seeding.process_seed import ProcessSeed
    from tests.mvp3.live_stack import RoundTrip

RG_SEED: Final = Path(__file__).resolve().parents[2] / "seed" / "rg"
MODEL_PREFIXES: Final = PREFIXES + "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"
ENTRIES_A: Final = {
    "1": "Fabelbach: Ortwin Fabelmann, cleric.\n"
    "1. Ortwin Fabelmann petitions in Sonstwo; granted on 5 March 1431.\n"
    "2. The register records an unchanged seal.",
    "2": "Fabelbach: Imma Erfunden, abbess.\n1. Requests protection in Anderswo.",
}
ENTRIES_B: Final = {
    **ENTRIES_A,
    "1": ENTRIES_A["1"].replace("5 March 1431", "7 March 1431"),
    "3": "Fabelbach: Balduin Nirgendmann, scribe.\n1. Copies a letter in Sonstwo.",
}
MODEL: Final = (
    OntologyModuleContent(
        kind="ontology_module",
        name="Fabelbach register model",
        turtle=MODEL_PREFIXES
        + """
ex:Person a owl:Class ; rdfs:label "Person"@en .
ex:Petition a owl:Class ; rdfs:label "Petition"@en .
ex:name a owl:DatatypeProperty ; rdfs:label "name"@en ; rdfs:domain ex:Person .
ex:petitioner a owl:ObjectProperty ; rdfs:label "petitioner"@en ;
    rdfs:domain ex:Petition ; rdfs:range ex:Person .
ex:grantedOn a owl:DatatypeProperty ; rdfs:label "granted on"@en ; rdfs:domain ex:Petition .
""",
    ),
    ShapesContent(
        kind="shapes",
        name="Editable Fabelbach people and petitions",
        inference=InferenceMode.NONE,
        turtle=MODEL_PREFIXES
        + """
ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ;
  sh:property [ sh:path ex:name ; sh:datatype xsd:string ; sh:minCount 1 ;
                sh:maxCount 1 ; sh:name "name" ] .
ex:PetitionShape a sh:NodeShape ; sh:targetClass ex:Petition ;
  sh:property [ sh:path ex:grantedOn ; sh:datatype xsd:date ; sh:minCount 0 ;
                sh:maxCount 1 ; sh:name "granted on" ] ,
              [ sh:path ex:petitioner ; sh:class ex:Person ; sh:minCount 1 ;
                sh:maxCount 1 ; sh:name "petitioner" ] .
""",
    ),
)


@dataclass(frozen=True)
class Upstream:
    directory: Path
    commit_a: str

    def advance(self) -> str:
        """B changes only entry 1's first subentry, adds 3, and preserves entry 2."""
        return commit_file(
            self.directory, "rg_json/rg1.json", compact_json_text(ENTRIES_B).encode()
        )


def create_upstream(directory: Path) -> Upstream:
    repository = new_local_repository(directory)
    (repository / "rg_json").mkdir()
    commit = commit_file(repository, "rg_json/rg1.json", compact_json_text(ENTRIES_A).encode())
    return Upstream(repository, commit)


def _rg_processes() -> ProcessSeed:
    """RG's shipped Workflows, steps and tools as a library of their own, for this fictional
    project to pin beside the DMW library: in RG they are the project's own items (F63)."""
    with TemporaryDirectory(prefix="dmw-rg-processes-") as folder:
        root = Path(folder)
        for kind in ("workflows", "steps", "tools"):
            shutil.copytree(RG_SEED / "items" / kind, root / "items" / kind)
        (root / "items" / "artifacts").mkdir()
        (root / "items" / "artifacts" / "bindings.json").write_bytes(
            readable_json_bytes(
                {
                    "content": {"libraries": {}, "module": "library", "roles": {}},
                    "derived_from": [],
                    "description": "Declares a fictional library of RG's processes.",
                    "format": "dmw-artifact/1",
                    "item_id": "01a17e05-0da3-7355-ba09-d050a2e53dac",
                    "media_type": "application/json",
                    "name": "Fictional RG processes bindings",
                    "schema": "dmw-bindings/1",
                }
            )
        )
        (root / "seed.json").write_bytes(
            readable_json_bytes(
                {
                    "format": "dmw-seed/2",
                    "items": ["items"],
                    "libraries": [{"project": "DMW library"}],
                }
            )
        )
        return read_process_seed(root)


def bind_library(state: RoundTrip) -> None:
    """Seed reviewed library history over HTTP and bind the project's fictional inputs."""
    api = state.seed_api
    user = api.log_in(ADMINISTRATOR_EMAIL, PASSWORD)
    shipped = read_process_seed(Path(__file__).parents[2] / "seed/library")
    # The extraction this round trip runs is a test fixture once the library retires it
    # (F158): its history builds it, and the test library keeps it (library_extraction.WORKFLOW).
    kept = tuple(entry for entry in shipped.retired if str(entry.item_id) != EXTRACTION_FIXTURE)
    library = seed_processes(
        api,
        replace(shipped, retired=kept),
        project_name="Fictional process library",
        user=user,
    )
    state.library_project_id = library.project_id
    state.library_version = api.project_content(library.project_id).latest_version
    # The source converter is RG's own process (F63); a project pins only libraries.
    rg = seed_processes(api, _rg_processes(), project_name="Fictional RG processes", user=user)
    rg_version = api.project_content(rg.project_id).latest_version
    workflows = {
        "update_source": (rg.project_id, "01a17e05-1203-77a8-9c68-728782c41f6d"),
        "extract": (library.project_id, EXTRACTION_FIXTURE),
        "correct": (library.project_id, "01a15ec0-9928-7280-ba3b-cedf2aabee48"),
    }
    for role, (project_id, item) in workflows.items():
        reference = api.item_reference(project_id, item)
        assert reference is not None
        state.library_references[role] = reference
    edits: list[JsonValue] = [
        {"operation": "create", "content": item.model_dump(mode="json")} for item in MODEL
    ]
    roles: dict[str, JsonValue] = {}
    for number, (role, text) in enumerate(
        (
            ("corpus_description", "Invented Fabelbach register entries."),
            ("annotation_guideline", "Extract only explicit evidenced facts."),
            ("ontology_conventions", "Use the pinned fictional model."),
        ),
        start=1,
    ):
        item_id = f"019a0000-0000-7000-8000-{number:012d}"
        roles[role] = item_id
        edits.append(
            {
                "operation": "create",
                "item_id": item_id,
                "content": {"kind": "prompt", "name": role, "text": text, "description": text},
            }
        )
    table_id = "019a0000-0000-7000-8000-000000000004"
    roles["abbreviation_table"] = table_id
    edits.append(
        {
            "operation": "create",
            "item_id": table_id,
            "content": {
                "kind": "artifact",
                "name": "Fictional abbreviations",
                "description": "Empty table.",
                "derived_from": [],
                "media_type": "application/json",
                "schema": "dmw-abbreviation-table/1",
                "content": {"entries": [], "case_sensitive": True, "source": "Fictional register"},
            },
        }
    )
    edits.append(
        {
            "operation": "create",
            "content": {
                "kind": "artifact",
                "name": "Fictional bindings",
                "description": "MVP3 inputs.",
                "derived_from": [],
                "media_type": "application/json",
                "schema": "dmw-bindings/1",
                "content": {
                    "module": "project",
                    "libraries": {
                        library.project_id: state.library_version,
                        rg.project_id: rg_version,
                    },
                    "roles": roles,
                    "workflows": [item for _, item in workflows.values()],
                },
            },
        }
    )
    view = state.post(
        f"/api/projects/{state.project_id}/content/change-sets",
        {"title": "Bind Fabelbach extraction", "edits": edits},
        status=201,
    )
    change_set = str(at(view, "change_set", "change_set_id"))
    review = api.review(change_set)
    assert not review.open_findings.needs_acknowledgement, review.open_findings
    api.merge(
        change_set, review.review.head, "Reviewed fictional model, shapes and library bindings."
    )
    content = state.get(f"/api/projects/{state.project_id}/content")
    state.content_version = f"{content['collection_id']}@{view['head']}"
    state.shapes_reference = str(
        next(at(i, "new") for i in each(view, "items") if at(i, "kind") == "shapes")
    )
    state.ontology_reference = str(
        next(at(i, "new") for i in each(view, "items") if at(i, "kind") == "ontology_module")
    )


def extraction_path(key: str) -> str:
    result = ResultKey.parse(key)
    return (
        f"/api/knowledge-data/extractions/{result.thread_id}/{result.entry_number}"
        f"?revision={result.revision}"
    )


def read_result(state: RoundTrip, key: str) -> Result:
    body = state.get(extraction_path(key))
    entities: dict[str, str] = {}
    for statement in each(body, "instance_statements"):
        for triple in each(statement, "triples"):
            for term in str(triple).split():
                if term.startswith("<") and "/entities/" in term:
                    iri = term.strip("<>")
                    entities[iri.rsplit("/", 1)[1]] = iri
    assert entities, body
    return Result(key, entities)


def extract(
    state: RoundTrip, label: str, version: str, document: str, *, date: str = "1431-03-05"
) -> Result:
    connector = state.connectors[0]
    thread = state.post(
        f"/api/projects/{state.project_id}/threads",
        {
            "title": f"Fabelbach extraction {label}",
            "workflow": state.library_references["extract"],
            "bindings": {
                "content_version": state.content_version,
                "corpus_version": version,
                "subject": document,
            },
            "settings": {
                "route": {"kind": "agent", "agent_id": "fake", "model_id": None},
                "step_routes": {},
                "permission_profile": "dmw_tools_only",
                "reply_tools": {"dmw": [], "skill_servers": [], "agent_skills": []},
                "reply_item_kinds": [],
                "agent_instructions": None,
                "history_preamble": "full_history@1",
            },
            "client_request_id": f"extract-{label}",
        },
        headers=state.administrator_headers,
        status=201,
    )
    thread_id = str(thread["thread_id"])
    state.post(
        f"/api/threads/{thread_id}/attach",
        {"connector_id": connector.connector_id},
        headers=state.administrator_headers,
    )
    connector.expand(connector.wait_for("turn.start", lambda p: p["thread_id"] == thread_id))
    start = connector.wait_for(
        "turn.start", lambda p: p["thread_id"] == thread_id and p["step_key"] == "extract"
    )
    connector.accept(start)
    # The hub records `turn.accepted` asynchronously; MCP calls need the running turn.
    state.wait_until(
        lambda: state.get(f"/api/threads/{thread_id}"),
        lambda body: (
            isinstance(turn := at(body, "facts", "detail", "open_turn"), dict)
            and turn["turn_id"] == start["turn_id"]
            and turn["state"] == "running"
        ),
        "the accepted extraction turn",
    )
    statements: list[JsonValue]
    if label in {"a", "a_prime"}:
        day = "5" if date.endswith("05") else "7"
        statements = [
            _statement(
                'entity:ortwin a ex:Person ; ex:name "Ortwin Fabelmann" . '
                "entity:petition1 a ex:Petition ; ex:petitioner entity:ortwin ; "
                f'ex:grantedOn "{date}"^^xsd:date .',
                "subentry.1",
                f"Ortwin Fabelmann petitions in Sonstwo; granted on {day} March 1431.",
            )
        ]
    else:
        name = "Imma Erfunden" if label == "c" else "Ortwin Fabelmann"
        local = "imma" if label == "c" else "ortwin"
        statements = [_statement(f'entity:{local} a ex:Person ; ex:name "{name}" .', "head", name)]
    submitted = state.post(
        "/api/mcp",
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "submit_instance_data",
                "arguments": {
                    "prefixes": PREFIX_LINES
                    + "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n",
                    "statements": statements,
                },
            },
        },
        headers={**MCP_HEADERS, "Authorization": f"Bearer {at(start, 'mcp', 'token')}"},
    )
    assert at(submitted, "result", "isError") is False, submitted
    connector.send("turn.finished", finished_payload(str(start["turn_id"])))
    connector.finished_ack(start)
    current = state.wait_until(
        lambda: state.get(f"/api/threads/{thread_id}"),
        lambda b: waiting_request(b) is not None,
        "extraction review",
    )
    entries = state.get(f"/api/threads/{thread_id}/entries")
    outputs = [
        at(e, "payload", "output")
        for e in each(entries, "entries")
        if at(e, "payload", "kind") == "step_output" and at(e, "payload", "part") == "result"
    ]
    output = outputs[-1]
    assert isinstance(output, dict)
    state.post(
        f"/api/threads/{thread_id}/human-inputs",
        {
            "answers_entry": waiting_request(current),
            "result": output,
            "comment": "Checked the fictional entry.",
            "client_request_id": f"review-{label}",
        },
        headers=state.administrator_headers,
        status=201,
    )
    listing = state.get(f"/api/projects/{state.project_id}/knowledge-data/extractions")
    (reviewed,) = [
        r
        for r in each(listing, "items")
        if str(at(r, "source")).startswith(thread_id + "#")
        and at(r, "generation") == "human_review"
    ]
    return read_result(state, str(at(reviewed, "source")))


def documents_at(state: RoundTrip, version: str) -> dict[str, str]:
    listing = state.get(
        f"/api/corpora/{state.corpus_id}/versions/{version.split('@')[1]}/documents"
    )
    return {str(at(d, "key")): str(at(d, "reference")) for d in each(listing, "documents")}
