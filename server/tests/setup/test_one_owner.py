"""`just check-one-owner` fails when a rule with one owner is written again elsewhere: a child
process environment built outside the connector's `childProcess/`, or a second SPARQL
`SERVICE` guard. The script is standard library only; it is loaded from `scripts/`."""

from __future__ import annotations

import importlib.util
import sys
from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

REPOSITORY: Final = Path(__file__).resolve().parents[3]
SCRIPT: Final = REPOSITORY / "scripts" / "check_one_owner.py"


@pytest.fixture(scope="module")
def check() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_one_owner", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("check_one_owner", module)
    spec.loader.exec_module(module)
    return module


def _write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_the_repository_is_within_its_baseline(check: ModuleType) -> None:
    found = check.find(REPOSITORY)

    assert check.problems(found, check.read_baseline(check.BASELINE_FILE)) == []


@pytest.mark.parametrize(
    "line",
    [
        "const environment = { ...process.env, GIT_TERMINAL_PROMPT: '0' };",
        "export function f(environment: NodeJS.ProcessEnv = process.env) {}",
        "spawn('git', [], { env: process.env });",
    ],
)
def test_the_whole_connector_environment_outside_child_process_is_refused(
    check: ModuleType, tmp_path: Path, line: str
) -> None:
    _write(tmp_path, "connector/src/workspaces/git.ts", f"{line}\n")
    _write(tmp_path, "connector/src/childProcess/environment.ts", f"{line}\n")
    _write(tmp_path, "connector/src/cli/main.ts", 'const url = process.env["DMW_MCP_URL"];\n')

    assert check.find(tmp_path) == {("child-environment", "connector/src/workspaces/git.ts"): [1]}


@pytest.mark.parametrize(
    ("relative", "text"),
    [
        ("server/src/dmw/store.py", 'import re\nP = re.compile(r"\\bSERVICE\\b", re.I)\n'),
        ("server/src/dmw/store.py", 'KEYWORDS = frozenset({"LOAD", "SERVICE"})\n'),
        ("frontend/src/sparql.ts", "const federated = /\\bservice\\s*</i;\n"),
        ("connector/src/sparql.ts", 'const federated = new RegExp("SERVICE\\\\s", "i");\n'),
    ],
)
def test_a_second_service_guard_is_refused(
    check: ModuleType, tmp_path: Path, relative: str, text: str
) -> None:
    _write(tmp_path, relative, text)
    _write(tmp_path, "server/src/dmw/data/sparql_guard.py", text)
    _write(tmp_path, "server/src/dmw/git.py", 'if name == "service": pass\n')

    assert set(check.find(tmp_path)) == {("sparql-guard", relative)}


