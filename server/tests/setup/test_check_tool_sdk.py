"""`just check-tool-sdk`: a tool SDK version names exactly one set of bytes (design note §10 of
the tool-agnostic connector, 3 Nov 2026). On 2 Nov, `dmw-tool-sdk/1` gained `scope_of` and
`derivedData` while its name stayed, so nothing told tools or runs apart. The script is standard
library only; it is loaded from the repository's `scripts/` folder."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import sys
import tarfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

REPOSITORY: Final = Path(__file__).resolve().parents[3]
SCRIPT: Final = REPOSITORY / "scripts" / "check_tool_sdk.py"
PYTHON_V2: Final = b'sdk_version: Final = "dmw-tool-sdk/2"\ndef read_request(): ...\n'
NODE_V2: Final = b'export const sdkVersion = "dmw-tool-sdk/2";\nexport function readRequest() {}\n'


@pytest.fixture(scope="module")
def guard() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_tool_sdk", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("check_tool_sdk", module)
    spec.loader.exec_module(module)
    return module


def _digest(data: bytes) -> str:
    return f"sha256:{hashlib.sha256(data).hexdigest()}"


def _lock(current: str, versions: dict[str, dict[str, bytes]]) -> str:
    lines = [f'current = "{current}"\n']
    for version, files in versions.items():
        lines.append(f'[versions."{version}"]\n')
        lines.extend(f'"{name}" = "{_digest(data)}"\n' for name, data in files.items())
    return "".join(lines)


V2_FILES: Final = {"dmw_tool_sdk.py": PYTHON_V2, "dmw-tool-sdk.mjs": NODE_V2}


def test_unchanged_files_under_their_recorded_version_pass(guard: ModuleType) -> None:
    lock = _lock("dmw-tool-sdk/2", {"dmw-tool-sdk/2": V2_FILES})
    assert guard.problems(V2_FILES, lock, lock) == []


def test_a_file_changed_without_a_new_version_fails(guard: ModuleType) -> None:
    """The 2 Nov case: a helper added, the version left as it was."""
    lock = _lock("dmw-tool-sdk/2", {"dmw-tool-sdk/2": V2_FILES})
    changed = {**V2_FILES, "dmw_tool_sdk.py": PYTHON_V2 + b"def scope_of(name): ...\n"}
    found = guard.problems(changed, lock, None)
    assert len(found) == 1
    assert "dmw_tool_sdk.py changed without a new version" in found[0]


def test_editing_a_recorded_version_to_match_changed_bytes_fails(guard: ModuleType) -> None:
    """Rewriting the lock's entry for an existing version hides the change from the content
    check; the integration branch's copy of the lock still names the old bytes."""
    base = _lock("dmw-tool-sdk/2", {"dmw-tool-sdk/2": V2_FILES})
    changed = {**V2_FILES, "dmw_tool_sdk.py": PYTHON_V2 + b"def scope_of(name): ...\n"}
    rewritten = _lock("dmw-tool-sdk/2", {"dmw-tool-sdk/2": changed})
    found = guard.problems(changed, rewritten, base)
    assert found == [
        "Version dmw-tool-sdk/2, recorded on origin/v2, was changed or removed: a version names "
        "one set of bytes for good."
    ]


def test_removing_a_recorded_version_fails(guard: ModuleType) -> None:
    python_v3 = PYTHON_V2.replace(b"/2", b"/3")
    node_v3 = NODE_V2.replace(b"/2", b"/3")
    v3 = {"dmw_tool_sdk.py": python_v3, "dmw-tool-sdk.mjs": node_v3}
    base = _lock("dmw-tool-sdk/2", {"dmw-tool-sdk/2": V2_FILES})
    without_v2 = _lock("dmw-tool-sdk/3", {"dmw-tool-sdk/3": v3})
    found = guard.problems(v3, without_v2, base)
    assert len(found) == 1
    assert found[0].startswith(
        "Version dmw-tool-sdk/2, recorded on origin/v2, was changed or removed"
    )


def test_a_file_declaring_another_version_fails(guard: ModuleType) -> None:
    lock = _lock("dmw-tool-sdk/2", {"dmw-tool-sdk/2": V2_FILES})
    stale = {**V2_FILES, "dmw-tool-sdk.mjs": NODE_V2.replace(b"/2", b"/1")}
    found = guard.problems(stale, _lock("dmw-tool-sdk/2", {"dmw-tool-sdk/2": stale}), lock)
    assert any("dmw-tool-sdk.mjs declares ['dmw-tool-sdk/1']" in problem for problem in found)


