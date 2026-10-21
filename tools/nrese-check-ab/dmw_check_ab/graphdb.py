"""Internal GraphDB Free arm: same cases, no database, one short fleet experiment."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import sys
import time
from pathlib import Path

from dmw_check_ab.cases import build_case, case_ids
from dmw_check_ab.dmw_side import run_dmw
from dmw_check_ab.graphdb_rules import with_dmw_rules
from dmw_check_ab.graphdb_server import GraphdbServer
from dmw_check_ab.graphdb_shacl import run_shacl
from dmw_check_ab.harness import failed_run
from dmw_check_ab.nrese_draft import n_triples
from dmw_check_ab.results import Cost, PhaseSeconds, SideRun, Verdict

UNSAT_QUERY = """PREFIX owl: <http://www.w3.org/2002/07/owl#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT DISTINCT ?c WHERE {
 { ?c rdfs:subClassOf owl:Nothing } UNION
 { ?c owl:equivalentClass owl:Nothing } UNION
 { owl:Nothing owl:equivalentClass ?c }
 FILTER(isIRI(?c) && ?c != owl:Nothing)
} ORDER BY ?c"""


def consistency_rules(payload: bytes) -> tuple[str, ...]:
    """Only the server's structured consistency-check wording is a logical rejection.

    11.5.1 says `Consistency check cax_dw_1 failed:`, not `Consistency check failed`.
    Keep the concrete rule ids, rather than classifying an arbitrary HTTP 500.
    """
    matches = re.findall(rb"(?m)^Consistency check ([A-Za-z0-9_]+) failed:", payload)
    return tuple(sorted({rule.decode() for rule in matches}))


def run_graphdb(
    server: GraphdbServer, case_id: str, out: Path, *, dmw_extra_rules: bool = False
) -> SideRun:
    case = build_case(case_id)
    text, triples = n_triples(case.sources)
    repo = "h33-rl"
    server.create(repo)
    try:
        started = time.perf_counter()
        status, payload, _ = server.request(
            "POST", f"/repositories/{repo}/statements", text.encode(), "application/n-triples"
        )
        load_seconds = time.perf_counter() - started
        (out / f"{case_id}-load.txt").write_bytes(payload)
        rejection = payload.decode(errors="replace")
        if not 200 <= status < 300:
            # An arbitrary HTTP failure must never masquerade as a logical contradiction.
            rules = consistency_rules(payload)
            if not rules:
                message = f"Load HTTP {status}: {rejection[:2000]}"
                raise RuntimeError(message)
            verdict = Verdict(
                consistent=False,
                unsatisfiable_classes=(),
                asserted_triples=triples,
                complete=False,
                contradiction_rules=rules,
                notes=("RL consistency gate rejected; classification unavailable",),
            )
            classification_seconds = 0.0
        else:
            started = time.perf_counter()
            if dmw_extra_rules:
                unsat = with_dmw_rules(server, repo)
            else:
                reply = json.loads(server.query(repo, UNSAT_QUERY))
                unsat = tuple(row["c"]["value"] for row in reply["results"]["bindings"])
            classification_seconds = time.perf_counter() - started
            verdict = Verdict(
                consistent=True,
                unsatisfiable_classes=unsat,
                asserted_triples=triples,
                closure_triples=server.count(repo),
                notes=(
                    "OWL 2 RL; DMW's identical extra unsatisfiable-class SPARQL queries; no DL"
                    if dmw_extra_rules
                    else "OWL 2 RL only; query of entailed subclass/equivalence to owl:Nothing; "
                    "no DL classification and no DMW post-processing",
                ),
            )
        return SideRun(
            case_id=case_id,
            side="graphdb-free-dmw-rules" if dmw_extra_rules else "graphdb-free",
            verdict=verdict,
            cost=Cost(wall_seconds=load_seconds + classification_seconds),
            phases=(
                PhaseSeconds(name="load + RL commit gate", seconds=load_seconds),
                PhaseSeconds(
                    name="query entailed unsatisfiable classes", seconds=classification_seconds
                ),
            ),
            detail=f"HTTP {status}; input sha256 {hashlib.sha256(text.encode()).hexdigest()}; "
            "one warm server, fresh repository, one run; startup/create/delete excluded",
        )
    finally:
        server.delete(repo)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default="ontotext/graphdb:11.5.1")
    parser.add_argument("--license-path", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--case", action="append", dest="cases")
    parser.add_argument(
        "--functional",
        action="store_true",
        help="correctness only: suppress timing figures outside the host window",
    )
    options = parser.parse_args()
    out: Path = options.out
    out.mkdir(parents=True, exist_ok=True)
    result: dict[str, object] = {
        "visibility": "internal, not for publication",
        "host": platform.platform(),
        "image": options.image,
        "functional_only": options.functional,
        "limits": "1 CPU; 1536 MiB heap; 3 GiB container; serial calls (Free: 2 queries)",
    }
    cases: list[dict[str, object]] = []
    with GraphdbServer(options.image, options.license_path) as server:
        result["image_id"] = server.docker(
            "image", "inspect", "--format", "{{.Id}}", options.image
        ).stdout.strip()
        for case_id in options.cases or case_ids():
            sys.stderr.write(f"{case_id}\n")
            dmw = run_dmw(case_id, "engine", 1)
            try:
                graphdb = run_graphdb(server, case_id, out)
            except Exception as error:  # noqa: BLE001 - a failed arm is recorded
                graphdb = failed_run(case_id, "graphdb-free", error)
            cases.append(
                {
                    "case_id": case_id,
                    "dmw": dmw.model_dump(mode="json"),
                    "graphdb": graphdb.model_dump(mode="json"),
                }
            )
            result["cases"] = cases
            write_result(out, result, functional=options.functional)
        try:
            result["shacl"] = run_shacl(server, out)
        except Exception as error:  # noqa: BLE001 - preserve all reasoning results
            result["shacl_failure"] = f"{type(error).__name__}: {error}"
    result["container_removed"] = True
    write_result(out, result, functional=options.functional)
    return 0


def write_result(out: Path, result: dict[str, object], *, functional: bool) -> None:
    payload = json.dumps(result, indent=2)
    if functional:
        # Keep correctness evidence without inviting use of timings from a forbidden window.
        payload = json.dumps(without_times(json.loads(payload)), indent=2)
    (out / "graphdb.json").write_text(payload + "\n", encoding="utf-8")


def without_times(value: object) -> object:
    if isinstance(value, dict):
        return {
            key: without_times(item)
            for key, item in value.items()
            if key not in {"cost", "phases", "detail", "wall_seconds"}
        }
    if isinstance(value, list):
        return [without_times(item) for item in value]
    return value


if __name__ == "__main__":
    raise SystemExit(main())
