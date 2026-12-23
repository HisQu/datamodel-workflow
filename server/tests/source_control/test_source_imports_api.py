"""F4 over HTTP (content.md D-18): the workspace comes with the project; Cloud creates the
source, its mirror and its connection together or not at all; local uploads become commits
of the corpus's upload source. Its first upload binds the import Workflow: a custom one, as
here, needs a curator of the corpus where the corpus row of the merge rules keeps the corpus for
them ("never"), and by default no more than `propose_change` (rule.dmw-product-defaults)."""

from __future__ import annotations

import io
import tarfile
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import SystemGroup
from tests.api.project_groups import join_project_group, set_merge_rows
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.source_control.live_git import (
    commit_file,
    live_server,
    new_local_repository,
    own_user_id,
    second_user,
)

if TYPE_CHECKING:
    from pathlib import Path

    from tests.source_control.live_git import LiveServer

pytestmark = pytest.mark.mongo_integration

WORKFLOW = "01a15e50-0000-7000-8000-000000000009@" + "a" * 40
TAR = {"content-type": "application/x-tar"}


def _tar(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for name, content in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
    return buffer.getvalue()


def _corpus(live: LiveServer) -> str:
    created = live.api.post(
        f"/api/projects/{live.project_id}/corpora",
        headers=live.administrator,
        json={
            "name": "Fictional register",
            "segmentation": REGISTER_SEGMENTATION.model_dump(mode="json"),
        },
    )
    assert created.status_code == 201, created.text
    return str(created.json()["corpus_id"])


def _sources(live: LiveServer) -> list[dict[str, object]]:
    listed = live.api.get(f"/api/projects/{live.project_id}/sources", headers=live.administrator)
    assert listed.status_code == 200, listed.text
    return list(listed.json())


def test_a_cloud_import_is_one_call_and_a_refused_one_creates_nothing(tmp_path: Path) -> None:
    # Spec: content.md D-18, "Cloud: one operation, all or none".
    with live_server(tmp_path, "\n[content.hosting]\nallow_local_mirrors = true\n") as live:
        corpus = _corpus(live)
        upstream = new_local_repository(tmp_path / "upstream")
        commit_file(upstream, "register.txt", b"Fabelbach, first entry.")
        path = f"/api/projects/{live.project_id}/source-imports"
        body = {"remote": str(upstream), "corpus_id": corpus, "workflow": WORKFLOW}

        refused = live.api.post(
            path, headers=live.administrator, json={**body, "workflow": "no version"}
        )
        assert refused.status_code == 422, refused.text
        assert _sources(live) == []

        created = live.api.post(path, headers=live.administrator, json=body)
        assert created.status_code == 201, created.text
        source = created.json()["source"]["repository_id"]
        # The listing says where the source comes from (F24).
        assert [(item["repository_id"], item["upstream_remote"]) for item in _sources(live)] == [
            (source, str(upstream))
        ]
        connections = live.api.get(
            f"/api/sources/{source}/connections", headers=live.administrator
        ).json()
        assert [(c["corpus_id"], c["policy"], c["branch"]) for c in connections] == [
            (corpus, "automatic", "main")
        ]
        fetched = live.fetch_upstream(source)
        assert fetched["failure"] is None


def test_an_upload_creates_the_upload_source_once_and_a_strict_corpus_row_keeps_that_for_curators(
    tmp_path: Path,
) -> None:
    # Spec: content.md D-18, "Local: documents".
    with live_server(tmp_path) as live:
        corpus = _corpus(live)
        set_merge_rows(live.api, live.administrator, live.project_id, "never", "corpus")
        path = f"/api/corpora/{corpus}/source-imports"
        files = _tar({"Briefe/Größe 1.txt": b"eins\n", "Briefe/zwei.md": b"# zwei\n"})
        contributor = second_user(live)
        join_project_group(
            live.api,
            live.administrator,
            live.project_id,
            SystemGroup.CONTRIBUTORS,
            own_user_id(live, contributor),
        )

        first_by_contributor = live.api.post(
            path, params={"workflow": WORKFLOW}, headers={**contributor, **TAR}, content=files
        )
        assert first_by_contributor.status_code == 403, first_by_contributor.text
        without_workflow = live.api.post(path, headers={**live.administrator, **TAR}, content=files)
        assert without_workflow.status_code == 422, without_workflow.text
        assert _sources(live) == []
        # The Workflow later uploads run, for the import dialog (F16): none before the first.
        assert live.api.get(path, headers=contributor).json() is None

        first = live.api.post(
            path,
            params={"workflow": WORKFLOW},
            headers={**live.administrator, **TAR},
            content=files,
        )
        assert first.status_code == 200, first.text
        assert (first.json()["created_source"], first.json()["file_count"]) == (True, 2)
        assert (first.json()["commit"] is not None, first.json()["import_state"]) == (True, None)
        assert live.api.get(path, headers=contributor).json()["workflow"] == WORKFLOW
        again = live.api.post(path, headers={**contributor, **TAR}, content=files)
        assert again.status_code == 200, again.text
        assert (again.json()["created_source"], again.json()["commit"]) == (False, None)
        # Not imported yet, so the same files ask for their import again (#224).
        assert again.json()["import_state"] == "update_pending"
        changed = live.api.post(
            path, headers={**contributor, **TAR}, content=_tar({"Briefe/zwei.md": b"# neu\n"})
        )
        assert changed.status_code == 200, changed.text
        assert changed.json()["commit"] not in {None, first.json()["commit"]}
        assert len(_sources(live)) == 1


def test_a_local_upload_follows_maximum_upload_bytes_not_maximum_import_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec: content.md D-18: local folder uploads stream under content.hosting.maximum_upload_bytes
    # (1 GiB default), separate from content.maximum_import_bytes (JSON Lines).
    monkeypatch.setenv("DMW_CONTENT__MAXIMUM_IMPORT_BYTES", "500")
    overrides = "\n[content.hosting]\nmaximum_upload_bytes = 20000\n"
    with live_server(tmp_path, overrides) as live:
        corpus = _corpus(live)
        path = f"/api/corpora/{corpus}/source-imports"
        within_upload_cap = _tar({"fictional.txt": b"A" * 2000})
        above_upload_cap = _tar({"too-big.txt": b"B" * 25000})

        too_large = live.api.post(
            path,
            params={"workflow": WORKFLOW},
            headers={**live.administrator, **TAR},
            content=above_upload_cap,
        )
        assert too_large.status_code == 413, too_large.text
        assert too_large.json()["code"] == "content_limit_exceeded"
        assert too_large.json()["details"]["setting"] == "content.hosting.maximum_upload_bytes"

        # Streamed without Content-Length: rejected mid-stream before creating the source.
        streamed_too_large = live.api.post(
            path,
            params={"workflow": WORKFLOW},
            headers={**live.administrator, **TAR},
            content=iter([above_upload_cap[:10000], above_upload_cap[10000:]]),
        )
        assert streamed_too_large.status_code == 413, streamed_too_large.text
        assert streamed_too_large.json()["code"] == "content_limit_exceeded"
        assert _sources(live) == []

        # Where the corpus row keeps it for curators, a contributor is rejected before spooling.
        set_merge_rows(live.api, live.administrator, live.project_id, "never", "corpus")
        contributor = second_user(live)
        join_project_group(
            live.api,
            live.administrator,
            live.project_id,
            SystemGroup.CONTRIBUTORS,
            own_user_id(live, contributor),
        )
        denied_before_spool = live.api.post(
            path,
            params={"workflow": WORKFLOW},
            headers={**contributor, **TAR},
            content=above_upload_cap,
        )
        assert denied_before_spool.status_code == 403, denied_before_spool.text
        assert _sources(live) == []

        accepted = live.api.post(
            path,
            params={"workflow": WORKFLOW},
            headers={**live.administrator, **TAR},
            content=within_upload_cap,
        )
        assert accepted.status_code == 200, accepted.text
        assert accepted.json()["file_count"] == 1