def test_a_new_file_needs_a_new_version(guard: ModuleType) -> None:
    lock = _lock("dmw-tool-sdk/2", {"dmw-tool-sdk/2": V2_FILES})
    grown = {**V2_FILES, "dmw_tool_helpers.py": b'sdk_version: Final = "dmw-tool-sdk/2"\n'}
    assert guard.problems(grown, lock, lock) == [
        "dmw_tool_helpers.py is not in version dmw-tool-sdk/2: record a new version."
    ]


def test_recording_adds_the_declared_version_and_keeps_the_old_one(guard: ModuleType) -> None:
    v3 = {name: data.replace(b"/2", b"/3") + b"// more\n" for name, data in V2_FILES.items()}
    base = _lock("dmw-tool-sdk/2", {"dmw-tool-sdk/2": V2_FILES})
    recorded = guard.recorded_lock(v3, base, base)
    current, versions = guard.parse_lock(recorded)
    assert current == "dmw-tool-sdk/3"
    assert versions["dmw-tool-sdk/2"] == {name: _digest(data) for name, data in V2_FILES.items()}
    assert guard.problems(v3, recorded, base) == []


CHANGED_V2: Final = {**V2_FILES, "dmw_tool_sdk.py": PYTHON_V2 + b"def scope_of(name): ...\n"}


def test_recording_refuses_a_version_the_integration_branch_recorded(guard: ModuleType) -> None:
    lock = _lock("dmw-tool-sdk/2", {"dmw-tool-sdk/2": V2_FILES})
    with pytest.raises(ValueError, match="recorded already"):
        guard.recorded_lock(CHANGED_V2, lock, lock)


def test_recording_refuses_a_held_version_when_the_history_is_unknown(guard: ModuleType) -> None:
    lock = _lock("dmw-tool-sdk/2", {"dmw-tool-sdk/2": V2_FILES})
    with pytest.raises(ValueError, match="recorded already"):
        guard.recorded_lock(CHANGED_V2, lock, None)


def test_a_version_still_being_built_is_recorded_again(guard: ModuleType) -> None:
    """The integration branch has no lock yet (`""`) or holds only older versions: the version
    on this branch alone has named no bytes anyone else relies on."""
    v1 = {"dmw-tool-sdk/1": {"dmw_tool_sdk.py": b"v1\n"}}
    for base, lock in (
        ("", _lock("dmw-tool-sdk/2", {"dmw-tool-sdk/2": V2_FILES})),
        (_lock("dmw-tool-sdk/1", v1), _lock("dmw-tool-sdk/2", {**v1, "dmw-tool-sdk/2": V2_FILES})),
    ):
        recorded = guard.recorded_lock(CHANGED_V2, lock, base)
        assert guard.problems(CHANGED_V2, recorded, base or None) == []


# Spec: the gate-tool-truth brief (17 Nov 2026): inside a gate the history half compares with the
# merge base the snapshot recorded (tracked_files), and a gate snapshot without that record fails
# the check instead of passing with the history not compared, as every gate did until then.
def test_inside_a_gate_the_recorded_base_is_compared_and_a_missing_one_fails(
    guard: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    history = importlib.import_module("tracked_files")
    folder = tmp_path / guard.SDK_RELATIVE
    folder.mkdir(parents=True)
    for name, data in CHANGED_V2.items():
        (folder / name).write_bytes(data)
    (folder / guard.LOCK_NAME).write_text(_lock("dmw-tool-sdk/2", {"dmw-tool-sdk/2": CHANGED_V2}))
    (tmp_path / history.GATE_TRACKED_FILES).write_text("")
    monkeypatch.setattr(guard, "REPOSITORY", tmp_path)
    monkeypatch.setattr(sys, "argv", ["check_tool_sdk.py"])

    assert guard.main() == 1
    assert "records no merge base" in capsys.readouterr().err

    lock = f"{guard.SDK_RELATIVE}/{guard.LOCK_NAME}"
    (tmp_path / history.GATE_CHANGED_FILES).write_text("\0".join(["b" * 40, lock]))
    held = _lock("dmw-tool-sdk/2", {"dmw-tool-sdk/2": V2_FILES}).encode()
    with tarfile.open(tmp_path / history.GATE_BASE_FILES, "w") as archive:
        entry = tarfile.TarInfo(lock)
        entry.size = len(held)
        archive.addfile(entry, io.BytesIO(held))

    assert guard.main() == 1
    assert "dmw-tool-sdk/2, recorded on origin/v2, was changed" in capsys.readouterr().err


def test_the_shipped_sdk_matches_its_lock(guard: ModuleType) -> None:
    folder = REPOSITORY / guard.SDK_RELATIVE
    lock = (folder / guard.LOCK_NAME).read_text(encoding="utf-8")
    assert guard.problems(guard.sdk_files(folder), lock, None) == []
