"""Spec: F102 §7 B-E (W-01), CP-12/13/17, C-09, ADR-0026-D6 and ADR-0043 (its Consequences)
require jobs to stay at their owner. Each pair below reproduces a real past site and a clean
look-alike.
"""

from __future__ import annotations

import importlib.util
import sys
from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from types import ModuleType


@pytest.fixture(scope="module")
def check() -> ModuleType:
    script = Path(__file__).resolve().parents[3] / "scripts/check_one_owner.py"
    spec = importlib.util.spec_from_file_location("check_one_owner", script)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("check_one_owner", module)
    spec.loader.exec_module(module)
    return module


def _write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.mark.parametrize(
    ("rule", "relative", "site", "look_alike", "line"),
    [
        (
            "check-admission",
            "server/src/dmw/threads/services/mcp_calls/mcp_tool_calls.py",
            "transient = check.cannot_run_reason.is_transient\n",
            "cannot_run_reason: CannotRunReason | None\n",
            1,
        ),
        (
            "merged-history",
            "server/src/dmw/content/services/process/process_repository.py",
            "commits = store.first_parent_history(main_head, LIMIT)\n",
            "history = versions.list_versions(collection_id, limit=LIMIT)\n",
            1,
        ),
        (
            "scope-grammar",
            "server/src/dmw/threads/frozen_scopes/resolution.py",
            "from dmw.content.corpus import UnionScope\n",
            "scope: SourceScope = bindings.scope\n",
            1,
        ),
        (
            "corpus-paging",
            "server/src/dmw/api/mcp/tools/corpus.py",
            "pages = {key: corpora.list_documents(version) for key, version in versions}\n",
            "document = corpora.find_document_by_key(version, key)\n",
            1,
        ),
        (
            "config-default-copy",
            "tools/text-corpus/dmw_text_corpus/conversion.py",
            "MAXIMUM_DOCUMENT_CHARACTERS: Final = 1_000_000\n",
            "ENABLED: Final = False\n",
            1,
        ),
        (
            "config-default-copy",
            "frontend/src/features/workflows/context/stepContext.ts",
            "const ESTIMATED_CHARACTERS_PER_TOKEN = 4;\n",
            "const CHARACTERS_PER_ROW = 4;\n",
            1,
        ),
        (
            "config-default-copy",
            "tools/fictional/settings.py",
            "THREADS_MEMORIES_ENABLED = False\n",
            "ENABLED = False\n",
            1,
        ),
        (  # A leaf two settings share names neither; a tool's own timeout stays its own.
            "config-default-copy",
            "tools/fictional/upload.py",
            "ACCOUNTS_EMAIL_REQUEST_TIMEOUT_SECONDS = 10\n",
            "REQUEST_TIMEOUT_SECONDS = 10\n",
            1,
        ),
        (  # A two-word leaf is too generic to name its one setting alone.
            "config-default-copy",
            "tools/fictional/fetch.py",
            "DATA_RESEARCHSPACE_TIMEOUT_SECONDS = 30\n",
            "TIMEOUT_SECONDS = 30\n",
            1,
        ),
        (
            "sidecar-write",
            "server/src/dmw/content/git_host/connection_records.py",
            "staged.replace(path)\n",
            'text = text.replace("old", "new")\n',
            1,
        ),
        (  # Only `Path.replace(target)` takes one positional argument.
            "sidecar-write",
            "server/src/dmw/content/git_host/connection_records.py",
            "staged.replace(path)\n",
            "when = when.replace(tzinfo=UTC)\ntext = text.replace(*pair)\n",
            1,
        ),
        (  # ... or its one argument by name.
            "sidecar-write",
            "server/src/dmw/content/git_host/connection_records.py",
            "staged.replace(target=path)\n",
            "when = when.replace(tzinfo=UTC)\n",
            1,
        ),
        (
            "seed-dynamic-import",
            "server/seed/fictional/repin.py",
            "spec = importlib.util.spec_from_file_location(name, path)\n",
            "spec = importlib.util.find_spec(name)\n",
            1,
        ),
        (
            "write-route",
            "server/src/dmw/api/routes/data/fictional.py",
            '@router.post("/a")\nasync def write() -> None: ...\n',
            '@router.get("/a")\nasync def read() -> None: ...\n',
            2,
        ),
        (
            "write-route",
            "server/src/dmw/api/routes/data/fictional.py",
            '@router.api_route("/a", methods=["GET", "POST"])\nasync def write(): ...\n',
            '@router.api_route("/a", methods=["GET"])\nasync def read(): ...\n',
            2,
        ),
        (  # The Hydra adapter's own urlopen, which the kernel's outward client replaced (X-H1).
            "outward-http",
            "server/src/dmw/accounts/adapters/hydra_engine.py",
            "with urllib.request.urlopen(request, timeout=10) as response:\n"
            "    payload = response.read()\n",
            "url = f'{admin}?{urllib.parse.urlencode(query)}'\n",
            1,
        ),
        (
            "outward-http",
            "server/src/dmw/data/knowledge/exporters/fictional.py",
            "import httpx\n",
            "from dmw.kernel.provider_http import ProviderHttp\n",
            1,
        ),
        (  # The form review round 1 found unseen: `client.HTTPSConnection(...)` after it.
            "outward-http",
            "server/src/dmw/data/knowledge/exporters/fictional.py",
            "from http import client\n",
            "from http import HTTPStatus\n",
            1,
        ),
        (  # ... and the same over several lines (the orchestrator's follow-up 2).
            "outward-http",
            "server/src/dmw/data/knowledge/exporters/fictional.py",
            "from http import (\n    HTTPStatus,\n    client,\n)\n",
            "from http import (\n    HTTPStatus,\n)\n",
            1,
        ),
        (  # The Workflow wiring's kind-overlap check, which ADR-0043 E6 replaced (fe91d9225).
            "value-kind-fit",
            "server/src/dmw/content/process/workflow_rules.py",
            "fits = not part_kinds.isdisjoint(input_slot.accepts)\n",
            "ready = not earlier.isdisjoint(unit.depends_on)\n",
            1,
        ),
        (  # ... and the same by an order operator; a batch's unit membership is no fit.
            "value-kind-fit",
            "server/src/dmw/content/process/tool_step_checks.py",
            "fits = frozenset(slot.accepts) <= accepts\n",
            "ready = set(unit.depends_on) <= earlier\n",
            1,
        ),
    ],
)
def test_a_past_site_is_refused_and_its_look_alike_is_allowed(
    check: ModuleType,
    tmp_path: Path,
    *,
    rule: str,
    relative: str,
    site: str,
    look_alike: str,
    line: int,
) -> None:
    _write(
        tmp_path,
        "server/src/dmw/kernel/configuration_defaults.toml",
        "[content.corpus]\nmaximum_document_characters = 1000000\n"
        "[threads.preparation]\nestimated_characters_per_token = 4\n"
        "[threads.memories]\nenabled = true\n"
        "[accounts.email]\nrequest_timeout_seconds = 10\n"
        "[content.hosting]\nrequest_timeout_seconds = 10\n"
        "[data.researchspace]\ntimeout_seconds = 30\n",
    )
    _write(tmp_path, relative, look_alike)
    assert not {key for key in check.find(tmp_path) if key[0] == rule}
    _write(tmp_path, relative, site)
    found = {key: lines for key, lines in check.find(tmp_path).items() if key[0] == rule}
    assert found == {(rule, relative): [line]}
    assert len(check.problems(found, Counter())) == 1


