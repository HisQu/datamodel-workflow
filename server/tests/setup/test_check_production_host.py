"""`just check-production-host` (scripts/check_production_host.py): no tracked file but the
allowed ones names the production server. Fictional trees only; the server's names come from the
check's own list, so this file names none."""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

CHECK: Final[ModuleType] = importlib.import_module("check_production_host")
POLICY: Final = CHECK.Policy.load(CHECK.POLICY_FILE)


def _tree(root: Path, files: dict[str, str]) -> None:
    """These files, tracked as a gate snapshot lists them (scripts/tracked_files.py)."""
    for relative, text in files.items():
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        (root / relative).write_text(text, encoding="utf-8")
    (root / ".gate-tracked-files").write_text("\0".join(files), encoding="utf-8")


def test_a_test_a_walk_or_a_script_naming_the_production_server_fails(tmp_path: Path) -> None:
    # Spec: F144 (Johannes, 2 Nov 2026), "the autoamted sandbox tests need to make sure they don't
    # actuallyconnect to the productio ndatabase or clutter anything. i would like that neforced";
    # the orchestrator's brief: a static check refuses tests, scripts and walks that name the
    # production origin or host, in any case and under it.
    host = POLICY.hosts[0]
    _tree(
        tmp_path,
        {
            "server/tests/test_journey.py": f'ORIGIN = "https://{host}"\n',
            "scripts/sandbox_runner/walks/journey.json": f'{{"goto": "https://{host.upper()}/"}}\n',
            "frontend/scripts/check-tab.mjs": f"const origin = 'https://api.{host}';\n",
        },
    )
    found = CHECK.findings(tmp_path, POLICY)
    assert sorted(line.split(":", 1)[0] for line in found) == [
        "frontend/scripts/check-tab.mjs",
        "scripts/sandbox_runner/walks/journey.json",
        "server/tests/test_journey.py",
    ]
    assert all("F144" in line for line in found)
    assert CHECK.main(["--root", str(tmp_path)]) == 1


def test_documentation_and_the_allowed_files_may_name_it(tmp_path: Path) -> None:
    # Spec: F144: only the allowlist's files may name it; documentation says where DMW runs.
    host = POLICY.hosts[0]
    _tree(
        tmp_path,
        {
            "README.md": f"On a hosted server such as {host} you need none of this.\n",
            "docs/deploy.md": f"Deploy to https://{host}.\n",
            "scripts/production_host.toml": f'hosts = ["{host}"]\n',
            "server/tests/test_other.py": f'ORIGIN = "https://not{host}"\nOTHER = "{host}x"\n',
        },
    )
    assert CHECK.findings(tmp_path, POLICY) == []
    assert CHECK.main(["--root", str(tmp_path)]) == 0
