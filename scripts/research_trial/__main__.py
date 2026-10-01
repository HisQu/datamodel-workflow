"""Start and seed the isolated, unpaid browser research trial.

The setup and accounts commands provision fixture data. The walkthrough uses the
ordinary app, worker, prompt routes, and loopback scripted provider.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
from pathlib import Path
from typing import Any, TYPE_CHECKING

import yaml
from pymongo import MongoClient
import requests

from .. import local_wp2
from ..dev_server import _port_is_open
from .catalogue_fixture import (
    CATALOGUE_ID,
    CATALOGUE_ORIGINAL_QUESTION,
    CATALOGUE_SOURCE,
)
from .git import BRANCH, REPOSITORY as GIT_NAME, seed_repository
from .provider import SCENARIOS, load_cursor

if TYPE_CHECKING:
    from datamodel_workflow.application_settings import ApplicationSettings

Document = dict[str, Any]

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / ".local" / "research-trial"
REPOSITORY = RUNTIME / "repository"
STATE = RUNTIME / "state.json"
API = "http://127.0.0.1:8013"
UI = "http://127.0.0.1:3013"
PROVIDER = "http://127.0.0.1:8023"
MONGO_URI = "mongodb://127.0.0.1:27027"
MONGO_DB = "dmw_research_trial"
SOURCE_IDS = ("99993101", "99993102")
SOURCES: tuple[Document, ...] = (
    {"id": SOURCE_IDS[0], "header": "Alice petitioned.", "subentries": []},
    {"id": SOURCE_IDS[1], "header": "Bob petitioned.", "subentries": []},
)
IMPORT_COLLECTION = "research_trial_import_source"
IMPORT_SOURCE_ID = "research-trial-installed"
IMPORT_ROWS = (
    {"id": "trial-import-a", "text": "Ada petitioned in the fictional archive."},
    {"id": "trial-import-b", "text": "Bea recorded a separate fictional petition."},
    {"id": "trial-import-c", "text": "Cleo indexed the fictional register."},
)
MODEL_EXAMPLE_ROW = {
    "id": "trial-import-d",
    "text": "Dora petitioned in the fictional trial ledger.",
}
ACCOUNTS = ("research-trial-owner", "research-trial-other")
SERVICES = ("provider", "backend", "worker", "frontend")
PORTS = (8023, 8013, 3013)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def _private_text(path: Path, *, length: int = 36) -> str:
    if not path.exists():
        path.write_text(secrets.token_urlsafe(length), encoding="utf-8")
    value = path.read_text(encoding="utf-8").strip()
    require(len(value) >= 24, f"Invalid private trial file: {path}")
    return value


def _files() -> dict[str, bytes]:
    from datamodel_workflow.generation.prompts import (
        bundled_annotation_prompt,
        bundled_modelling_prompt,
    )
    from datamodel_workflow.validation.catalogue import encode_cq_catalogue
    from datamodel_workflow.validation.models import CompetencyQuestion

    iri = "https://example.test/model#"
    return {
        "core.ttl": (
            f"@prefix m: <{iri}> .\n"
            "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
            "m: a owl:Ontology . m:Petition a owl:Class .\n"
        ).encode(),
        "shapes.ttl": b"@prefix sh: <http://www.w3.org/ns/shacl#> .\n",
        "cqs.json": encode_cq_catalogue(
            "core",
            (
                CompetencyQuestion(
                    cq_id=CATALOGUE_ID,
                    question=CATALOGUE_ORIGINAL_QUESTION,
                    origin="fictional HYP-001 adaptation of documented 3.08",
                    revision="trial-1",
                    module_id="core",
                    scope="document",
                ),
            ),
            "cqs.json",
        ).content,
        "guidelines.md": (
            b"### Kategorie: People\n"
            b"#### Label: Person\n"
            b"Use Person only for an exact named person in the fictional source.\n"
            b"Keep unresolved identity explicit.\n"
        ),
        "modelling.yaml": bundled_modelling_prompt().encode(),
        "annotation.yaml": bundled_annotation_prompt().encode(),
        "extract.yaml": (
            ROOT / "scripts" / "testdata" / "extraction-preview" / "prompt.yaml"
        ).read_bytes(),
    }


def _settings(commit: str) -> ApplicationSettings:
    from datamodel_workflow.application_settings import ApplicationSettings
    from datamodel_workflow.corpus.config import CorpusSearchPolicy
    from datamodel_workflow.datamodel_snapshots.config import SnapshotCatalog
    from datamodel_workflow.datamodel_snapshots.models import (
        ArtifactRequest,
        ModuleRequest,
        SourceRequest,
    )
    from datamodel_workflow.corpus.imports.config import (
        CorpusImportConfig,
        MongoConnection,
    )
    from datamodel_workflow.corpus.imports.inputs import ImportLimits, ImportRecipe
    from datamodel_workflow.extraction.config import ExtractionConfig
    from datamodel_workflow.knowledge.config import KnowledgeConfig, ModuleOwnership
    from datamodel_workflow.projects.config import ProjectConfig
    from datamodel_workflow.threads.config import ModellingConfig, WorkflowConfig

    def source(path: str) -> SourceRequest:
        return SourceRequest(GIT_NAME, "commit", commit, path)

    iri = "https://example.test/model#"
    return ApplicationSettings(
        project=ProjectConfig(
            corpus_imports=CorpusImportConfig(
                connections=(
                    MongoConnection(
                        source_id=IMPORT_SOURCE_ID,
                        label="Fictional trial source",
                        uri_env="CORPUS_SOURCE_TRIAL_URI",
                        database=MONGO_DB,
                        collection=IMPORT_COLLECTION,
                        recipe=ImportRecipe(
                            version=1,
                            format="json",
                            id_field="id",
                            text_fields=("text",),
                        ),
                        limits=ImportLimits(max_bytes=50_000, max_records=10),
                        max_time_ms=3_000,
                    ),
                )
            )
        ),
        snapshot_catalog=SnapshotCatalog(
            root_module_ids=("core",),
            modules=(
                ModuleRequest(
                    module_id="core",
                    ontology_iri=iri,
                    tbox=source("core.ttl"),
                    artifacts=(
                        ArtifactRequest("shapes", source("shapes.ttl")),
                        ArtifactRequest("cqs", source("cqs.json")),
                        ArtifactRequest("guidelines", source("guidelines.md")),
                    ),
                ),
            ),
        ),
        workflow=WorkflowConfig(
            prompt_source=source("annotation.yaml"),
            prompt_write_branch=BRANCH,
            knowledge=KnowledgeConfig(
                modules=(
                    ModuleOwnership(
                        module_id="core",
                        ontology_iri=iri,
                        repository=GIT_NAME,
                        path="core.ttl",
                        owned_namespaces=(iri,),
                    ),
                )
            ),
            modelling=ModellingConfig(
                target_module_id="core",
                target_shapes_path="shapes.ttl",
                target_cqs_path="cqs.json",
                prompt_source=source("modelling.yaml"),
                corpus_search=CorpusSearchPolicy(),
            ),
            extraction=ExtractionConfig(prompt_source=source("extract.yaml")),
            feedback_limit=0,
        ),
    )


def setup() -> None:
    """Provision only the named local database before the browser walkthrough."""
    RUNTIME.mkdir(parents=True, exist_ok=True)
    for folder in ("logs", "config", "cache", "tmp"):
        (RUNTIME / folder).mkdir(exist_ok=True)
    _private_text(RUNTIME / "jwt-secret.txt")
    local_wp2.local_connection_keyring(RUNTIME)
    _private_text(RUNTIME / "provider-key.txt")
    python = (
        ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    )
    require(python.is_file(), "Install local Python dependencies first.")
    require(not _state(), "Stop the trial before changing fixture setup.")
    client: MongoClient[Document] = MongoClient(
        MONGO_URI, serverSelectionTimeoutMS=3000
    )
    try:
        client.admin.command("ping")
        database = client[MONGO_DB]
        commit = seed_repository(REPOSITORY, database, _files())
        config = RUNTIME / "project.yaml"
        expected_config = yaml.safe_dump(_settings(commit).model_dump(mode="json"))
        if not config.exists() or config.read_text(encoding="utf-8") != expected_config:
            config.write_text(expected_config, encoding="utf-8")
        for row in (*SOURCES, CATALOGUE_SOURCE):
            previous = database.RG_raw.find_one({"id": row["id"]}, {"_id": 0})
            if previous is None:
                database.RG_raw.insert_one(dict(row))
            else:
                require(
                    previous == row,
                    f"Fixture source {row['id']} changed; refusing overwrite.",
                )
    finally:
        client.close()
    credentials = RUNTIME / "accounts.json"
    if not credentials.exists():
        credentials.write_text(
            json.dumps(
                {
                    name: {
                        "username": name,
                        "email": f"{name}@example.com",
                        "password": secrets.token_urlsafe(24),
                    }
                    for name in ACCOUNTS
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    print(f"Trial sources and private account file ready in {RUNTIME}.")


def source_fixture(phase: str) -> None:
    """Change only the explicit fictional installed-source collection."""
    require(
        phase in {"full", "missing", "model-full", "model-missing"},
        "Unknown source fixture phase.",
    )
    require((RUNTIME / "project.yaml").is_file(), "Run setup first.")
    client: MongoClient[Document] = MongoClient(
        MONGO_URI, serverSelectionTimeoutMS=3000
    )
    try:
        client.admin.command("ping")
        collection = client[MONGO_DB][IMPORT_COLLECTION]
        previous = list(collection.find({}, {"_id": 0}).limit(len(IMPORT_ROWS) + 2))
        known = {row["id"]: row for row in (*IMPORT_ROWS, MODEL_EXAMPLE_ROW)}
        require(
            all(
                isinstance(row.get("id"), str) and row == known.get(row["id"])
                for row in previous
            )
            and len({row["id"] for row in previous}) == len(previous),
            "Fictional source collection differs from the named fixture; refusing edits.",
        )
        if phase == "full":
            for row in IMPORT_ROWS:
                collection.replace_one({"id": row["id"]}, row, upsert=True)
        elif phase == "missing":
            require(
                {row["id"] for row in previous} >= {row["id"] for row in IMPORT_ROWS},
                "Stage the full fictional source before removing members.",
            )
            for row in IMPORT_ROWS[1:]:
                collection.delete_one({"id": row["id"]})
        elif phase == "model-full":
            collection.replace_one(
                {"id": MODEL_EXAMPLE_ROW["id"]},
                MODEL_EXAMPLE_ROW,
                upsert=True,
            )
        else:
            require(
                MODEL_EXAMPLE_ROW["id"] in {row["id"] for row in previous},
                "Stage the fictional model source before removing it.",
            )
            collection.delete_one({"id": MODEL_EXAMPLE_ROW["id"]})
    finally:
        client.close()
    print(
        f"Fictional installed-source collection {MONGO_DB}.{IMPORT_COLLECTION}: {phase}."
    )


def example_index(
    *, include_model_source: bool = False, include_catalogue_source: bool = False
) -> None:
    """Pin deterministic fixture vectors for real current source revisions."""
    from embedding.document_index import write_index
    from datamodel_workflow.generation.example_index import index_document
    from datamodel_workflow.runtime.inputs import source_document

    from datamodel_workflow.application_settings import ApplicationSettings
    from datamodel_workflow.generation.examples import document_vector_id
    from datamodel_workflow.core.text_references import (
        DocumentRef,
        require_document_text,
    )

    config_path = RUNTIME / "project.yaml"
    require(config_path.is_file(), "Run setup first.")
    require(_port_is_open(8013), "Start the trial before building the example index.")
    settings = ApplicationSettings.model_validate(
        yaml.safe_load(config_path.read_text(encoding="utf-8"))
    )
    require(
        settings.project.project_id == "rg" and settings.project.corpus_id == "rg",
        "Example index requires the named trial project and corpus.",
    )
    modelling = settings.workflow.modelling
    if modelling is None:
        raise RuntimeError(
            "Example index requires the configured trial modelling workflow."
        )
    account = json.loads((RUNTIME / "accounts.json").read_text(encoding="utf-8"))[
        ACCOUNTS[0]
    ]
    expected = {
        SOURCE_IDS[0]: SOURCES[0]["header"],
        SOURCE_IDS[1]: SOURCES[1]["header"],
        IMPORT_ROWS[0]["id"]: IMPORT_ROWS[0]["text"],
    }
    if include_model_source:
        expected[MODEL_EXAMPLE_ROW["id"]] = MODEL_EXAMPLE_ROW["text"]
    if include_catalogue_source:
        expected[CATALOGUE_SOURCE["id"]] = CATALOGUE_SOURCE["header"]
    with requests.Session() as session:
        login = session.post(
            API + "/auth/login",
            json={
                "login": ACCOUNTS[0],
                "password": account["password"],
            },
            timeout=30,
        )
        require(
            login.status_code == 200, "Trial owner login failed; run accounts first."
        )
        session.headers["Authorization"] = "Bearer " + login.json()["access_token"]
        documents: dict[str, DocumentRef] = {}
        for identifier, text in expected.items():
            response = session.get(
                API + "/api/corpus/source",
                params={"document_id": identifier},
                timeout=30,
            )
            require(
                response.status_code == 200,
                f"Current fictional source {identifier} is unavailable.",
            )
            view = response.json()
            document = DocumentRef.model_validate(view["current"])
            require(
                document == DocumentRef.model_validate(view["revision"]["document"])
                and document.document_id == identifier
                and "\n".join(view["revision"]["sections"]) == text,
                f"Fictional source {identifier} differs from the named fixture.",
            )
            require_document_text(document, text)
            documents[identifier] = document
    index_path = RUNTIME / "example-index.json"
    vectors = {
        SOURCE_IDS[0]: (1.0, 0.0),
        SOURCE_IDS[1]: (0.9, 0.1),
        IMPORT_ROWS[0]["id"]: (0.8, 0.6),
        MODEL_EXAMPLE_ROW["id"]: (0.95, 0.05),
        CATALOGUE_SOURCE["id"]: (0.65, 0.45),
    }
    revision = write_index(
        index_path,
        model_id="research-trial-offline",
        model_version="1",
        preprocessing_version="exact-fixture",
        dimension=2,
        text_hashes={
            document_vector_id(documents[key]): documents[key].text_sha256
            for key in expected
        },
        vectors={document_vector_id(documents[key]): vectors[key] for key in expected},
        references={
            document_vector_id(documents[key]): index_document(
                source_document(documents[key], (expected[key],)),
            ).reference()
            for key in expected
        },
    )
    workflow = settings.workflow.model_copy(
        update={
            "index_path": str(index_path.resolve()),
            "index_revision": revision,
            "modelling": modelling.model_copy(update={"example_task": "annotation"}),
        }
    )
    updated = ApplicationSettings.model_validate(
        settings.model_copy(update={"workflow": workflow}).model_dump(mode="json")
    )
    temporary = config_path.with_suffix(".tmp")
    temporary.write_text(
        yaml.safe_dump(updated.model_dump(mode="json")), encoding="utf-8"
    )
    temporary.replace(config_path)
    print(
        "Exact fictional-source example index ready; restart only trial services before use."
    )


def _environment() -> dict[str, str]:
    env = local_wp2.runtime_environment(RUNTIME)
    env.update(
        {
            "PYTHON_DOTENV_DISABLED": "1",
            "PYTHONUTF8": "1",
            "PYTHONPATH": str(ROOT / "src"),
            "PYTHONUNBUFFERED": "1",
            "PYTHONNOUSERSITE": "1",
            "DMW_PROJECT_CONFIG": str(RUNTIME / "project.yaml"),
            "RESEARCH_TRIAL_GIT_REPO": str(REPOSITORY),
            "MONGO_URI": MONGO_URI,
            "MONGO_DB": MONGO_DB,
            "CORPUS_SOURCE_TRIAL_URI": MONGO_URI,
            "JWT_SECRET": _private_text(RUNTIME / "jwt-secret.txt"),
            "JWT_ISSUER": "dmw-research-trial",
            "COOKIE_DOMAIN": "",
            "COOKIE_SECURE": "false",
            "COOKIE_SAMESITE": "lax",
            "SEND_EMAILS": "false",
            "FRONTEND_ORIGIN": UI,
            "ALLOWED_ORIGINS": UI,
            "GITHUB_PUBLIC_READS": "false",
            "DMW_CONNECTION_KEYRING": local_wp2.local_connection_keyring(RUNTIME),
            "KISSKI_BASE_URL": PROVIDER + "/v1",
            "UVICORN_WORKERS": "1",
        }
    )
    return env


def _frontend_environment() -> dict[str, str]:
    env = local_wp2.runtime_environment(RUNTIME)
    env.update(
        {
            "HOST": "127.0.0.1",
            "PORT": "3013",
            "BROWSER": "none",
            "REACT_APP_API_BASE": API,
            "WDS_SOCKET_HOST": "127.0.0.1",
            "CI": "true",
        }
    )
    return env


def _state() -> Document:
    state: Document = (
        json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    )
    return state


def _save_state(value: Document) -> None:
    temporary = STATE.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2), encoding="utf-8")
    temporary.replace(STATE)


def start() -> None:
    require((RUNTIME / "project.yaml").is_file(), "Run setup first.")
    require(not _state(), "Trial state already exists; run status or stop.")
    load_cursor(RUNTIME / "provider-cursor.txt")
    require(
        not any(_port_is_open(port) for port in PORTS),
        "A trial port is occupied; no process was stopped.",
    )
    client: MongoClient[Document] = MongoClient(
        MONGO_URI, serverSelectionTimeoutMS=3000
    )
    try:
        client.admin.command("ping")
    finally:
        client.close()
    python = (
        ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    )
    node = shutil.which("node")
    if node is None:
        raise RuntimeError("Install Node.js before starting the trial.")
    require(
        python.is_file()
        and bool(node)
        and (
            ROOT
            / "frontend"
            / "node_modules"
            / "react-scripts"
            / "scripts"
            / "start.js"
        ).is_file(),
        "Install local Python and frontend dependencies first.",
    )
    state: Document = {}
    env = _environment()
    try:
        state["provider"] = local_wp2.launch(
            "provider",
            [
                str(python),
                "-m",
                "scripts.research_trial.provider",
                "--key-file",
                str(RUNTIME / "provider-key.txt"),
                "--state-file",
                str(RUNTIME / "provider-cursor.txt"),
            ],
            ROOT,
            env,
            runtime=RUNTIME,
        )
        _save_state(state)
        local_wp2.await_ready(
            "provider", state["provider"], PROVIDER + "/health", runtime=RUNTIME
        )
        state["backend"] = local_wp2.launch(
            "backend",
            [
                str(python),
                "-m",
                "uvicorn",
                "scripts.research_trial.app:app",
                "--host",
                "127.0.0.1",
                "--port",
                "8013",
            ],
            ROOT,
            env,
            runtime=RUNTIME,
        )
        _save_state(state)
        local_wp2.await_ready(
            "backend", state["backend"], API + "/openapi.json", runtime=RUNTIME
        )
        state["worker"] = local_wp2.launch(
            "worker",
            [
                str(python),
                "-m",
                "datamodel_workflow.worker",
                "--lock-file",
                str(RUNTIME / "worker.lock"),
            ],
            ROOT,
            env,
            runtime=RUNTIME,
        )
        _save_state(state)
        state["frontend"] = local_wp2.launch(
            "frontend",
            [node, str(ROOT / "scripts" / "local_wp2_frontend.cjs")],
            ROOT / "frontend",
            _frontend_environment(),
            runtime=RUNTIME,
        )
        _save_state(state)
        local_wp2.await_ready("frontend", state["frontend"], UI, runtime=RUNTIME)
        require(
            local_wp2.owned_process(state["worker"]) is not None, "Trial worker exited."
        )
    except BaseException:
        for record in reversed(tuple(state.values())):
            local_wp2.stop_process(record)
        _save_state({})
        raise
    status()


def stop() -> None:
    state = _state()
    for record in state.values():
        local_wp2.owned_process(record)
    for name in reversed(SERVICES):
        if name in state:
            local_wp2.stop_process(state[name])
    _save_state({})
    print("Trial services stopped; local database, repository and accounts preserved.")


def status() -> None:
    state = _state()
    for name in SERVICES:
        record = state.get(name)
        running = record is not None and local_wp2.owned_process(record) is not None
        print(f"{name}: {'running' if running else 'stopped'}")
    print(f"Browser: {UI}/app?view=threads")
    print(f"Local data: {RUNTIME}")
    scenario, step = load_cursor(RUNTIME / "provider-cursor.txt")
    print(f"Scripted replies: {scenario} {step}/{len(SCENARIOS[scenario])}")


def reset_replies(scenario: str = "research-loop") -> None:
    require(not _state(), "Stop trial services before resetting scripted replies.")
    require(scenario in SCENARIOS, f"Unknown scripted scenario: {scenario}")
    cursor = RUNTIME / "provider-cursor.txt"
    cursor.write_text(json.dumps({"scenario": scenario, "step": 0}), encoding="utf-8")
    print(
        f"{scenario} scripted replies reset. Start a fresh thread and save a new recipe ID."
    )


def register_accounts() -> None:
    require(_port_is_open(8013), "Start the trial before registering accounts.")
    accounts = json.loads((RUNTIME / "accounts.json").read_text(encoding="utf-8"))
    client: MongoClient[Document] = MongoClient(
        MONGO_URI, serverSelectionTimeoutMS=3000
    )
    for name in ACCOUNTS:
        account = accounts[name]
        with requests.Session() as session:
            result = session.post(API + "/auth/register", json=account, timeout=30)
            require(
                result.status_code in (200, 409), f"Registration for {name} failed."
            )
            user = client[MONGO_DB].users.find_one({"username_lc": name})
            if user is None or user.get("email_lc") != account["email"]:
                raise RuntimeError(
                    f"Trial account {name} differs from the private setup file."
                )
            if user.get("permission_level") != 1:
                client[MONGO_DB].users.update_one(
                    {"_id": user["_id"], "username_lc": name},
                    {"$set": {"permission_level": 1}},
                )
            login = session.post(
                API + "/auth/login",
                json={
                    "login": name,
                    "password": account["password"],
                },
                timeout=30,
            )
            require(login.status_code == 200, f"Login for {name} failed.")
            token = login.json()["access_token"]
            session.headers["Authorization"] = "Bearer " + token
            listed = session.get(API + "/api/connections", timeout=30)
            require(listed.status_code == 200, "Connection listing failed.")
            if not any(
                item["label"] == "Research trial fixture"
                and item["provider"] == "kisski"
                and item["status"] == "active"
                for item in listed.json()["items"]
            ):
                created = session.post(
                    API + "/api/connections",
                    json={
                        "provider": "kisski",
                        "label": "Research trial fixture",
                        "api_key": _private_text(RUNTIME / "provider-key.txt"),
                    },
                    timeout=30,
                )
                require(
                    created.status_code == 201, "Fixture connection creation failed."
                )
    client.close()
    print("Two private trial accounts and fixture connections are ready.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=(
            "setup",
            "start",
            "accounts",
            "status",
            "stop",
            "reset-replies",
            "source-fixture",
            "example-index",
        ),
    )
    parser.add_argument(
        "--scenario",
        choices=tuple(SCENARIOS),
        help="Reply sequence selected by reset-replies (default: research-loop).",
    )
    parser.add_argument(
        "--phase",
        choices=("full", "missing", "model-full", "model-missing"),
        help="Fictional installed-source collection state for source-fixture.",
    )
    parser.add_argument(
        "--model-source",
        action="store_true",
        help="Include the separately activated model-example source in example-index.",
    )
    parser.add_argument(
        "--catalogue-source",
        action="store_true",
        help="Include the fictional pinned-CQ regest in example-index.",
    )
    args = parser.parse_args()
    command = args.command
    if command != "reset-replies" and args.scenario is not None:
        parser.error("--scenario applies only to reset-replies")
    if command != "source-fixture" and args.phase is not None:
        parser.error("--phase applies only to source-fixture")
    if command == "source-fixture" and args.phase is None:
        parser.error(
            "source-fixture requires --phase full, missing, model-full or model-missing"
        )
    if command != "example-index" and args.model_source:
        parser.error("--model-source applies only to example-index")
    if command != "example-index" and args.catalogue_source:
        parser.error("--catalogue-source applies only to example-index")
    RUNTIME.mkdir(parents=True, exist_ok=True)
    with local_wp2.command_lock(RUNTIME):
        if command == "reset-replies":
            reset_replies(args.scenario or "research-loop")
        elif command == "source-fixture":
            source_fixture(args.phase)
        elif command == "example-index":
            example_index(
                include_model_source=args.model_source,
                include_catalogue_source=args.catalogue_source,
            )
        else:
            {
                "setup": setup,
                "start": start,
                "accounts": register_accounts,
                "status": status,
                "stop": stop,
            }[command]()


if __name__ == "__main__":
    main()
