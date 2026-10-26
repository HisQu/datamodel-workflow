"""Compose several projects' generated folders into the one app ResearchSpace runs (K-13).

Each project's folder comes from `generate --project-key`, so its search page, forms and
configurations have their own IRIs. Pages of shared resources (a class or term both
projects' models name) would be installed twice with different reads; they are refused by
name rather than one project's silently replacing the other's.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict
from urllib.parse import unquote

from dmw_researchspace.app_files import (
    configuration_graphs,
    remove_listed_templates,
    template_name,
    ui_prop,
)

CONFLICT_EXIT = 3
DEFAULT_LABEL = "http://www.w3.org/2000/01/rdf-schema#label"


@dataclass(frozen=True)
class ProjectFolder:
    key: str
    publication: str
    templates: dict[str, bytes]
    configurations: str
    label_predicates: list[str]
    ui_languages: list[str]


class ComposedProject(TypedDict):
    key: str
    publication: str


class ComposedManifest(TypedDict):
    generated_templates: list[str]
    configuration_graphs: list[str]
    removed_configuration_graphs: list[str]
    """Installed by an earlier app and not in this one: listed for deletion in
    `install/graphs.json`, every time until an app has them again."""
    projects: list[ComposedProject]
    configuration_digest: str


class SharedResourcesError(ValueError):
    def __init__(self, resources: list[str], projects: list[str]) -> None:
        super().__init__("Projects would install different pages for: " + ", ".join(resources))
        self.resources = resources
        self.projects = projects


def read_folder(folder: Path) -> ProjectFolder:
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    key = manifest.get("project_key")
    if not isinstance(key, str):
        raise ValueError(f"Not a project folder (generate --project-key): {folder}")
    templates: dict[str, bytes] = {}
    for filename in manifest["generated_templates"]:
        templates[filename] = (folder / "data/templates" / template_name(filename)).read_bytes()
    return ProjectFolder(
        key=key,
        publication=manifest["publication"],
        templates=templates,
        configurations=(folder / "configurations.trig").read_text(encoding="utf-8"),
        label_predicates=list(manifest.get("label_predicates", [])),
        ui_languages=list(manifest.get("ui_languages", [])),
    )


def _union(lists: list[list[str]]) -> list[str]:
    seen: dict[str, None] = {}
    for items in lists:
        seen.update(dict.fromkeys(items))
    return list(seen)


def compose(folders: list[Path], output: Path) -> ComposedManifest:
    """Write the composed app into `output`, the folder the stack mounts, and return its
    manifest. Nothing is written if two projects disagree on a shared resource's page."""
    projects = sorted((read_folder(folder) for folder in folders), key=lambda p: p.key)
    templates: dict[str, bytes] = {}
    owners: dict[str, str] = {}
    shared: dict[str, set[str]] = {}
    for project in projects:
        for filename, content in project.templates.items():
            if filename in templates and templates[filename] != content:
                shared.setdefault(filename, {owners[filename]}).add(project.key)
            templates.setdefault(filename, content)
            owners.setdefault(filename, project.key)
    if shared:
        raise SharedResourcesError(
            sorted(unquote(filename.removesuffix(".html")) for filename in shared),
            sorted({key for keys in shared.values() for key in keys}),
        )
    predicates = _union([project.label_predicates for project in projects]) or [DEFAULT_LABEL]
    languages = _union([project.ui_languages for project in projects]) or ["en"]
    settings = ui_prop(predicates, languages)
    configurations = "".join(project.configurations for project in projects)
    digest = hashlib.sha256()
    for filename in sorted(templates):
        digest.update(filename.encode() + b"\0" + templates[filename] + b"\0")
    digest.update(settings.encode() + b"\0" + configurations.encode())
    output.mkdir(parents=True, exist_ok=True)
    before = remove_listed_templates(output)
    (output / "data/templates").mkdir(parents=True, exist_ok=True)
    for filename, content in templates.items():
        (output / "data/templates" / filename).write_bytes(content)
    (output / "config").mkdir(exist_ok=True)
    (output / "config/ui.prop").write_text(settings, encoding="utf-8")
    (output / "configurations.trig").write_text(configurations, encoding="utf-8")
    (output / "coverage.json").unlink(missing_ok=True)
    # Removals stay listed until a later app has those graphs again: composing is not
    # applying, and an install that failed would otherwise forget them. Deleting a graph
    # twice is harmless.
    earlier: list[str] = []
    for key in ("configuration_graphs", "removed_configuration_graphs"):
        listed = before.get(key)
        if isinstance(listed, list):
            earlier += [str(graph) for graph in listed]
    graphs, removed = write_install_set(output, earlier)
    manifest: ComposedManifest = {
        "generated_templates": sorted(templates),
        "configuration_graphs": graphs,
        "removed_configuration_graphs": removed,
        "projects": [{"key": p.key, "publication": p.publication} for p in projects],
        "configuration_digest": "sha256:" + digest.hexdigest(),
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def write_install_set(output: Path, earlier: list[str]) -> tuple[list[str], list[str]]:
    """`install/graphs.json` and one N-Triples file per configuration graph the app needs in
    ResearchSpace's store, and the graphs of `earlier` it no longer has, to delete. DMW's
    server sends them through the store's configured endpoint and token, so this tool names
    neither. Returns the graphs and the removed ones."""
    folder = output / "install"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    entries: list[dict[str, str]] = []
    for graph in configuration_graphs(output):
        name = f"{len(entries):05d}.nt"
        (folder / name).write_bytes(graph.serialize(format="nt", encoding="utf-8"))
        entries.append({"graph": str(graph.identifier), "file": name})
    graphs = [entry["graph"] for entry in entries]
    removed = sorted({str(graph) for graph in earlier} - set(graphs))
    (folder / "graphs.json").write_text(
        json.dumps({"install": entries, "remove": removed}, indent=2) + "\n", encoding="utf-8"
    )
    return graphs, removed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("folders", type=Path, nargs="*")
    args = parser.parse_args()
    try:
        manifest = compose(args.folders, args.output)
    except SharedResourcesError as error:
        print(json.dumps({"resources": error.resources, "projects": error.projects}))
        sys.exit(CONFLICT_EXIT)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()
