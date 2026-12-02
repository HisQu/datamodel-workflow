"""Fail if a generated file differs from what its generator writes today.

Every generator that works offline runs into a temporary folder, and its output is compared
with the committed files. The checkout is not touched. The chain is the one the packages
document: the server exports the JSON Schemas and the OpenAPI document, then the connector
and the web app generate their types and validators from those fresh schemas.

  server       `dmw-export-schemas`, `dmw-export-openapi`   -> schema/
  connector    `generate-types.mjs protocol | config`  -> connector/src/{protocol,config}/generated/
  web app      `openapi-typescript`, `generate-live-*`,
               `generate-process-vocabulary`,
               `generate-problem-codes`                -> frontend/src/api/generated/

GTA's contract is not checked here: its export needs SSH to the pinned GTA repository.

Run from the repository root (`just check-generated`); `--root` checks another folder, which the
guard's own test uses. Needs uv, node, and the installed packages of the connector and the web app.

When files are stale, the fresh ones also go into `.local/check-out/generated.patch` (a gate's
results carry it as `check-out/generated.patch`): `git apply` it at the repository root and commit,
with nothing regenerated where the packages aren't installed (the product lead, 31 Oct 2026).
"""

from __future__ import annotations

import argparse
import difflib
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from gate_runner.common import CHECK_OUTPUTS

ROOT: Final = Path(__file__).resolve().parent.parent
PATCH_NAME: Final = "generated.patch"
SHOWN_DIFF_LINES: Final = 24
STEP_TIMEOUT_SECONDS: Final = 600


@dataclass(frozen=True, slots=True)
class GeneratedSet:
    """Files one generator writes: a folder of the scratch tree and its committed twin."""

    name: str
    folder: str
    pattern: str
    fix: str


SETS: Final = (
    GeneratedSet(
        "error-code and process ontology schemas",
        "schema",
        "*.schema.json",
        "uv run --directory server dmw-export-schemas ../schema",
    ),
    GeneratedSet(
        "connector protocol schemas",
        "schema/connector-protocol",
        "*.schema.json",
        "uv run --directory server dmw-export-schemas ../schema",
    ),
    GeneratedSet(
        "thread-live schemas",
        "schema/thread-live",
        "*.schema.json",
        "uv run --directory server dmw-export-schemas ../schema",
    ),
    GeneratedSet(
        "OpenAPI document",
        "schema",
        "openapi.json",
        "npm --prefix frontend run api:export",
    ),
    GeneratedSet(
        "connector protocol types",
        "connector/src/protocol/generated",
        "*",
        "npm --prefix connector run protocol:generate",
    ),
    GeneratedSet(
        "connector configuration types",
        "connector/src/config/generated",
        "*",
        "npm --prefix connector run config:types",
    ),
    GeneratedSet(
        "web app API types",
        "frontend/src/api/generated",
        "openapiSchema.ts",
        "npm --prefix frontend run api:types",
    ),
    GeneratedSet(
        "web app process ontology terms",
        "frontend/src/api/generated",
        "processVocabulary.ts",
        "npm --prefix frontend run vocabulary:types",
    ),
    GeneratedSet(
        "web app error registry: retry and causes",
        "frontend/src/api/generated",
        "problemCodes.ts",
        "npm --prefix frontend run problems:types",
    ),
    GeneratedSet(
        "web app live types and validators",
        "frontend/src/api/generated/threadLive",
        "*",
        "npm --prefix frontend run live:generate",
    ),
)
# Hand-written inputs the generators read, copied into the scratch tree beside the fresh ones.
CONNECTOR_SCRIPT: Final = "connector/scripts/generate-types.mjs"
CONNECTOR_CONFIGURATION_SCHEMA: Final = "connector/schema/connector-config.schema.json"
FRONTEND_SCRIPTS: Final = (
    "frontend/scripts/generate-live-types.mjs",
    "frontend/scripts/generate-live-validators.mjs",
    "frontend/scripts/generate-process-vocabulary.mjs",
    "frontend/scripts/generate-problem-codes.mjs",
)
# The readable JSON layout the generators write embedded schemas in (Q-133).
GENERATOR_MODULES: Final = (
    "connector/src/storage/readableJson.ts",
    "frontend/src/shared/formatting/readableJson.ts",
)


