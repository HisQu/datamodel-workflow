"""`dmw-seed-processes --project-id`: load into exactly one project, never make one."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

from dmw.seeding import command

if TYPE_CHECKING:
    from pathlib import Path


# Spec: the orchestrator, 3 Nov 2026, from the live demo load: the deployed server held two
# projects named "RG", so a load by name stopped ("rename all but one"), and Johannes named the
# project to load into by its address. A load given `--project-id` writes into that project
# alone: it hands the ID to `seed_processes`, which then neither looks a project up by name nor
# makes one. `--project` and `--project-id` exclude each other, and one of them is required.
def test_a_load_by_project_id_writes_into_that_project(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seen: dict[str, object] = {}

    def seed_processes(_api: object, _seed: object, **kwargs: object) -> object:
        seen.update(kwargs)
        return SimpleNamespace()

    monkeypatch.setattr(
        command, "read_process_seed", lambda *_a, **_k: SimpleNamespace(libraries=[])
    )
    monkeypatch.setattr(command, "read_password", lambda **_k: "fictional")
    monkeypatch.setattr(
        command, "DmwApiClient", lambda _transport: SimpleNamespace(log_in=lambda *_a: "ada")
    )
    monkeypatch.setattr(command, "UrllibTransport", lambda *_a: None)
    monkeypatch.setattr(command, "seed_libraries", lambda *_a, **_k: [])
    monkeypatch.setattr(command, "seed_processes", seed_processes)
    monkeypatch.setattr(command, "_report_text", lambda *_a: "")

    project_id = "01a18638-ca3a-7710-b396-c774fad42287"
    arguments = ["--project-id", project_id, "--email", "ada@example.invalid"]
    assert command.main([*arguments, "--seed-directory", str(tmp_path)]) == 0
    assert seen["project_id"] == project_id


def test_project_and_project_id_exclude_each_other() -> None:
    both = ["--project", "RG", "--project-id", "01a1", "--email", "ada@example.invalid"]
    with pytest.raises(SystemExit):
        command.main(both)
    with pytest.raises(SystemExit):
        command.main(["--email", "ada@example.invalid"])
