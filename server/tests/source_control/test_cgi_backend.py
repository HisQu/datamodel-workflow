"""Git's `http-backend` as the server runs it for one smart-HTTP request (cgi_backend.py).
Database-free; the deadline test needs POSIX process groups. Fictional data only."""

from __future__ import annotations

import asyncio
import os
import sys
from typing import TYPE_CHECKING

import pytest

from dmw.content.git_host.cgi_backend import BackendRequest, run_http_backend
from tests.source_control.git_children import (
    fake_git_with_a_child,
    fifo_reader,
    writer_gone_within,
)

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.asyncio


@pytest.mark.skipif(sys.platform != "linux", reason="the group kill is POSIX; checked on Linux")
@pytest.mark.parametrize("deadline", ["before its answer", "while it streams"])
async def test_at_the_deadline_the_backend_dies_with_what_it_started(
    tmp_path: Path, deadline: str
) -> None:
    # Spec: the deadline rule (a child call has a deadline that kills its process on expiry)
    # and the module's own contract (it kills the process on a timeout): `http-backend`
    # starts `upload-pack`, which starts `pack-objects`; at the deadline all of them stop,
    # whether Git has not answered yet or is still sending. A fake `git` stands in, whose
    # child would otherwise sleep on holding a FIFO open.
    child_output = tmp_path / "child.fifo"
    reader = fifo_reader(child_output)
    try:
        answer = "printf 'Status: 200 OK\\r\\n\\r\\n'" if deadline == "while it streams" else ""
        request = BackendRequest(
            git_executable=str(fake_git_with_a_child(tmp_path, child_output, first=answer)),
            projects_root=tmp_path,
            path_info="/fictional.git/info/refs",
            method="GET",
            query_string="service=git-upload-pack",
            content_type=None,
            content_encoding=None,
            remote_user="fictional",
            git_namespace=None,
            git_settings=(),
            maximum_body_bytes=1024,
            timeout_seconds=1,
        )

        async def served() -> None:
            response = await run_http_backend(request, b"", None)
            async for _ in response.body:
                pass

        # A cut-off wait for Git would end in the outer bound's cancellation instead.
        async with asyncio.timeout(10):
            with pytest.raises(TimeoutError):
                await served()

        assert await asyncio.to_thread(writer_gone_within, reader, 5.0)
    finally:
        os.close(reader)
