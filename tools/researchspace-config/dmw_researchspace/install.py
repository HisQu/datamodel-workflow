"""Install generated configuration into the owned loopback Graph Store only: the manual,
single-project path. DMW's server installs a published release's configuration through the
store's configured target itself (knowledge-data.md K-13)."""

from __future__ import annotations

import argparse
import urllib.request
from pathlib import Path
from urllib.parse import quote

from dmw_researchspace.app_files import configuration_graphs

ENDPOINT = "http://127.0.0.1:10216"


def install(output: Path) -> int:
    count = 0
    for graph in configuration_graphs(output):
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
