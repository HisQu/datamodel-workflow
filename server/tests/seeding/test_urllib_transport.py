"""A slow import may opt into a longer wait without changing every client's default; a loader
writes to a DMW on this PC unless a deploy recipe names the server (F144)."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.urllib_transport import UrllibTransport

@pytest.mark.parametrize(
    "origin",
    ["http://127.0.0.1:8000", "http://127.0.0.2:8000", "http://localhost:5173", "http://[::1]:8000",
     "https://localhost:18443"],
)  # fmt: skip
def test_a_server_on_this_pc_is_a_target(origin: str, monkeypatch: pytest.MonkeyPatch) -> None:
    # Spec: F144: loaders and staged worlds write to a DMW on this PC, a sandbox's, the dev
    # server, Docker's, or a rehearsal reached through `fleet forward`.
    monkeypatch.delenv("DEPLOY_ORIGIN", raising=False)
    assert UrllibTransport(origin).origin == origin


def test_a_server_elsewhere_is_a_target_only_when_the_deploy_recipe_names_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Spec: F144 (Johannes, 2 Nov 2026), "the autoamted sandbox tests need to make sure they don't
    # actuallyconnect to the productio ndatabase or clutter anything": agent and sandbox runs
    # can't reach production as a target unless a deploy recipe asks for it, for exactly that
    # server (`just deploy-load`, docs/deploy.md D-7). Production is one such server.
    monkeypatch.delenv("DEPLOY_ORIGIN", raising=False)
    with pytest.raises(SeedingFailedError, match="F144"):
        UrllibTransport("https://dmw.example.org")
    monkeypatch.setenv("DEPLOY_ORIGIN", "https://other.example.org")
    with pytest.raises(SeedingFailedError, match="F144"):
        UrllibTransport("https://dmw.example.org")
    monkeypatch.setenv("DEPLOY_ORIGIN", "https://DMW.example.org/")
    assert UrllibTransport("https://dmw.example.org").origin == "https://dmw.example.org"
