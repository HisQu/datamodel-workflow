"""Build an allow-listed source release with loadable library data, without projects.

Standard library only. Run --check in the development gate; --output writes a zip.
"""

from __future__ import annotations

import argparse
import sys
import tomllib
import zipfile
from pathlib import Path

from check_core_boundary import Rules, violations

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = Path(__file__).with_name("distribution.toml")
SKIP = frozenset({"__pycache__", "node_modules", "dist", ".venv"})


def validate_paths(paths: list[str]) -> None:
    """Refuse project content even if somebody adds it to the release manifest."""
    for name in paths:
        path = Path(name)
        parts = path.parts
        if (
            path.is_absolute()
            or ".." in parts
            or parts[0] in {"projects", "tools"}
            or any(part in {".local", ".git", "agent-profiles"} for part in parts)
            or ("seed" in parts and not name.startswith("server/seed/library/"))
            or any(part.startswith(".env") or part.endswith(".pem") for part in parts)
        ):
            raise ValueError(f"{name}: move project content to a separate project package.")


def release_files(root: Path) -> dict[str, Path]:
    manifest = tomllib.loads(MANIFEST.read_text(encoding="utf-8"))
    files: dict[str, Path] = {}
    for name in manifest["paths"]:
        source = root / name
        if not source.exists():
            raise ValueError(f"Missing release input: {name}")
        candidates = sorted(source.rglob("*")) if source.is_dir() else [source]
        for candidate in candidates:
            relative = candidate.relative_to(root)
            if candidate.is_file() and not SKIP.intersection(relative.parts):
                files[relative.as_posix()] = candidate
    for copy in manifest["copies"]:
        validate_paths([copy["source"]])
        files[copy["target"]] = root / copy["source"]
    validate_paths(list(files))
    # Validate source boundaries too; a safe archive path cannot hide project literals.
    found = violations(root, Rules.read(ROOT / "scripts/core_boundary.toml"))
    if found:
        first = found[0]
        raise ValueError(
            f"{first.path}:{first.line}: '{first.found}' belongs in project data; "
            "run just check-core-boundary and move it out of platform source."
        )
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        files = release_files(ROOT)
        if args.output is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(args.output, "w", zipfile.ZIP_DEFLATED) as archive:
                for name, source in sorted(files.items()):
                    archive.write(source, name)
            print(f"Platform source release: {args.output} ({len(files)} files).")
        else:
            print(f"Distribution boundary: {len(files)} platform and library files; no projects.")
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
