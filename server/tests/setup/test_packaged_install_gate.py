"""PK-0: packaging and library changes require an installed-connector check in the gate.

Unrelated changes state their skip reason; a failed recipe must fail the gate.
"""

from __future__ import annotations

import contextlib
import importlib
import subprocess
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path

# Like the other setup tests, load standalone scripts at runtime: they are not server packages.
packaged_install = importlib.import_module("gate_runner.packaged_install")
common = importlib.import_module("gate_runner.common")
phase_models = importlib.import_module("gate_runner.phases")
sample_run = importlib.import_module("gate_runner.runs").GateRun("dmw-gate-test", 1)


@pytest.mark.parametrize(
    ("path", "required"),
    [
        ("connector/src/tools/python/uvProgram.ts", True),
        ("connector/packaging/unix/install.sh", True),
        ("versions.toml", True),
        (".github/workflows/connector-release.yml", True),
        ("server/seed/library/items/tools/merge-rankings.py", True),
        ("tools/text-corpus/pyproject.toml", True),
        ("scripts/tool_wheels.toml", True),
        ("scripts/gate_runner/cli.py", True),
        ("justfile", True),
        ("frontend/src/main.tsx", False),
        ("docs/connector-release.md", False),
    ],
)
def test_changes_that_can_break_an_install_require_the_stage(path: str, *, required: bool) -> None:
    assert packaged_install.touches_package([path]) is required


