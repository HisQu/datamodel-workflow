"""Install generated configuration into the owned loopback Graph Store only."""

from __future__ import annotations

import argparse
import urllib.request
from pathlib import Path
from urllib.parse import quote

from rdflib import Dataset

ENDPOINT = "http://127.0.0.1:10216"


def install(output: Path) -> int:
    count = 0
    for path in [output / "configurations.trig", *sorted((output / "ldp").rglob("*.trig"))]:
        if not path.exists():
            continue
        data = Dataset()
        data.parse(path, format="trig")
        for graph in data.graphs():
            if not len(graph):
                continue
            request = urllib.request.Request(  # noqa: S310 - fixed loopback target
                ENDPOINT + "?graph=" + quote(str(graph.identifier), safe=""),
                data=graph.serialize(format="nt", encoding="utf-8"),
                method="PUT",
                headers={
                    "Content-Type": "application/n-triples",
                    "Authorization": "Bearer fictional-rs-trial-token",
                },
            )
            with urllib.request.urlopen(request, timeout=300):  # noqa: S310
                count += 1
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    print(install(parser.parse_args().output))
