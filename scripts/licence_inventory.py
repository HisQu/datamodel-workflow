"""Offline licence inventory for the v2 lock files. Python 3.11+, no dependencies.

Run: python scripts/licence_inventory.py [--json] [--root PATH]
No network, imports of dependencies, environment creation, or file writes.
Only exact-version installed metadata is used. Missing/ambiguous evidence stays unknown.
This is a metadata inventory, not a legal compatibility or bundled-code audit.
"""

from __future__ import annotations

import argparse
import email
import importlib.metadata
import json
import re
import sys
import tomllib
from collections import Counter
from pathlib import Path
from typing import TypedDict

ALIASES = {
    "MIT License": "MIT",
    "Apache Software License": "Apache-2.0",
    "Apache 2.0": "Apache-2.0",
    "Apache License, Version 2.0": "Apache-2.0",
    "BSD 2-Clause License": "BSD-2-Clause",
    "BSD 3-Clause License": "BSD-3-Clause",
    "Mozilla Public License 2.0 (MPL 2.0)": "MPL-2.0",
    "GNU Lesser General Public License v3 (LGPLv3)": "LGPL-3.0-only",
    "GNU General Public License v3 (GPLv3)": "GPL-3.0-only",
    "ISC License (ISCL)": "ISC",
}
IDS = {
    "MIT",
    "MIT-0",
    "MIT-CMU",
    "Apache-2.0",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "BSD-4-Clause",
    "BSD-3-Clause-Clear",
    "ISC",
    "0BSD",
    "Unlicense",
    "CC0-1.0",
    "CC-BY-4.0",
    "CC-BY-3.0",
    "CC-BY-SA-4.0",
    "MPL-2.0",
    "PSF-2.0",
    "Python-2.0",
    "W3C",
    "W3C-20150513",
    "Zlib",
    "BlueOak-1.0.0",
    "BSL-1.0",
    "OFL-1.1",
    "LGPL-2.1-only",
    "LGPL-2.1-or-later",
    "LGPL-3.0-only",
    "LGPL-3.0-or-later",
    "GPL-2.0-only",
    "GPL-2.0-or-later",
    "GPL-3.0-only",
    "GPL-3.0-or-later",
    "AGPL-3.0-only",
    "AGPL-3.0-or-later",
    "EUPL-1.2",
    "SSPL-1.0",
}


def canonical_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


class Inventory(TypedDict):
    method: str
    counts_lock_entries: dict[str, int]
    counts_unique_package_versions: dict[str, int]
    per_lock: dict[str, dict[str, int]]
    missing_required_locks: list[str]
    dependencies: list[dict[str, str]]


def licence_value(value: object) -> str | None:
    """Allow known identifiers/expressions, never print raw copyright/author text."""
    if isinstance(value, dict):
        value = value.get("type")
    if not isinstance(value, str):
        return None
    value = ALIASES.get(value.strip(), value.strip())
    tokens = re.findall(r"[A-Za-z0-9.+-]+|[()]", value)
    if not tokens or re.sub(r"\s+", "", value) != "".join(tokens):
        return None
    if all(token in IDS or token in {"AND", "OR", "(", ")"} for token in tokens):
        return value
    return None


def metadata_licence(
    meta: email.message.Message | importlib.metadata.PackageMetadata,
) -> tuple[str, str]:
    expression = licence_value(meta.get("License-Expression"))
    if expression:
        return expression, "License-Expression"
    legacy = licence_value(meta.get("License"))
    if legacy:
        return legacy, "License"
    classifiers = {
        found
        for item in meta.get_all("Classifier", [])
        if item.startswith("License ::")
        if (found := licence_value(item.split(" :: ")[-1]))
    }
    if len(classifiers) == 1:
        return classifiers.pop(), "Classifier"
    # A generic BSD classifier does not identify the clause count. Multiple
    # classifiers do not establish whether the licences are alternatives.
    return "UNKNOWN", "missing, ambiguous, or non-SPDX metadata"


def local_python_metadata(
    root: Path, locks: list[Path]
) -> dict[tuple[str, str], set[tuple[str, str]]]:
    result: dict[tuple[str, str], set[tuple[str, str]]] = {}
    sites: set[Path] = set()
    for folder in {root, *(lock.parent for lock in locks)}:
        sites.add(folder / ".venv" / "Lib" / "site-packages")
        sites.update((folder / ".venv" / "lib").glob("python*/site-packages"))
    # Read distribution metadata only. Do not load package code or entry points.
    for site in sorted(sites):
        for path in sorted(site.glob("*.dist-info/METADATA")):
            meta = email.message_from_bytes(path.read_bytes())
            key = (canonical_name(meta.get("Name", "")), meta.get("Version", ""))
            result.setdefault(key, set()).add(metadata_licence(meta))
    for dist in importlib.metadata.distributions():
        installed = dist.metadata
        key = (canonical_name(installed.get("Name", "")), installed.get("Version", ""))
        result.setdefault(key, set()).add(metadata_licence(installed))
    return result


