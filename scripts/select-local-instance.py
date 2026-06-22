#!/usr/bin/env python3
"""Select or create a local ontology workspace for run-local."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

REGISTRY_NAME = "run-local-instances.json"
DEFAULT_VERSION = "2.0"


def normalize_version(value: str) -> str:
    version = value.strip()
    return version[1:] if version[:1].lower() == "v" else version


def read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        match = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)=(.*)$", line)
        if match:
            values[match.group(1)] = match.group(2).strip().strip('"').strip("'")
    return values


def workspace_from_ontology_path(value: str) -> Path | None:
    if not value:
        return None
    path = Path(value).expanduser()
    for parent in (path, *path.parents):
        if parent.name.lower() == "ontology-development":
            return parent.parent
    return None


def load_registry(path: Path) -> dict[Path, str]:
    try:
        entries = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}
    result: dict[Path, str] = {}
    for entry in entries if isinstance(entries, list) else []:
        if isinstance(entry, dict) and entry.get("path"):
            result[Path(entry["path"]).expanduser().resolve()] = normalize_version(
                str(entry.get("ontology_version") or "")
            )
    return result


def save_registry(path: Path, instances: dict[Path, str]) -> None:
    entries = [
        {"path": str(workspace), "ontology_version": version}
        for workspace, version in sorted(instances.items(), key=lambda item: item[0].name.lower())
        if workspace.is_dir()
    ]
    path.write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8")


def discover_instances(project_dir: Path) -> tuple[dict[Path, str], Path]:
    registry_path = project_dir / ".git" / REGISTRY_NAME
    instances = load_registry(registry_path)
    current_workspace = project_dir.parent.resolve()
    workspace_parent = current_workspace.parent

    current_env = read_env(project_dir / ".env")
    env_workspace = workspace_from_ontology_path(current_env.get("LOCAL_ONTOLOGY_PATH", ""))
    if env_workspace and env_workspace.is_dir():
        instances[env_workspace.resolve()] = normalize_version(current_env.get("LOCAL_ONTOLOGY_VERSION", ""))

    for child in workspace_parent.iterdir():
        if child.is_dir() and (child / "Ontology-Development").is_dir():
            workspace = child.resolve()
            instance_env = read_env(child / "datamodel-workflow" / ".env")
            configured_workspace = workspace_from_ontology_path(instance_env.get("LOCAL_ONTOLOGY_PATH", ""))
            version = (
                normalize_version(instance_env.get("LOCAL_ONTOLOGY_VERSION", ""))
                if configured_workspace == workspace
                else ""
            )
            instances.setdefault(workspace, version)

    instances.setdefault(current_workspace, "")
    return instances, registry_path


def prompt(message: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    print(f"   > {message}{suffix}: ", end="", file=sys.stderr, flush=True)
    answer = sys.stdin.readline().strip()
    return answer or default


def select_instance(project_dir: Path) -> tuple[Path, str]:
    instances, registry_path = discover_instances(project_dir)
    current = project_dir.parent.resolve()
    ordered = sorted(instances, key=lambda path: (path != current, path.name.lower()))

    print("   Bereits vorhandene lokale Instanzen:", file=sys.stderr)
    for index, workspace in enumerate(ordered, start=1):
        version = instances[workspace] or "nicht konfiguriert"
        print(f"     [{index}] {workspace.name}  (Ontologie v{version})", file=sys.stderr)
        print(f"         {workspace}", file=sys.stderr)
    print("     [n] Neue Instanz erstellen", file=sys.stderr)

    while True:
        choice = prompt("Instanz auswaehlen", "1")
        if choice.lower() in {"n", "neu", "new"}:
            name = prompt("Name des neuen Arbeitsordners")
            if not name or name in {".", ".."} or any(char in name for char in '<>:"/\\|?*'):
                print("   FEHLER: Ungueltiger Ordnername.", file=sys.stderr)
                continue
            workspace = project_dir.parent.parent / name
            if workspace.exists():
                print("   FEHLER: Der Ordner existiert bereits. Bitte die vorhandene Instanz auswaehlen.", file=sys.stderr)
                continue
            workspace.mkdir(parents=False)
            version = normalize_version(prompt("Ontologie-Version fuer die neue Instanz", DEFAULT_VERSION))
            break
        try:
            workspace = ordered[int(choice) - 1]
        except (ValueError, IndexError):
            print("   FEHLER: Bitte eine angezeigte Nummer oder 'n' eingeben.", file=sys.stderr)
            continue
        version = instances[workspace] or normalize_version(
            prompt("Ontologie-Version dieser Instanz", DEFAULT_VERSION)
        )
        break

    instances[workspace.resolve()] = version
    save_registry(registry_path, instances)
    return workspace.resolve(), version


def main() -> int:
    project_dir = Path(sys.argv[1] if len(sys.argv) > 1 else os.getcwd()).resolve()
    if not (project_dir / ".git").exists():
        print("Dieses Skript muss fuer das datamodel-workflow-Repository ausgefuehrt werden.", file=sys.stderr)
        return 1
    workspace, version = select_instance(project_dir)
    print(json.dumps({"workspace": str(workspace), "ontology_version": version}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