@pytest.mark.parametrize(
    ("rule", "relative", "text", "outsider"),
    [
        (
            "check-admission",
            "threads/services/output_checks/a.py",
            "model_problems(value)\n",
            "api/outsider.py",
        ),
        (
            "merged-history",
            "content/versioning/a.py",
            "store.first_parent_history(head)\n",
            "api/outsider.py",
        ),
        (
            "scope-grammar",
            "content/corpus/a.py",
            "from scopes import UnionScope\n",
            "api/outsider.py",
        ),
        ("outward-http", "kernel/provider_http.py", "import urllib.request\n", "api/outsider.py"),
        # Spec: ADR-0043's Consequences: `declarations/fitting.py` decides whether an input
        # takes what it is given; the same comparison elsewhere in the process code is a site.
        (
            "value-kind-fit",
            "content/process/declarations/fitting.py",
            "fits = frozenset(slot.accepts) <= accepts\n",
            "content/process/workflow_rules.py",
        ),
    ],
)
def test_the_declared_owners_can_do_their_job(
    check: ModuleType,
    tmp_path: Path,
    *,
    rule: str,
    relative: str,
    text: str,
    outsider: str,
) -> None:
    _write(tmp_path, f"server/src/dmw/{relative}", text)
    assert check.find(tmp_path) == {}
    _write(tmp_path, f"server/src/dmw/{outsider}", text)
    assert check.find(tmp_path) == {(rule, f"server/src/dmw/{outsider}"): [1]}