# Each witness is a line of today's code (efc2c245), at the path under `frontend/src/` it came
# from; the baseline lists those files. The owners' copies and the look-alikes are not sites.
_WEB: Final = "frontend/src/"
_SPLIT_PANE: Final = 'import ResizableSplitPane from "../../../ui/layout/ResizableSplitPane";\n'
_MODAL: Final = 'import ModalShell from "../../../ui/overlays/ModalShell";\n'
_SPLIT_KEY: Final = 'export const SPLIT_PARAMETER = "split";\n'
_START: Final = "      const thread = await startThread({\n"
_WORKSPACE_WITNESSES: Final = {
    "pane-layout": (
        {"features/sources/document/DocumentAtVersion.tsx": _SPLIT_PANE},
        {"features/ontology/viewer/OntologyViewer.tsx": _SPLIT_PANE},
    ),
    "beside-state": (
        {
            "features/threads/page/ThreadPage.tsx": (
                'import { threadPageBeside } from "../beside/besidePanes";\n'
                '        storageScope="beside"\n'
                "      beside={{ open, toggle }}\n"
                " * recipient. `?beside=source` or `?beside=ontology` opens the subject.\n"
                '      ariaLabel={t("threads.beside.resize")}\n'
            ),
            "features/threads/beside/besidePanes.ts": (
                '/** The private protocol. */\nexport const BESIDE_QUERY_KEY = "beside";\n'
            ),
        },
        {"shell/workspace/legacyLinks.ts": 'const LEGACY_KEY = "beside";\n'},
    ),
    "split-address": (
        {"features/sources/document/paneQuery.ts": _SPLIT_KEY},
        {
            "shell/workspace/workspaceAddress.ts": _SPLIT_KEY,
            "shell/AppShell.tsx": "          split={splitControls}\n",
            "features/sources/document/DocumentAtVersion.tsx": (
                '      storageKey={beside === "thread" ? "dmw.split.documentThread" : null}\n'
            ),
        },
    ),
    "work-start-modal": (
        {"features/threads/start/StartThreadDialog.tsx": _MODAL},
        {
            "features/threads/hosting/HandOffDialog.tsx": _MODAL,
            "ui/overlays/ConfirmAction.tsx": 'import ModalShell from "./ModalShell";\n',
        },
    ),
    "thread-start": (
        {
            "features/batches/StartBatchDialog.tsx": (
                '        await controlBatch(batchId, "start");\n'
                "    const planned = await planBatch({\n"
            ),
            "features/threads/start/StartThreadDialog.tsx": _START,
            "features/batches/BatchPage.tsx": "      await controlBatch(batch.batchId, action);\n",
        },
        {
            "api/threads/threadsApi.ts": (
                "export function startThread(request: StartThreadRequest): Promise<Thread> {\n"
            ),
            "features/batches/BatchControls.tsx": '      await controlBatch(batchId, "pause");\n',
            "features/threads/prepare/startPrepared.ts": _START,
        },
    ),
    # ADR-0039: the lookups of SE-14 R1 to R4, before each view took its own element.
    "view-lookup": (
        {
            "features/reviews/page/ReviewWorkspace.tsx": (
                "        const target = document.getElementById(UNIT_DISCUSSION_ID);\n"
            ),
            "features/threads/page/currentStep/currentStepElement.ts": (
                "  document.getElementById(CURRENT_STEP_ELEMENT_ID)?.scrollIntoView();\n"
            ),
            "features/annotation/AnnotationTextEditor.tsx": (
                "    const selection = window.getSelection();\n"
            ),
            "features/memories/keep/selectionPassages.ts": (
                "  for (const body of document.querySelectorAll(`[data-entry-body]`)) {\n"
            ),
        },
        {
            "shared/selection/selectedRange.ts": "  const selection = window.getSelection();\n",
            "features/threads/entries/EntryLog.tsx": (
                '      const element = logRef.current?.querySelector(`[id="entry-4"]`) ?? null;\n'
            ),
            "ui/overlays/MenuButton.tsx": "    document.getElementById(buttonId)?.focus();\n",
        },
    ),
}


@pytest.mark.parametrize("rule", list(_WORKSPACE_WITNESSES))
def test_a_workspace_rule_refuses_todays_private_layout_and_work_starts(
    check: ModuleType, tmp_path: Path, rule: str
) -> None:
    sites, clean = _WORKSPACE_WITNESSES[rule]
    for relative, text in {**sites, **clean}.items():
        _write(tmp_path, _WEB + relative, text)

    found = {key: lines for key, lines in check.find(tmp_path).items() if key[0] == rule}
    reported = check.problems(found, Counter())

    assert {path for (_, path) in found} == {_WEB + relative for relative in sites}
    assert len(reported) == len(sites)
    assert all("(WA-1" in problem for problem in reported)  # each error names the replacement


def test_the_beside_rule_counts_each_use_and_each_file_of_the_protocol(
    check: ModuleType, tmp_path: Path
) -> None:
    sites, _ = _WORKSPACE_WITNESSES["beside-state"]
    for relative, text in sites.items():
        _write(tmp_path, _WEB + relative, text)

    found = check.find(tmp_path)

    assert found["beside-state", _WEB + "features/threads/page/ThreadPage.tsx"] == [1, 2]
    assert found["beside-state", _WEB + "features/threads/beside/besidePanes.ts"] == [1, 2]


