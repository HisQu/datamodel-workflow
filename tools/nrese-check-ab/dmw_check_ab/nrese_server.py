"""One NRESE server in a container of this harness's own, and its process's resource use.

A fresh container per case, so the server process's high-water mark (`VmHWM`) belongs to
that case alone. The container is removed on exit. The memory limit protects the shared
machine; the CPUs are not limited (NRESE's DL reasoner uses every core by default).
"""

from __future__ import annotations

import json
import re
import subprocess
import time
import urllib.error
import urllib.request
from typing import TYPE_CHECKING, Final, Self

from pydantic import BaseModel, ConfigDict

if TYPE_CHECKING:
    from types import TracebackType

CONTAINER_PREFIX: Final = "dmw-h27-nrese"
"""Every container of this harness starts with it; nothing else is ever stopped or removed."""
CLOCK_TICKS_PER_SECOND: Final = 100
QUERY_TIMEOUT_MS: Final = 900_000
STARTUP_SECONDS: Final = 60
HTTP_OK: Final = 200
_PORT_LINE: Final = re.compile(r":(\d+)\s*$")


class ServerProcess(BaseModel):
    """The server process, read from `/proc/1` in its container."""

    model_config = ConfigDict(frozen=True)

    resident_mib: float
    peak_mib: float
    cpu_seconds: float


class NreseServer:
    """Use as a context manager. `post_json` and `get_json` talk to it on the loopback."""

    def __init__(
        self,
        image: str,
        name: str,
        *,
        memory_limit: str = "6g",
        docker_arguments: tuple[str, ...] = (),
        command: tuple[str, ...] = (),
    ) -> None:
        if not name.startswith(CONTAINER_PREFIX):
            message = f"Container names start with {CONTAINER_PREFIX!r}, not {name!r}."
            raise ValueError(message)
        self.image = image
        self.name = name
        self._memory_limit = memory_limit
        self._docker_arguments = docker_arguments
        self._command = command
        self.base_url = ""

    def __enter__(self) -> Self:
        self._docker(
            "run", "--detach", "--rm", "--name", self.name,
            "--memory", self._memory_limit, "--memory-swap", self._memory_limit,
            "--publish", "127.0.0.1::8080",
            "--env", "NRESE_STORE_MODE=in-memory",
            "--env", "NRESE_REASONING_MODE=owl2-rl",
            "--env", f"NRESE_QUERY_TIMEOUT_MS={QUERY_TIMEOUT_MS}",
            "--env", f"NRESE_UPDATE_TIMEOUT_MS={QUERY_TIMEOUT_MS}",
            "--env", f"NRESE_GRAPH_WRITE_TIMEOUT_MS={QUERY_TIMEOUT_MS}",
            *self._docker_arguments, self.image, *self._command,
        )  # fmt: skip
        try:
            port = self._published_port()
            self.base_url = f"http://127.0.0.1:{port}"
            self._wait_until_ready()
        except BaseException:
            self.__exit__(None, None, None)
            raise
        return self

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        exception_traceback: TracebackType | None,
    ) -> None:
        self._docker("rm", "--force", self.name, check=False)

    def process(self) -> ServerProcess:
        """Memory and CPU of the server process (PID 1 of the container)."""
        status = self._docker("exec", self.name, "cat", "/proc/1/status").stdout
        stat = self._docker("exec", self.name, "cat", "/proc/1/stat").stdout.split()
        fields = {
            line.split(":", 1)[0]: int(line.split(":", 1)[1].split()[0])
            for line in status.splitlines()
            if line.startswith(("VmRSS", "VmHWM"))
        }
        ticks = int(stat[13]) + int(stat[14])  # utime + stime
        return ServerProcess(
            resident_mib=fields["VmRSS"] / 1024,
            peak_mib=fields["VmHWM"] / 1024,
            cpu_seconds=ticks / CLOCK_TICKS_PER_SECOND,
        )

    def get_json(self, path: str) -> object:
        with urllib.request.urlopen(self.base_url + path, timeout=60) as response:  # noqa: S310
            return json.loads(response.read())

    def request(
        self,
        method: str,
        path: str,
        body: bytes,
        content_type: str,
        timeout: float,
        *,
        accept: str = "*/*",
    ) -> tuple[int, bytes]:
        """The status and body of a request; an HTTP error status is a result, not an error."""
        request = urllib.request.Request(  # noqa: S310 - the loopback address of our container
            self.base_url + path,
            data=body,
            method=method,
            headers={"content-type": content_type, "accept": accept},
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    def _published_port(self) -> int:
        line = self._docker("port", self.name, "8080/tcp").stdout.splitlines()[0]
        found = _PORT_LINE.search(line)
        if found is None:
            message = f"No published port in {line!r}."
            raise RuntimeError(message)
        return int(found.group(1))

    def _wait_until_ready(self) -> None:
        deadline = time.monotonic() + STARTUP_SECONDS
        while time.monotonic() < deadline:
            try:
                status, _ = self.request("GET", "/readyz", b"", "text/plain", timeout=5)
            except OSError:
                status = 0
            if status == HTTP_OK:
                return
            time.sleep(0.2)
        message = f"{self.name} was not ready within {STARTUP_SECONDS} s."
        raise TimeoutError(message)

    @staticmethod
    def _docker(*arguments: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["docker", *arguments],
            capture_output=True,
            text=True,
            check=check,
        )
