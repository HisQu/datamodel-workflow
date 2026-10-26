"""Install generated configuration into the owned loopback Graph Store only."""

from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote

from rdflib import Dataset

ENDPOINT = "http://127.0.0.1:10216"


def _request(graph: str, method: str, body: bytes | None = None) -> urllib.request.Request:
    return urllib.request.Request(  # noqa: S310 - fixed loopback target
        ENDPOINT + "?graph=" + quote(graph, safe=""),
        data=body,
        method=method,
        headers={
            "Content-Type": "application/n-triples",
            "Authorization": "Bearer fictional-rs-trial-token",
        },
    )


def install(output: Path) -> int:
    """PUT every generated configuration graph; DELETE those a composed app no longer
    has (`removed_configuration_graphs` in `compose`'s manifest), so a project switched off
    leaves no configuration behind."""
    count = 0
    manifest = output / "manifest.json"
    removed = (
        json.loads(manifest.read_text(encoding="utf-8")).get("removed_configuration_graphs", [])
        if manifest.exists()
        else []
    )
    for graph in removed:
        try:
            with urllib.request.urlopen(_request(graph, "DELETE"), timeout=300):  # noqa: S310
                count += 1
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
    for path in [output / "configurations.trig", *sorted((output / "ldp").rglob("*.trig"))]:
        if not path.exists():
            continue
        data = Dataset()
        data.parse(path, format="trig")
        for graph in data.graphs():
            if not len(graph):
                continue
            request = _request(
                str(graph.identifier), "PUT", graph.serialize(format="nt", encoding="utf-8")
            )
            with urllib.request.urlopen(request, timeout=300):  # noqa: S310
                count += 1
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    print(install(parser.parse_args().output))
