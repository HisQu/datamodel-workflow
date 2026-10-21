"""DMW's exact additional unsatisfiable-class queries, run on GraphDB's closure.

No copied rule bodies: changes to DMW's tuple are picked up at the pinned commit.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from dmw.data.checks.consistency import _PREFIXES, UNSATISFIABLE_CLASS_RULES

if TYPE_CHECKING:
    from dmw_check_ab.graphdb_server import GraphdbServer


def dmw_unsatisfiable_queries() -> tuple[tuple[str, str, str], ...]:
    """The same SELECT DISTINCT * strings `_findings_of` submits in DMW."""
    return tuple(
        (rule.name, rule.focus, f"{_PREFIXES}SELECT DISTINCT * WHERE {{ {rule.where} }}")
        for rule in UNSATISFIABLE_CLASS_RULES
    )


def with_dmw_rules(server: GraphdbServer, repo: str) -> tuple[str, ...]:
    classes: set[str] = set()
    for _, focus, query in dmw_unsatisfiable_queries():
        reply = json.loads(server.query(repo, query))
        for row in reply["results"]["bindings"]:
            binding = row[focus]
            if binding["type"] == "uri":
                classes.add(binding["value"])
    return tuple(sorted(classes - {"http://www.w3.org/2002/07/owl#Nothing"}))