def test_beside_as_the_workspace_placement_passes_and_as_a_query_key_fails(
    check: ModuleType, tmp_path: Path
) -> None:
    # WA-13: `beside` is a finding as a query key, a URL parameter or a storage key or scope,
    # not as the value of WA-10's `placement` option.
    _write(
        tmp_path,
        _WEB + "features/sources/document/OpenThread.tsx",
        'workspace.open(path, { placement: "beside" });\n'
        'export type Placement = "active" | "beside";\n'
        "void navigate(`${path}?beside=source`);\n",
    )

    found = check.find(tmp_path)

    assert found == {("beside-state", _WEB + "features/sources/document/OpenThread.tsx"): [3]}


_VOCABULARY = """@prefix dmwp: <https://w3id.org/hisqu/dmw/process#> .
@prefix p-plan: <http://purl.org/net/p-plan#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
dmwp:Workflow a owl:Class ; rdfs:subClassOf dmwp:ItemVersion , p-plan:Plan .
"""
_INDEXES = (
    'P_PLAN: Final = Namespace("http://purl.org/net/p-plan#")\n'
    'WFDESC: Final = Namespace("http://purl.org/wf4ever/wfdesc#")\n'
)


def test_the_process_vocabulary_is_named_only_through_its_file(
    check: ModuleType, tmp_path: Path
) -> None:
    # V5: the file is the one source of the vocabulary's IRIs and alignments.
    _write(tmp_path, "server/src/dmw/content/process/graph/dmw-process.ttl", _VOCABULARY)
    _write(tmp_path, "server/src/dmw/kernel/rdf_vocabularies.py", _INDEXES)
    _write(
        tmp_path,
        "server/src/dmw/content/process/graph/vocabulary.py",
        'PROCESS_NAMESPACE = "https://w3id.org/hisqu/dmw/process#"\n'
        'iri = f"{PROCESS_NAMESPACE}{name}"\n',
    )
    _write(
        tmp_path,
        "server/src/dmw/content/process/graph/writer.py",
        'types(use, DMWP.term("Workflow"), P_PLAN["Plan"])\n'
        'types(link, WFDESC["DataLink"])\n'
        'TEXT = f"{PROCESS_NAMESPACE}Text"\n'
        "ALIGNED = (P_PLAN['Plan'],)\n",
    )
    # Before V5, `base_types.py` named the namespace once and pasted names onto that alias.
    _write(
        tmp_path,
        "server/src/dmw/content/process/datatypes/base_types.py",
        "_P: Final = PROCESS_NAMESPACE\n"
        'DATA_CLASS: Final = f"{_P}Data"\n'
        "known = iri.startswith(_P)\n",
    )
    _write(tmp_path, "server/src/dmw/data/provenance.py", 'add(plan, RDF_TYPE, P_PLAN["Plan"])\n')
    _write(
        tmp_path,
        "frontend/src/api/content/workflowsApi.ts",
        'export const NAMESPACE = "https://w3id.org/hisqu/dmw/process#";\n'
        "const term = `${processVocabulary.namespace}Text`;\n"
        "const { namespace } = processVocabulary;\n"
        'const choice = namespace + "Choice";\n',
    )
    _write(
        tmp_path,
        "frontend/src/api/content/processTerms.ts",
        "  return `${processVocabulary.namespace}${name}`;\n",
    )

    found = {
        key: lines for key, lines in check.find(tmp_path).items() if key[0] == "process-vocabulary"
    }

    assert found == {
        ("process-vocabulary", "server/src/dmw/content/process/graph/writer.py"): [1, 3, 4],
        ("process-vocabulary", "server/src/dmw/content/process/datatypes/base_types.py"): [2],
        ("process-vocabulary", "frontend/src/api/content/workflowsApi.ts"): [1, 2, 4],
    }


