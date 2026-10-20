"""RS-trial only (not part of DMW): push the fictional release from test_real_exchange to
ResearchSpace's /rdf-graph-store with the production GraphStoreExporter, unchanged.

ResearchSpace answers unauthenticated requests with a login redirect and accepts Basic
auth, while the exporter only sends Bearer. A urllib handler adds the Basic header so the
exporter code itself runs as shipped. RS_TRIAL_BEARER instead pushes straight to QLever.
Copy into a snapshot's server/tests/data/knowledge/ to run. Fictional accounts and data only.
"""
# ruff: noqa: S101, ASYNC240 - a test helper, as under server/tests

from __future__ import annotations

import base64
import os
import urllib.request
from pathlib import Path

import pytest
from pydantic import SecretStr
from tests.data.knowledge.test_real_exchange import release_package

from dmw.data import PackageFormat
from dmw.data.knowledge.exporters.graph_store import GraphStoreExporter
from dmw.data.knowledge.graphs.packages import serialise_package
from dmw.kernel.config import GraphStoreTargetSettings

pytestmark = pytest.mark.asyncio
RS_ENV = {
    k: os.environ[k]
    for k in ("RS_TRIAL_GSP_URL", "RS_TRIAL_BASIC", "RS_TRIAL_OUT", "RS_TRIAL_BEARER")
    if k in os.environ
}


class BasicAuth(urllib.request.BaseHandler):
    def __init__(self, user_password: str) -> None:
        self.header = "Basic " + base64.b64encode(user_password.encode()).decode()

    def http_request(self, request: urllib.request.Request) -> urllib.request.Request:
        request.add_unredirected_header("Authorization", self.header)
        return request


@pytest.mark.mongo_integration
async def test_rs_trial_export(tmp_path: Path) -> None:
    url = RS_ENV.get("RS_TRIAL_GSP_URL")
    if not url:
        pytest.skip("Set RS_TRIAL_GSP_URL")
    package = await release_package(tmp_path)
    out = Path(RS_ENV["RS_TRIAL_OUT"])
    out.mkdir(parents=True, exist_ok=True)
    all_quads = tuple(q for quads in package.graphs.values() for q in quads)
    (out / "release.nq").write_bytes(serialise_package(all_quads, PackageFormat.N_QUADS))
    (out / "release.trig").write_bytes(serialise_package(all_quads, PackageFormat.TRIG))
    if "RS_TRIAL_BASIC" in RS_ENV:
        urllib.request.install_opener(
            urllib.request.build_opener(BasicAuth(RS_ENV["RS_TRIAL_BASIC"]))
        )
    exporter = GraphStoreExporter(
        GraphStoreTargetSettings(
            id="researchspace",
            title="ResearchSpace trial",
            kind="graph_store",
            endpoint=url,
            bearer_token=SecretStr(RS_ENV.get("RS_TRIAL_BEARER", "")),
        ),
        timeout_seconds=60,
    )
    first = await exporter.export(package)
    again = await exporter.export(package)
    lines = [f"{r.graph} {r.status} {r.triples} {r.digest}" for r in first]
    (out / "receipts.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    assert [(r.graph, r.digest) for r in first] == [(r.graph, r.digest) for r in again]
    assert len(first) == 3