def flag(licence: str) -> str:
    if licence == "UNKNOWN":
        return "REVIEW: unknown"
    if re.search(r"(?:AGPL|LGPL|GPL|MPL|EUPL|SSPL|CC-BY-SA)", licence):
        return "REVIEW: copyleft expression (check alternatives and exceptions)"
    return "metadata only; retain notices"


def inventory(root: Path) -> Inventory:
    python_locks = sorted({root / "server/uv.lock", *root.glob("tools/*/uv.lock")})
    npm_locks = sorted(
        {
            root / "connector/package-lock.json",
            root / "frontend/package-lock.json",
            *root.glob("tools/*/package-lock.json"),
        }
    )
    metadata = local_python_metadata(root, python_locks)
    rows: list[dict[str, str]] = []
    missing = [
        str(p.relative_to(root)).replace("\\", "/")
        for p in python_locks + npm_locks
        if not p.is_file()
    ]
    for lock in python_locks:
        if not lock.is_file():
            continue
        data = tomllib.loads(lock.read_text(encoding="utf-8"))
        for package in data.get("package", []):
            if package.get("source", {}).get("editable") == ".":
                continue  # This lock's root project is not a dependency of itself.
            name, version = package["name"], package["version"]
            licence = licence_value(package.get("license"))
            evidence = "lock licence"
            if not licence:
                candidates = metadata.get((canonical_name(name), version), set())
                known = {lic for lic, _ in candidates if lic != "UNKNOWN"}
                licence = next(iter(known)) if len(known) == 1 else "UNKNOWN"
                fields = sorted({field for lic, field in candidates if lic == licence})
                evidence = (
                    "exact-version installed " + "/".join(fields)
                    if candidates
                    else "no exact-version local metadata"
                )
                if len(known) > 1:
                    evidence = "conflicting exact-version local metadata"
            rows.append(
                {
                    "ecosystem": "python",
                    "lock": lock.relative_to(root).as_posix(),
                    "name": name,
                    "version": version,
                    "path": name,
                    "licence": licence,
                    "evidence": evidence,
                    "review": flag(licence),
                }
            )
    for lock in npm_locks:
        if not lock.is_file():
            continue
        data = json.loads(lock.read_text(encoding="utf-8"))
        if "packages" not in data:
            raise ValueError(f"Expected npm lockfile v2/v3 packages in {lock.name}")
        for location, package in sorted(data["packages"].items()):
            if not location:
                continue
            name = package.get("name") or location.rsplit("node_modules/", 1)[-1]
            version = package.get("version", "UNKNOWN")
            licence = licence_value(package.get("license"))
            evidence = "lock licence"
            # Only inspect the matching installed package. Reject links escaping
            # the project, so a lock path cannot cause arbitrary file reads.
            manifest = (lock.parent / location / "package.json").resolve()
            if not licence and manifest.is_relative_to(root) and manifest.is_file():
                installed = json.loads(manifest.read_text(encoding="utf-8"))
                if installed.get("version") == version:
                    licence = licence_value(installed.get("license"))
                    evidence = "exact-version installed package.json"
            licence = licence or "UNKNOWN"
            if licence == "UNKNOWN":
                evidence = "missing, ambiguous, or non-SPDX local metadata"
            rows.append(
                {
                    "ecosystem": "npm",
                    "lock": lock.relative_to(root).as_posix(),
                    "name": name,
                    "version": version,
                    "path": location,
                    "licence": licence,
                    "evidence": evidence,
                    "review": flag(licence),
                }
            )
    rows.sort(key=lambda r: (r["lock"], r["name"], r["version"], r["path"]))
    unique = {
        (r["ecosystem"], canonical_name(r["name"]), r["version"], r["licence"])
        for r in rows
    }
    return {
        "method": "Offline exact-version metadata; includes dev/optional/platform lock entries; excludes root projects",
        "counts_lock_entries": dict(
            sorted(Counter(r["licence"] for r in rows).items())
        ),
        "counts_unique_package_versions": dict(
            sorted(Counter(x[3] for x in unique).items())
        ),
        "per_lock": {
            lock: dict(
                sorted(Counter(r["licence"] for r in rows if r["lock"] == lock).items())
            )
            for lock in sorted({r["lock"] for r in rows})
        },
        "missing_required_locks": missing,
        "dependencies": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    parser.add_argument(
        "--json", action="store_true", help="Emit structured inventory to stdout"
    )
    args = parser.parse_args()
    result = inventory(args.root.resolve())
    if args.json:
        json.dump(result, sys.stdout, indent=2)
        print()
        return
    print(result["method"])
    print("lock\tpackage\tversion\tlicence\tevidence\treview")
    for row in result["dependencies"]:
        print(
            "\t".join(
                row[key]
                for key in ("lock", "name", "version", "licence", "evidence", "review")
            )
        )
    print(
        "Counts (lock entries): "
        + json.dumps(result["counts_lock_entries"], sort_keys=True)
    )
    print(
        "Counts (unique ecosystem/name/version/licence): "
        + json.dumps(result["counts_unique_package_versions"], sort_keys=True)
    )
    if result["missing_required_locks"]:
        print("Missing locks: " + ", ".join(result["missing_required_locks"]))


if __name__ == "__main__":
    main()