def test_unrelated_work_states_why_it_runs_no_install(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def unexpected(*_args: object, **_kwargs: object) -> None:
        pytest.fail("Unrelated work must start no packaged install")

    monkeypatch.setattr(packaged_install, "run", unexpected)
    packaged_install.check(
        tmp_path,
        phase_models.PhaseLog("test", "head", phase_models.Scope.FULL),
        sample_run,
        selected=False,
    )
    assert "SKIP test-connector-install-linux: no connector" in capsys.readouterr().out


def test_a_failed_installed_tool_fails_the_gate_phase(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failed(*_args: object, **_kwargs: object) -> None:
        message = "installed Python unavailable"
        raise common.GateError(message)

    monkeypatch.setattr(packaged_install, "run", failed)
    monkeypatch.setattr(packaged_install, "tool", lambda name: name)
    monkeypatch.setattr(packaged_install, "remove_run", lambda *_args: [])
    monkeypatch.setattr(packaged_install, "docker_lines", lambda *_args: [])
    phases = phase_models.PhaseLog("test", "head", phase_models.Scope.FULL)
    with pytest.raises(common.GateError, match="installed Python unavailable"):
        packaged_install.check(tmp_path, phases, sample_run, selected=True)
    assert phases.phases[-1].status is phase_models.PhaseStatus.FAILED


# Spec: BV-7(2): both just recipes pass the captured labels, and clean up even on interrupt.
@pytest.mark.parametrize("stage", ["packaged", "visible"])
def test_interrupt_cleans_the_labelled_gate_resources_even_without_the_shell_trap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stage: str
) -> None:
    local_run = importlib.import_module("gate_runner.local_run")
    monkeypatch.setenv("FLEET_JOB", "fictional-job")
    gate_run = local_run.GateRun.new()
    commands: list[list[str]] = []
    cleaned: list[str] = []
    image_commands: list[tuple[str, ...]] = []

    def interrupted(argv: list[str], *_args: object, **_kwargs: object) -> None:
        commands.append(argv)
        raise KeyboardInterrupt

    def cleanup(_docker: str, run_id: str) -> list[str]:
        cleaned.append(run_id)
        return []

    def images(_docker: str, *argv: str) -> list[str]:
        image_commands.append(argv)
        return ["owned-image"] if argv[:2] == ("image", "ls") else []

    for module in (local_run, packaged_install):
        monkeypatch.setattr(module, "run", interrupted)
        monkeypatch.setattr(module, "tool", lambda name: name)
        monkeypatch.setattr(module, "remove_run", cleanup)
    monkeypatch.setattr(packaged_install, "docker_lines", images)
    phases = phase_models.PhaseLog("test", "head", phase_models.Scope.FULL)
    if stage == "packaged":
        with pytest.raises(KeyboardInterrupt):
            packaged_install.check(tmp_path, phases, gate_run, selected=True)
    else:
        with pytest.raises(KeyboardInterrupt):
            local_run.visible_ids(tmp_path, "docker", gate_run, phases)
    assert commands[0][1] == (
        f"stack_labels=dmw.owner=gate dmw.gate-run={gate_run.run_id} "
        f"dmw.gate-started={gate_run.started} fleet.job=fictional-job"
    )
    assert commands[0][1] == f"stack_labels={gate_run.stack_labels}"
    assert cleaned == [gate_run.run_id]
    if stage == "packaged":
        assert f"label=dmw.gate-run={gate_run.run_id}" in image_commands[0]
        assert image_commands[-1] == ("image", "rm", "owned-image")


def test_the_builder_static_gate_states_why_it_does_not_run_packaged_runtime_checks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    local_run = importlib.import_module("gate_runner.local_run")
    arguments = cli.parser().parse_args(["--static-only", "--packaged-install", "run"])

    def unexpected(*_args: object, **_kwargs: object) -> None:
        pytest.fail("The builder's static gate must start no packaged runtime stack")

    monkeypatch.setattr(local_run, "prepare_snapshot", lambda *_args: None)
    monkeypatch.setattr(local_run, "run", lambda *_args, **_kwargs: "")
    monkeypatch.setattr(local_run.packaged_install, "check", unexpected)
    phases = phase_models.PhaseLog("test", "head", phase_models.Scope.STATIC_ONLY)
    assert (
        local_run.run_in_snapshot(
            arguments,
            tmp_path / "snapshot",
            tmp_path / "results",
            phases,
            [],
            "static checks",
            lambda *_args: None,
            node=False,
        )
        == 0
    )
    assert "--static-only excludes packaged runtime checks" in capsys.readouterr().out


def test_scoped_static_jobs_keep_their_database_free_fleet_requirements(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fleet = importlib.import_module("gate_runner.fleet")
    monkeypatch.setattr(fleet.gta_input, "fleet_input", dict)
    spec = fleet.job("linux", "a" * 40, tmp_path, ["--packaged-install", "run"], None)
    assert "docker" not in spec["requires"].get("has", [])


def test_the_full_gate_with_the_installed_check_stays_on_the_local_stack_host(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A job-level `has` replaces the kind's, so dmw.gate-local's own host pin would go and a
    shared host could take the job (29 Oct, `dmw-gate-this-pc-6e62750e-0c19` refused)."""
    fleet = importlib.import_module("gate_runner.fleet")
    monkeypatch.setattr(fleet.gta_input, "fleet_input", dict)
    spec = fleet.job("this-pc", "a" * 40, tmp_path, ["--packaged-install", "run"], None)
    assert spec["kind"] == "dmw.gate-local"
    assert "has" not in spec["requires"]
    assert spec["requires"]["ram_gb"] >= 5


# Spec: BV-4 runs packaged then visible-ids before static/database work; either failure stops it.
@pytest.mark.parametrize("failure", [None, "packaged", "visible"])
def test_a_full_gate_runs_kraris_stages_first_and_stops_on_their_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure: str | None,
    capsys: pytest.CaptureFixture[str],
) -> None:
    local_run = importlib.import_module("gate_runner.local_run")
    arguments = (
        importlib.import_module("gate_runner.cli")
        .parser()
        .parse_args(["--only-mongo", "--packaged-install", "run"])
    )
    dispatched: list[str] = []

    def stage(name: str) -> contextlib.AbstractContextManager[None]:
        dispatched.append(name)
        if name == failure:
            raise common.GateError(name)
        return contextlib.nullcontext()

    monkeypatch.setattr(local_run, "tool", lambda name: name)
    monkeypatch.setattr(local_run, "nrese_image_tag", lambda: "nrese")
    monkeypatch.setattr(local_run, "head", lambda **_kw: "head")
    monkeypatch.setattr(
        local_run, "git_show", lambda _r, name: (common.ROOT / name).read_text(encoding="utf-8")
    )
    monkeypatch.setattr(local_run, "prepare_snapshot", lambda *_a: None)
    monkeypatch.setattr(local_run, "install_node_packages", lambda *_a: None)
    monkeypatch.setattr(local_run, "run", lambda *_a, **_kw: "")
    monkeypatch.setattr(local_run.packaged_install, "check", lambda *_a, **_kw: stage("packaged"))
    monkeypatch.setattr(local_run, "visible_ids", lambda *_a: stage("visible"))
    monkeypatch.setattr(local_run, "static_checks_beside", lambda *_a: stage("static"))
    monkeypatch.setattr(local_run, "test_against_databases", lambda *_a, **_kw: stage("databases"))
    monkeypatch.setattr(local_run, "forbidden_outcomes", lambda *_a: [])
    with pytest.raises(common.GateError, match=failure) if failure else contextlib.nullcontext():
        assert (
            local_run.gate(arguments, tmp_path / "snapshot", tmp_path / "results", sample_run) == 0
        )
    printed = capsys.readouterr().out
    assert printed.index(packaged_install.RECIPE) < printed.index(local_run.VISIBLE_IDS_RECIPE)
    assert printed.index(local_run.VISIBLE_IDS_RECIPE) < printed.index(local_run.CHECK_RECIPE)
    assert dispatched == (
        ["packaged"]
        if failure == "packaged"
        else ["packaged", "visible"]
        if failure
        else ["packaged", "visible", "static", "databases"]
    )


def test_scope_keeps_earlier_connector_changes_after_a_docs_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Scope covers the whole unmerged branch, not only its last commit."""

    def git(*args: str) -> None:
        subprocess.run([common.tool("git"), *args], cwd=tmp_path, check=True, capture_output=True)  # noqa: S603

    git("init")
    git("config", "user.name", "Fictional packager")
    git("config", "user.email", "packager@example.invalid")
    (tmp_path / "README.md").write_text("Initial\n")
    git("add", ".")
    git("commit", "-m", "Initial")
    git("update-ref", "refs/remotes/origin/v2", "HEAD")
    (tmp_path / "connector").mkdir()
    (tmp_path / "connector" / "runtime.ts").write_text("export {};\n")
    git("add", ".")
    git("commit", "-m", "Connector change")
    (tmp_path / "README.md").write_text("Later docs\n")
    git("add", ".")
    git("commit", "-m", "Docs after connector")
    monkeypatch.setattr(packaged_install, "ROOT", tmp_path)
    assert packaged_install.needed()
