"""`just mvp2-prepare`: what the connector needs for the MVP 2 example (README.md, "MVP 2").

1. Builds the annual-report converter's wheel into `.local/dmw/wheels/`, the folder
   `[tool_runtimes.python] find_links` names, so the reviewed converter tool can install it.
2. Puts the six annual reports into `.local/dmw/workspace/annual-reports/`, the workspace
   the profile `annual-reports` opens to reviewed tools: PDFs already converted with
   `just reports-convert` are copied, the others downloaded; every one is checked against
   its pinned SHA-256 in `tools/annual-reports/reports.toml`.
3. Checks that `.local/dmw/connector.toml` has that profile (written by `just configure-local`).

Standard library only; uv does the building and downloading. Running it again rebuilds the
wheel and leaves checked PDFs as they are.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tomllib
from typing import TYPE_CHECKING, Final

from local_setup import (
    CONNECTOR_CONFIGURATION_FILE,
    REPOSITORY_ROOT,
    WHEELS_DIRECTORY,
    WORKSPACE_DIRECTORY,
)

if TYPE_CHECKING:
    from pathlib import Path

CONVERTER_DIRECTORY: Final = REPOSITORY_ROOT / "tools" / "annual-reports"
CONVERTER_WHEELS: Final = "dmw_annual_reports-*.whl"
CONVERTED_PDF_DIRECTORY: Final = REPOSITORY_ROOT / ".local" / "annual-reports" / "pdf"
REPORTS_DIRECTORY: Final = WORKSPACE_DIRECTORY / "annual-reports"
"""Where "Choose the report" expects them: `annual-reports/<report id>.pdf`."""
PROFILE: Final = "annual-reports"


def say(text: str) -> None:
    # Flushed, so the lines stay in order with those of the uv commands it runs.
    sys.stdout.write(f"{text}\n")
    sys.stdout.flush()


def main() -> int:
    if not _connector_has_profile():
        say(f"{CONNECTOR_CONFIGURATION_FILE} has no permission profile '{PROFILE}'.")
        say("Run `just configure-local` (or `just configure-local docker`) again, then this.")
        return 1
    say("1/2 Building the converter's wheel...")
    wheel = build_converter_wheel(WHEELS_DIRECTORY)
    say(f"    {wheel.name} in {WHEELS_DIRECTORY}")
    say("2/2 Putting the annual reports into the workspace...")
    copied = copy_converted_pdfs(CONVERTED_PDF_DIRECTORY, REPORTS_DIRECTORY)
    if copied:
        say(f"    copied from {CONVERTED_PDF_DIRECTORY}: {', '.join(copied)}")
    if _fetch_reports(REPORTS_DIRECTORY) != 0:
        say("\nA report is missing or not the pinned file; see above.")
        say("tools/annual-reports/README.md says where each comes from.")
        return 1
    say(f"\nReady. The PDFs are in {REPORTS_DIRECTORY}.")
    say("Restart `just connector-run` if it runs, so it reads the settings again.")
    say(f"Go live preselects the permission profile '{PROFILE}' for 'Ingest a report'.")
    return 0


def build_converter_wheel(
    wheels_directory: Path,
    converter_directory: Path = CONVERTER_DIRECTORY,
    wheel_pattern: str = CONVERTER_WHEELS,
) -> Path:
    """Build a converter's wheel (the annual-report converter's unless named), replacing
    older builds, so the tool's pinned version is the one uv finds."""
    wheels_directory.mkdir(parents=True, exist_ok=True)
    for old in wheels_directory.glob(wheel_pattern):
        old.unlink()
    subprocess.run(  # noqa: S603 - fixed command, paths of this checkout
        [_uv(), "build", "--wheel", "--quiet", "--out-dir", str(wheels_directory)],
        cwd=converter_directory,
        check=True,
    )
    built = sorted(wheels_directory.glob(wheel_pattern))
    if len(built) != 1:
        message = f"Expected one converter wheel in {wheels_directory}, found {len(built)}."
        raise RuntimeError(message)
    return built[0]


def copy_converted_pdfs(source: Path, target: Path) -> list[str]:
    """Copy PDFs that `just reports-convert` downloaded and the workspace lacks; `fetch`
    checks their digests afterwards. Returns the names copied."""
    target.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    if not source.is_dir():
        return copied
    for pdf in sorted(source.glob("*.pdf")):
        if not (target / pdf.name).exists():
            shutil.copy2(pdf, target / pdf.name)
            copied.append(pdf.name)
    return copied


def _fetch_reports(directory: Path) -> int:
    """Download what is missing and check every PDF against its pin (`dmw_ar.fetch`)."""
    completed = subprocess.run(  # noqa: S603 - fixed command
        [_uv(), "run", "--quiet", "python", "-m", "dmw_ar.fetch", "--output-directory", directory],
        cwd=CONVERTER_DIRECTORY,
        check=False,
    )
    return completed.returncode


def _connector_has_profile() -> bool:
    if not CONNECTOR_CONFIGURATION_FILE.is_file():
        return False
    settings = tomllib.loads(CONNECTOR_CONFIGURATION_FILE.read_text(encoding="utf-8"))
    profile = settings.get("permission_profiles", {}).get(PROFILE, {})
    opens_workspace = profile.get("item_tools_workspace") in {"read", "read_write"}
    return isinstance(profile, dict) and opens_workspace


def _uv() -> str:
    uv = shutil.which("uv")
    if uv is None:
        message = "uv is not on PATH; see README.md, step A1."
        raise RuntimeError(message)
    return uv


if __name__ == "__main__":
    sys.exit(main())