# Each witness is the shape of a line of today's code (C1-01's ledger, B8): a local regex, a
# field's pattern, a split at "@". The kernel's own parser, an e-mail address and an "@" with no
# object id are not sites.
@pytest.mark.parametrize(
    "text",
    [
        'import re\nREFERENCE = re.compile(r"^[0-9a-f-]{36}@(?:[0-9a-f]{40}|[0-9a-f]{64})$")\n',
        'import re\nREFERENCE = re.compile(rf"(?P<id>{UUID})@(?P<version>[0-9a-f]{{40}})")\n',
        "from pydantic import Field\n"
        'converter: str = Field(pattern=r"^[0-9a-f-]{36}@[0-9a-f]{40}$")\n',
        'item = str(latest[0]["workflow"]).split("@", 1)[0]\n',
        'identifier, version = text.split("@")\n',
    ],
)
def test_a_version_reference_is_read_only_by_the_kernel(
    check: ModuleType, tmp_path: Path, text: str
) -> None:
    _write(tmp_path, "server/src/dmw/seeding/saved_runs.py", text)
    _write(tmp_path, "server/src/dmw/kernel/refs.py", text)
    _write(
        tmp_path, "server/src/dmw/accounts/members.py", 'local, _, domain = email.rpartition("@")\n'
    )
    _write(
        tmp_path, "server/src/dmw/content/mentions.py", 'import re\nM = re.compile(r"@(\\w+)")\n'
    )

    assert set(check.find(tmp_path)) == {
        ("version-reference", "server/src/dmw/seeding/saved_runs.py")
    }


# Spec: the orchestrator, 31 Oct 2026, after batch 19's merge gate (dmw-gate-server-seeding-
# 76f4c7a3-ab8b, stopped under F61): a container, volume or network DMW creates takes its labels
# from docker_labels.py, tests' included. Each witness is the shape of a line before the fix:
# deploy_setup.py's unlabelled backup tar, the backup proof's owner-only volume and run, the
# install script's run without the gate's labels; a compose up is listed wherever it is.
@pytest.mark.parametrize(
    ("relative", "text"),
    [
        (
            "scripts/deploy_setup.py",
            "def backup(volume, image):\n"
            '    tar = ["docker", "run", "--rm", "--network", "none", "--volume", volume, image]\n',
        ),
        (
            "server/tests/setup/test_deploy_setup.py",
            "def volumes(docker, volume):\n"
            '    run([docker, "volume", "create", "--label", "dmw.owner=proof", volume])\n',
        ),
        ("scripts/local_mongo.py", 'def start():\n    _docker("run", "--detach", IMAGE)\n'),
        ("scripts/gate_runner/containers.py", 'def up(compose):\n    run([*compose, "up"])\n'),
        (
            "connector/packaging/unix/test-install-linux.sh",
            "label=(--label dmw.owner=connector-install-test)\n"
            'docker network create "${label[@]}" net\n',
        ),
    ],
)
def test_a_docker_resource_is_labelled_only_through_docker_labels(
    check: ModuleType, tmp_path: Path, relative: str, text: str
) -> None:
    _write(tmp_path, relative, text)
    _write(tmp_path, "scripts/docker_labels.py", 'def run(image):\n    _docker("run", image)\n')
    _write(
        tmp_path,
        "scripts/mongo_search.py",
        "def create_network(docker, labels, network):\n"
        '    _checked([docker, "network", "create", *label_arguments(labels), network])\n'
        'def started(command):\n    return command[:2] == ["docker", "run"]\n'
        'def ps(compose):\n    run([*compose, "exec", "mongo", "uv", "run", "x"])\n',
    )
    _write(
        tmp_path,
        "connector/packaging/unix/build.sh",
        'read -ra gate_labels <<<"${DMW_TEST_DOCKER_LABELS:-}"\n'
        'docker run --rm "${label[@]}" \\\n    image\n',
    )

    labels = {found for found in check.find(tmp_path) if found[0] == "docker-labels"}
    assert labels == {("docker-labels", relative)}