class GenerationError(Exception):
    """A generator could not run, which is different from its output being stale."""


def tool(name: str) -> str:
    found = shutil.which(name)
    if found is None:
        message = f"{name} is not installed: the generated-code check needs uv and node."
        raise GenerationError(message)
    return found


def run(label: str, argv: list[str], working_directory: Path) -> None:
    result = subprocess.run(  # noqa: S603 - fixed argv built from tracked scripts, no shell
        argv,
        cwd=working_directory,
        check=False,
        capture_output=True,
        text=True,
        timeout=STEP_TIMEOUT_SECONDS,
    )
    if result.returncode != 0:
        output = (result.stdout + result.stderr).strip()[-2000:]
        message = f"{label} failed (exit {result.returncode}):\n{output}"
        raise GenerationError(message)


def link_directory(link: Path, target: Path) -> None:
    """Make `link` show `target`. A junction on Windows needs no privilege; elsewhere a symlink."""
    if not target.is_dir():
        message = f"{target} is missing: run `just install`."
        raise GenerationError(message)
    link.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        subprocess.run(  # noqa: S603 - fixed argv, paths from this script
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],  # noqa: S607
            check=True,
            capture_output=True,
        )
    else:
        link.symlink_to(target, target_is_directory=True)


def unlink_directory(link: Path) -> None:
    if link.is_symlink() or link.is_junction():
        if os.name == "nt":
            link.rmdir()
        else:
            link.unlink()


def copy_inputs(repository: Path, scratch: Path) -> None:
    for relative in (
        CONNECTOR_SCRIPT,
        CONNECTOR_CONFIGURATION_SCHEMA,
        *FRONTEND_SCRIPTS,
        *GENERATOR_MODULES,
    ):
        destination = scratch / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repository / relative, destination)
    for package in ("connector", "frontend"):
        link_directory(scratch / package / "node_modules", repository / package / "node_modules")


def generate(repository: Path, scratch: Path) -> None:
    uv, node = tool("uv"), tool("node")
    copy_inputs(repository, scratch)
    server = repository / "server"
    run(
        "dmw-export-schemas",
        [uv, "run", "--directory", str(server), "dmw-export-schemas", str(scratch / "schema")],
        repository,
    )
    run(
        "dmw-export-openapi",
        [
            uv,
            "run",
            "--directory",
            str(server),
            "dmw-export-openapi",
            str(scratch / "schema" / "openapi.json"),
        ],
        repository,
    )
    connector = scratch / "connector"
    for target in ("protocol", "config"):
        run(f"generate-types.mjs {target}", [node, "scripts/generate-types.mjs", target], connector)
    frontend = scratch / "frontend"
    cli = frontend / "node_modules" / "openapi-typescript" / "bin" / "cli.js"
    openapi_types = frontend / "src" / "api" / "generated" / "openapiSchema.ts"
    openapi_types.parent.mkdir(parents=True, exist_ok=True)
    run(
        "openapi-typescript",
        [node, str(cli), str(scratch / "schema" / "openapi.json"), "--output", str(openapi_types)],
        frontend,
    )
    for script in (
        "generate-live-types.mjs",
        "generate-live-validators.mjs",
        "generate-process-vocabulary.mjs",
        "generate-problem-codes.mjs",
    ):
        run(script, [node, f"scripts/{script}"], frontend)


def read_set(root: Path, generated: GeneratedSet) -> dict[str, str]:
    """The files of a set by name, with line endings unified: a Windows checkout may hold CRLF."""
    folder = root / generated.folder
    if not folder.is_dir():
        return {}
    return {
        path.name: path.read_bytes().decode("utf-8").replace("\r\n", "\n")
        for path in sorted(folder.glob(generated.pattern))
        if path.is_file()
    }


