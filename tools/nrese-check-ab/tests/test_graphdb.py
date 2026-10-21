"""Failure attribution and transaction isolation are essential to this comparison."""

from __future__ import annotations

from typing import TYPE_CHECKING, override

import pytest
from rdflib import Graph, Literal

from dmw_check_ab.graphdb import run_graphdb, without_times
from dmw_check_ab.graphdb_server import GraphdbServer, repository_config
from dmw_check_ab.graphdb_shacl import report_findings, transaction_probe

if TYPE_CHECKING:
    from pathlib import Path


class FakeServer(GraphdbServer):
    def __init__(self, status: int, payload: bytes) -> None:
        super().__init__("unused", "/never/read/license")
        self.status = status
        self.payload = payload
        self.calls: list[tuple[str, str]] = []

    @override
    def request(
        self,
        method: str,
        path: str,
        body: bytes = b"",
        content_type: str = "text/plain",
        *,
        accept: str = "*/*",
    ) -> tuple[int, bytes, str | None]:
        self.calls.append((method, path))
        if path.endswith("/transactions"):
            return 201, b"", "http://localhost:1/repositories/h33/transactions/1"
        if path.endswith(("action=PREPARE", "/statements")):
            return self.status, self.payload, None
        return 204, b"", None

    @override
    def create(self, repo: str, *, shacl: bool = False) -> None:
        pass

    @override
    def delete(self, repo: str) -> None:
        self.calls.append(("DELETE", repo))

    @override
    def count(self, repo: str) -> int:
        return 0


def test_outage_is_not_reported_as_inconsistency(tmp_path: Path) -> None:
    server = FakeServer(503, b"temporarily unavailable")
    with pytest.raises(RuntimeError, match="503"):
        run_graphdb(server, "ok-small", tmp_path)
    assert ("DELETE", "h33-rl") in server.calls


def test_consistency_rejection_does_not_claim_classification(tmp_path: Path) -> None:
    server = FakeServer(500, b"Consistency check cax_dw_1 failed:\nurn:x urn:type urn:A\n")
    result = run_graphdb(server, "rl-cax-dw", tmp_path)
    assert result.verdict.consistent is False
    assert not result.verdict.complete
    assert result.verdict.unsatisfiable_classes == ()
    assert result.verdict.contradiction_rules == ("cax_dw_1",)


def test_prepare_failure_still_rolls_back_and_preserves_report(tmp_path: Path) -> None:
    report = b"""@prefix sh: <http://www.w3.org/ns/shacl#> .
[] a sh:ValidationReport ; sh:conforms false ; sh:result [
 sh:focusNode <urn:h33:x> ; sh:resultMessage "bad value {?value}" ] ."""
    server = FakeServer(409, report)
    result = transaction_probe(server, "h33", b"", tmp_path, "control")
    assert result["prepare_status"] == 409
    assert result["nothing_committed"] is True
    assert server.calls[-1] == ("DELETE", "/repositories/h33/transactions/1")
    assert report_findings(report)[0]["message"] == "bad value {?value}"
    assert (tmp_path / "control-prepare.txt").read_bytes() == report
    assert not any("COMMIT" in path for _, path in server.calls)


def test_configuration_enables_checks_and_shacl_without_inference() -> None:
    config = Graph().parse(data=repository_config("h33"), format="turtle")
    assert Literal("owl2-rl") in config.objects()
    assert Literal("true") in config.objects()
    shacl = Graph().parse(data=repository_config("h33", shacl=True), format="turtle")
    assert Literal("rdf4j:ShaclSail") in shacl.objects()
    assert Literal("empty") in shacl.objects()


def test_functional_results_cannot_be_used_as_timings() -> None:
    assert without_times(
        {"cases": [{"cost": {"wall_seconds": 2}, "verdict": True}], "shacl": {"wall_seconds": 3}}
    ) == {"cases": [{"verdict": True}], "shacl": {}}