# Spec: the consolidation audit's M7-1 (orchestrator e0d1188f, 2 Dec 2026): a script runs a Docker
# command only through docker_command.run_docker, whose deadline kills it and what it started.
# Each witness is a line before the move: check_local's query, local_mongo's ping by name,
# refresh_image_digests' `which` result, deploy_setup's compose call and its spliced exec, and
# the gate runner's own `capture`, `run` and process trees.
@pytest.mark.parametrize(
    "text",
    [
        'def docker(*a):\n    return subprocess.run(["docker", *a], timeout=10).stdout\n',
        'def ping(name):\n    ping = ["docker", "exec", name]\n    subprocess.run(ping)\n',
        'def digest(tag):\n    docker = shutil.which("docker")\n'
        '    subprocess.run([docker, "buildx", "imagetools", "inspect", tag])\n',
        "def compose(i, a):\n    return subprocess.run([*i.compose(), *a]).returncode\n",
        "def drop(i):\n    exec_mongo = [*i.compose(), 'exec']\n"
        "    subprocess.run([*exec_mongo, 'sh'])\n",
        # Another function's `argv` neither hides nor stands in for this one's.
        'def events():\n    argv = ["docker", "events"]\n    subprocess.Popen(argv)\n'
        'def version():\n    argv = ["git", "--version"]\n    subprocess.run(argv)\n',
        # The gate runner's own runner, before process-tree-stop (3 Dec): watch.py's probe,
        # local_run's NRESE inspect, containers.py's compose port, and a bare process tree.
        "def probe(self):\n    capture([self.docker, 'inspect'], timeout=30)\n",
        "def built(docker, image):\n    return capture([docker, 'image', 'inspect', image])\n",
        "def port(compose, root):\n    run([*compose, 'port', 'nrese', '7878'], root)\n",
        "def follow():\n    return ProcessTree(['docker', 'events'])\n",
    ],
)
def test_a_script_runs_docker_only_through_docker_command(
    check: ModuleType, tmp_path: Path, text: str
) -> None:
    _write(tmp_path, "scripts/bypass.py", text)
    _write(
        tmp_path,
        "scripts/docker_command.py",
        'def version():\n    return subprocess.run(["docker", "version"])\n',
    )
    _write(
        tmp_path,
        "scripts/others.py",
        'def just(argv):\n    subprocess.run([tool("just"), *argv])\n'
        'def tree(git, commit):\n    subprocess.Popen([git, "archive", commit])\n'
        'def query():\n    run_docker(["docker", "ps"])\n'
        'def watch():\n    follow_docker(["docker", "events"])\n'
        'def test(root):\n    run([tool("uv"), "run", "pytest"], root)\n'
        'def version():\n    argv = ["git", "--version"]\n    subprocess.run(argv)\n'
        'def events():\n    argv = ["docker", "events"]\n',
    )

    assert set(check.find(tmp_path)) == {("docker-command", "scripts/bypass.py")}


def test_the_baseline_only_shrinks(check: ModuleType) -> None:
    found = {("child-environment", "connector/src/a.ts"): [3, 9]}

    grown = check.problems(found, Counter({("child-environment", "connector/src/a.ts"): 1}))
    shrunk = check.problems(found, Counter({("child-environment", "connector/src/a.ts"): 3}))
    gone = check.problems({}, Counter({("child-environment", "connector/src/a.ts"): 2}))

    assert len(grown) == 1
    assert "connector/src/a.ts:3, connector/src/a.ts:9" in grown[0]
    assert "Lower it" in shrunk[0]
    assert "Remove it" in gone[0]