def differences(
    generated: GeneratedSet, fresh: dict[str, str], committed: dict[str, str]
) -> list[str]:
    found: list[str] = []
    if not fresh:
        found.append(f"  the generator wrote no {generated.pattern} files in {generated.folder}")
    for name in sorted(fresh.keys() | committed.keys()):
        path = f"{generated.folder}/{name}"
        if name not in committed:
            found.append(f"  {path}: generated, but not committed")
        elif name not in fresh:
            found.append(f"  {path}: committed, but the generator no longer writes it")
        elif fresh[name] != committed[name]:
            diff = list(
                difflib.unified_diff(
                    committed[name].splitlines(),
                    fresh[name].splitlines(),
                    "committed",
                    "generated",
                    lineterm="",
                    n=0,
                )
            )
            shown = "\n".join(f"    {line[:140]}" for line in diff[:SHOWN_DIFF_LINES])
            more = len(diff) - SHOWN_DIFF_LINES
            found.append(
                f"  {path}: differs from a fresh run\n{shown}"
                + (f"\n    ... {more} more diff lines" if more > 0 else "")
            )
    return found


def file_patch(path: str, committed: str | None, fresh: str | None) -> str:
    """One file's change from its committed text to the fresh one, as `git apply` reads it."""
    lines = [f"diff --git a/{path} b/{path}\n"]
    if committed is None:
        lines.append("new file mode 100644\n")
    if fresh is None:
        lines.append("deleted file mode 100644\n")
    before = [] if committed is None else committed.splitlines(keepends=True)
    after = [] if fresh is None else fresh.splitlines(keepends=True)
    old = "/dev/null" if committed is None else f"a/{path}"
    new = "/dev/null" if fresh is None else f"b/{path}"
    lines.extend(
        line if line.endswith("\n") else f"{line}\n\\ No newline at end of file\n"
        for line in difflib.unified_diff(before, after, old, new)
    )
    return "".join(lines)


def stale_patch(generated: GeneratedSet, fresh: dict[str, str], committed: dict[str, str]) -> str:
    """Every file of the set the fresh run changes, adds or no longer writes; none when the
    generator wrote nothing, which is a failure to run, not a change."""
    if not fresh:
        return ""
    return "".join(
        file_patch(f"{generated.folder}/{name}", committed.get(name), fresh.get(name))
        for name in sorted(fresh.keys() | committed.keys())
        if fresh.get(name) != committed.get(name)
    )


def check(repository: Path, scratch: Path) -> list[str]:
    # An earlier run's patch goes first: a run that fails before it compares leaves none.
    path = repository / CHECK_OUTPUTS / PATCH_NAME
    path.unlink(missing_ok=True)
    generate(repository, scratch)
    failures: list[str] = []
    patch = ""
    for generated in SETS:
        fresh, committed = read_set(scratch, generated), read_set(repository, generated)
        found = differences(generated, fresh, committed)
        if found:
            failures.append(f"{generated.name} is stale. Regenerate: {generated.fix}")
            failures.extend(found)
            patch += stale_patch(generated, fresh, committed)
        else:
            print(f"ok  {generated.name} ({len(fresh)} files)")
    if patch:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(patch.encode("utf-8"))
        failures.append(
            f"The fresh files as one patch: {path} (in a gate's results: check-out/{PATCH_NAME}). "
            "Apply it at the repository root with `git apply`, then commit."
        )
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root")
    arguments = parser.parse_args(argv)
    repository: Path = arguments.root.resolve()
    scratch = Path(tempfile.mkdtemp(prefix="dmw-generated-"))
    try:
        failures = check(repository, scratch)
    except GenerationError as error:
        print(error, file=sys.stderr)
        return 2
    finally:
        for package in ("connector", "frontend"):
            unlink_directory(scratch / package / "node_modules")
        shutil.rmtree(scratch, ignore_errors=True)
    for line in failures:
        print(line, file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
