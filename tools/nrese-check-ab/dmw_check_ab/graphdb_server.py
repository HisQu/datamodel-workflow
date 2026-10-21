"""A disposable GraphDB Free server. License bytes never enter the harness."""

from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import TYPE_CHECKING, Self

if TYPE_CHECKING:
    from types import TracebackType


class GraphdbServer:
    def __init__(self, image: str, license_path: str) -> None:
        self.image = image
        self.license_path = license_path
        self.name = "dmw-h33-graphdb"
        self.base_url = ""

    def __enter__(self) -> Self:
        cgroup = (
            ["--cgroup-parent", os.environ["FLEET_SLICE"]] if "FLEET_SLICE" in os.environ else []
        )
        self.docker(
            "run",
            "--detach",
            "--rm",
            "--name",
            self.name,
            "--cpus",
            "1",
            "--memory",
            "3g",
            "--memory-swap",
            "3g",
            "--publish",
            "127.0.0.1::7200",
            "--env",
            "GDB_HEAP_SIZE=1536m",
            "--env",
            "GDB_JAVA_OPTS=-Dgraphdb.license.file=/license/graphdb.license "
            "-XX:ActiveProcessorCount=1",
            "--mount",
            f"type=bind,source={self.license_path},target=/license/graphdb.license,readonly",
            *cgroup,
            self.image,
        )
        try:
            port = self.docker("port", self.name, "7200/tcp").stdout.strip().rsplit(":", 1)[1]
            self.base_url = f"http://127.0.0.1:{port}"
            deadline = time.monotonic() + 180
            while time.monotonic() < deadline:
                try:
                    if self.request("GET", "/rest/repositories")[0] == 200:
                        return self
                except OSError:
                    pass
                time.sleep(1)
            message = "GraphDB did not start in 180 seconds"
            raise TimeoutError(message)  # noqa: TRY301 - startup failure must remove the container
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.docker("rm", "--force", "--volumes", self.name, check=False)

    @staticmethod
    def docker(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603 - explicit docker argument list
            ["docker", *args],  # noqa: S607 - same docker CLI as the other harness arms
            capture_output=True,
            text=True,
            check=check,
        )

    def request(
        self,
        method: str,
        path: str,
        body: bytes = b"",
        content_type: str = "text/plain",
        *,
        accept: str = "*/*",
    ) -> tuple[int, bytes, str | None]:
        request = urllib.request.Request(  # noqa: S310 - loopback container URL
            self.base_url + path,
            data=body,
            method=method,
            headers={"Content-Type": content_type, "Accept": accept},
        )
        try:
            with urllib.request.urlopen(request, timeout=120) as response:  # noqa: S310
                return response.status, response.read(), response.headers.get("Location")
        except urllib.error.HTTPError as error:
            return error.code, error.read(), None

    def create(self, repo: str, *, shacl: bool = False) -> None:
        config = repository_config(repo, shacl=shacl).encode()
        boundary = "dmw-h33-config-boundary"
        body = (
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="config"; '
                'filename="repo.ttl"\r\nContent-Type: text/turtle\r\n\r\n'
            ).encode()
            + config
            + f"\r\n--{boundary}--\r\n".encode()
        )
        status, payload, _ = self.request(
            "POST", "/rest/repositories", body, f"multipart/form-data; boundary={boundary}"
        )
        require_success(status, payload)

    def delete(self, repo: str) -> None:
        status, payload, _ = self.request("DELETE", f"/rest/repositories/{repo}")
        require_success(status, payload)

    def query(self, repo: str, query: str) -> bytes:
        body = urllib.parse.urlencode({"query": query}).encode()
        status, payload, _ = self.request(
            "POST",
            f"/repositories/{repo}",
            body,
            "application/x-www-form-urlencoded",
            accept="application/sparql-results+json",
        )
        require_success(status, payload)
        return payload

    def count(self, repo: str) -> int:
        result = json.loads(self.query(repo, "SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }"))
        return int(result["results"]["bindings"][0]["n"]["value"])


def require_success(status: int, payload: bytes) -> None:
    if not 200 <= status < 300:
        message = f"GraphDB HTTP {status}: {payload[:2000].decode(errors='replace')}"
        raise RuntimeError(message)


def repository_config(repo: str, *, shacl: bool = False) -> str:
    delegate = '''sail:sailType "graphdb:Sail" ;
        graphdb:ruleset "RULESET" ; graphdb:check-for-inconsistencies "CHECK" ;
        graphdb:repository-type "file-repository" ; graphdb:storage-folder "storage" ;
        graphdb:entity-index-size "100000" ; graphdb:enable-context-index "true"'''
    delegate = delegate.replace("RULESET", "empty" if shacl else "owl2-rl")
    delegate = delegate.replace("CHECK", "false" if shacl else "true")
    if shacl:
        delegate = (
            """sail:sailType "rdf4j:ShaclSail" ;
        shacl:validationEnabled true ; shacl:parallelValidation false ;
        shacl:validationResultsLimitTotal -1 ; shacl:validationResultsLimitPerConstraint -1 ;
        sail:delegate [ """
            + delegate
            + " ]"
        )
    return f'''@prefix rep: <http://www.openrdf.org/config/repository#> .
@prefix sr: <http://www.openrdf.org/config/repository/sail#> .
@prefix sail: <http://www.openrdf.org/config/sail#> .
@prefix graphdb: <http://www.ontotext.com/config/graphdb#> .
@prefix shacl: <http://rdf4j.org/config/sail/shacl#> .
[] a rep:Repository ; rep:repositoryID "{repo}" ;
    rep:repositoryImpl [ rep:repositoryType "graphdb:SailRepository" ;
        sr:sailImpl [ {delegate} ] ] .
'''
