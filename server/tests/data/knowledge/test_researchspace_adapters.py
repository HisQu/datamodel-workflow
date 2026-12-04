"""The first ResearchSpace adapters (knowledge-data.md K-13): the tool adapter runs the
reviewed generator and composer in their own environment, keeps a staged folder until it
is promoted, and turns the composer's refusal into `researchspace_projects_conflict`; the
Compose runtime reads `docker compose ps` and reports a command it cannot run. Fictional
data only; the tool test needs `tools/researchspace-config`'s environment."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pyoxigraph
import pytest

from dmw.data import Configuration, ReleaseInput, RuntimeStatus
from dmw.data.knowledge.exporters.graph_store_client import GraphStoreClient
from dmw.data.knowledge.researchspace.compose_runtime import (
    ComposeResearchSpaceRuntime,
    researchspace_answers,
    service_status,
)
from dmw.data.knowledge.researchspace.ports import ConfigurationGraph
from dmw.data.knowledge.researchspace.tool_configurator import ToolConfigurator
from dmw.kernel.config import GraphStoreTargetSettings, load_settings
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.provider_http import NoAnswer, ProviderResponse
from dmw.kernel.rdf import Iri
from tests.data.knowledge.graph_store_stand_in import GraphStoreStandIn

if TYPE_CHECKING:
    from dmw.kernel.config import ResearchSpaceSettings
    from tests.outward_http import OutwardHttpRecorder

TOOL: Final = Path(__file__).parents[4] / "tools/researchspace-config"
TOOL_PYTHON: Final = TOOL / (
    ".venv/Scripts/python.exe" if sys.platform == "win32" else ".venv/bin/python"
)
EX: Final = "http://127.0.0.1:8000/id/fictional/"
TOKEN: Final = "fictional-researchspace-store-token"  # noqa: S105 - fictional


def _settings(tmp_path: Path, **changes: object) -> ResearchSpaceSettings:
    shipped = load_settings(local_configuration_file=None).data.researchspace
    return shipped.model_copy(
        update={
            "export_target": "researchspace-store",
            "configuration_directory": tmp_path / "projects-root",
            "installed_directory": tmp_path / "installed",
            "tool_command": (str(TOOL_PYTHON), "-m"),
            "timeout_seconds": 120,
            **changes,
        }
    )


def _release(project_key: str) -> ReleaseInput:
    trig = (TOOL / "tests/fixtures/model.trig").read_bytes()
    quads = list(pyoxigraph.parse(trig, format=pyoxigraph.RdfFormat.TRIG))
    package = pyoxigraph.serialize(quads, format=pyoxigraph.RdfFormat.N_QUADS)
    assert package is not None
    return ReleaseInput(
        project_key=project_key,
        publication=EX + "publication/v1",
        package=package,
        model_graphs=(EX + "model",),
        shapes=(),
    )


@pytest.mark.asyncio
@pytest.mark.skipif(
    not TOOL_PYTHON.exists(), reason="tools/researchspace-config has no environment"
)
async def test_the_tool_generates_staged_composes_and_refuses_shared_pages(tmp_path: Path) -> None:
    configurator = ToolConfigurator(_settings(tmp_path))
    first = "0192f3a0-0000-7000-8000-000000000001"
    staged = await configurator.generate(_release(first))
    assert staged.directory.name.endswith(".staged")
    assert configurator.folder_of(first) is None  # not live until promoted
    live = await configurator.promote(staged)
    assert configurator.folder_of(first) == live
    assert not staged.directory.exists()

    configuration = await configurator.compose([live])
    assert configuration.projects == (first,)
    assert configuration.digest.startswith("sha256:")
    assert configuration.install
    assert all(entry.n_triples.read_bytes() for entry in configuration.install)
    assert (tmp_path / "installed/config/ui.prop").exists()
    assert any((tmp_path / "installed/data/templates").iterdir())

    second = "0192f3a0-0000-7000-8000-000000000002"
    other = await configurator.promote(await configurator.generate(_release(second)))
    with pytest.raises(DmwError) as refused:
        await configurator.compose([live, other])
    assert refused.value.code is ErrorCode.RESEARCHSPACE_PROJECTS_CONFLICT
    assert refused.value.details["projects"] == sorted([first, second])
    assert "Template:" + EX + "Person" in refused.value.details["resources"]  # type: ignore[operator]


@pytest.mark.asyncio
@pytest.mark.skipif(
    not TOOL_PYTHON.exists(), reason="tools/researchspace-config has no environment"
)
async def test_a_release_the_generator_refuses_is_a_configuration_failure(tmp_path: Path) -> None:
    configurator = ToolConfigurator(_settings(tmp_path))
    release = _release("0192f3a0-0000-7000-8000-000000000003")
    broken = ReleaseInput(
        project_key=release.project_key,
        publication=release.publication,
        package=release.package,
        model_graphs=(EX + "absent-model",),
        shapes=(),
    )
    with pytest.raises(DmwError) as failed:
        await configurator.generate(broken)
    assert failed.value.code is ErrorCode.RESEARCHSPACE_CONFIGURATION_FAILED
    assert "absent-model" in str(failed.value.details["tool"])


def test_compose_ps_output_in_both_forms() -> None:
    assert (
        service_status('[{"Service":"researchspace","State":"running"}]') is RuntimeStatus.RUNNING
    )
    assert (
        service_status('{"Service":"researchspace","State":"running"}\n') is RuntimeStatus.RUNNING
    )
    assert service_status('{"Service":"researchspace","State":"exited"}') is RuntimeStatus.STOPPED
    assert service_status("") is RuntimeStatus.STOPPED
    assert service_status("not json") is RuntimeStatus.UNREACHABLE


@pytest.mark.asyncio
async def test_the_runtime_installs_through_the_store_target_then_restarts(tmp_path: Path) -> None:
    """The configuration graphs go to the export target DMW names, with its token; the
    restart of a stack that is not there is `researchspace_unavailable` at `restart`."""
    graph = "http://www.researchspace.org/resource/dmw/projects/p/config/x"
    n_triples = tmp_path / "00000.nt"
    n_triples.write_bytes(f"<{graph}> <{EX}p> <{EX}o> .\n".encode())
    configuration = Configuration(
        digest="sha256:" + "0" * 64,
        projects=("p",),
        install=(ConfigurationGraph(graph, n_triples),),
        remove=(EX + "gone",),
    )
    shipped = load_settings(local_configuration_file=None)
    with GraphStoreStandIn(0, token=TOKEN) as stand_in:
        target = GraphStoreTargetSettings.model_validate(
            {
                "id": "rs",
                "title": "RS store",
                "kind": "graph_store",
                "endpoint": stand_in.endpoint,
                "bearer_token": TOKEN,
            }
        )
        settings = _settings(tmp_path)
        settings = settings.model_copy(
            update={
                "runtime": settings.runtime.model_copy(
                    update={"compose_file": tmp_path / "no-stack.yml", "ready_url": ""}
                )
            }
        )
        timeout = shipped.data.exports.request_timeout_seconds
        runtime = ComposeResearchSpaceRuntime(
            settings, GraphStoreClient(target, timeout_seconds=timeout)
        )
        with pytest.raises(DmwError) as unavailable:
            await runtime.apply_configuration(configuration)
        assert stand_in.puts == [graph]
    assert unavailable.value.code is ErrorCode.RESEARCHSPACE_UNAVAILABLE
    assert unavailable.value.details["step"] == "restart"


@pytest.mark.asyncio
async def test_without_a_store_target_nothing_is_installed(tmp_path: Path) -> None:
    runtime = ComposeResearchSpaceRuntime(_settings(tmp_path), None)
    with pytest.raises(DmwError) as missing:
        await runtime.apply_configuration(
            Configuration(digest="sha256:" + "0" * 64, projects=(), install=(), remove=())
        )
    assert missing.value.code is ErrorCode.RESEARCHSPACE_NOT_CONFIGURED


STALLED: Final = NoAnswer("TimeoutError", timed_out=True)
GRAPH_URL: Final = (
    "http://127.0.0.1:8080/dataset/data?graph="
    "http%3A%2F%2F127.0.0.1%3A8000%2Fid%2Ffictional%2Fmodel%23v1"
)


def _store(token: str = TOKEN) -> GraphStoreClient:
    target = GraphStoreTargetSettings.model_validate(
        {
            "id": "researchspace-store",
            "title": "ResearchSpace's store",
            "kind": "graph_store",
            "endpoint": "http://127.0.0.1:8080/dataset/data",
            "bearer_token": token,
        }
    )
    return GraphStoreClient(target, timeout_seconds=7)


@pytest.mark.asyncio
async def test_the_graph_store_names_one_graph_and_its_token_only_in_the_header(
    outward_http: OutwardHttpRecorder,
) -> None:
    # Spec: K-7, the SPARQL 1.1 Graph Store HTTP Protocol: `?graph=<IRI>` per named graph,
    # N-Triples bodies, within the export time limit; the bearer token goes only into the
    # header. A write is answered by its status alone; only a read takes the body.
    outward_http.answers += [ProviderResponse(200, b"<a> <b> <c> .\n"), ProviderResponse(201, b"")]
    graph = Iri(EX + "model#v1")
    store = _store()

    assert await store.read(graph) == b"<a> <b> <c> .\n"
    assert await store.replace(graph, b"<a> <b> <d> .\n") == 201
    await store.delete(graph)
    await _store(token="").delete(graph)

    bearer = {"Authorization": f"Bearer {TOKEN}"}
    n_triples = "application/n-triples"
    assert [
        (sent.timeout_seconds, sent.request.method, sent.request.url, sent.read_body)
        for sent in outward_http.sent
    ] == [
        (7, "GET", GRAPH_URL, True),
        (7, "PUT", GRAPH_URL, False),
        (7, "DELETE", GRAPH_URL, False),
        (7, "DELETE", GRAPH_URL, False),
    ]
    assert [(sent.request.headers, sent.request.body) for sent in outward_http.sent] == [
        ({"Accept": n_triples, **bearer}, None),
        ({"Content-Type": f"{n_triples}; charset=utf-8", **bearer}, b"<a> <b> <d> .\n"),
        (bearer, None),
        ({}, None),
    ]
    assert TOKEN not in repr(outward_http.sent)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "answer",
    [ProviderResponse(200, b"", STALLED), ProviderResponse(404, b""), STALLED],
)
async def test_a_graph_the_target_cannot_hand_over_whole_reads_as_unread(
    outward_http: OutwardHttpRecorder, answer: ProviderResponse | NoAnswer
) -> None:
    # Spec: a read-back that broke off is unread, never a shorter graph whose digest would
    # let an export overwrite what the target holds beyond it.
    outward_http.answers.append(answer)

    assert await _store().read(Iri(EX + "model#v1")) is None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("answer", "status", "reason"),
    [
        (ProviderResponse(500, b""), 500, "refused"),
        (NoAnswer("URLError", timed_out=False), None, "URLError"),
    ],
)
async def test_a_graph_the_target_does_not_take_is_export_target_failed(
    outward_http: OutwardHttpRecorder,
    answer: ProviderResponse | NoAnswer,
    status: int | None,
    reason: str,
) -> None:
    outward_http.answers.append(answer)

    with pytest.raises(DmwError) as raised:
        await _store().replace(Iri(EX + "model#v1"), b"")

    assert raised.value.code is ErrorCode.EXPORT_TARGET_FAILED
    assert (raised.value.details["status"], raised.value.details["reason"]) == (status, reason)


@pytest.mark.asyncio
async def test_researchspace_counts_as_up_on_a_redirect_to_its_sign_in(
    outward_http: OutwardHttpRecorder,
) -> None:
    # Spec: K-13's ready wait: any status below a server error means ResearchSpace answers;
    # the probe takes the status alone, within five seconds per try.
    outward_http.answers.append(ProviderResponse(302, b""))

    assert await researchspace_answers("http://127.0.0.1:10217/", within_seconds=1)

    [sent] = outward_http.sent
    assert (sent.timeout_seconds, sent.request.method, sent.request.url, sent.read_body) == (
        5,
        "GET",
        "http://127.0.0.1:10217/",
        False,
    )
