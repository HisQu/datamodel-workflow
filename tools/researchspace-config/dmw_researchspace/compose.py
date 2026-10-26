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
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict
from urllib.parse import unquote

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
    """Installed before, gone now: `install` deletes them."""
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
        if Path(filename).name != filename or not filename.endswith(".html"):
            raise ValueError("Unsafe generated template name")
        templates[filename] = (folder / "data/templates" / filename).read_bytes()
    predicates: list[str] = []
    for line in (folder / "config/ui.prop").read_text(encoding="utf-8").splitlines():
        name, _, value = line.partition(" = ")
        if name == "preferredLabels":
            predicates = [item.strip("<>") for item in value.split(",") if item]
    return ProjectFolder(
        key=key,
        publication=manifest["publication"],
        templates=templates,
        configurations=(folder / "configurations.trig").read_text(encoding="utf-8"),
        label_predicates=predicates,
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
    ui_prop = (
        "preferredLabels = "
        + ",".join(f"<{p}>" for p in predicates)
        + "\npreferredLanguages = "
        + ",".join(languages)
        + "\n"
    )
    configurations = "".join(project.configurations for project in projects)
    digest = hashlib.sha256()
    for filename in sorted(templates):
        digest.update(filename.encode() + b"\0" + templates[filename] + b"\0")
    digest.update(ui_prop.encode() + b"\0" + configurations.encode())
    graphs = sorted(
        {
            line[1:-3]
            for line in configurations.splitlines()
            if line.startswith("<") and line.endswith("> {")
        }
    )
    manifest: ComposedManifest = {
        "generated_templates": sorted(templates),
        "configuration_graphs": graphs,
        "removed_configuration_graphs": [],
        "projects": [{"key": p.key, "publication": p.publication} for p in projects],
        "configuration_digest": "sha256:" + digest.hexdigest(),
    }
    output.mkdir(parents=True, exist_ok=True)
    previous = output / "manifest.json"
    if previous.exists():
        before = json.loads(previous.read_text(encoding="utf-8"))
        manifest["removed_configuration_graphs"] = sorted(
            set(before.get("configuration_graphs", [])) - set(graphs)
        )
        for filename in before.get("generated_templates", []):
            if Path(filename).name != filename or not filename.endswith(".html"):
                raise ValueError("Unsafe generated template name")
            (output / "data/templates" / filename).unlink(missing_ok=True)
    (output / "data/templates").mkdir(parents=True, exist_ok=True)
    for filename, content in templates.items():
        (output / "data/templates" / filename).write_bytes(content)
    (output / "config").mkdir(exist_ok=True)
    (output / "config/ui.prop").write_text(ui_prop, encoding="utf-8")
    (output / "configurations.trig").write_text(configurations, encoding="utf-8")
    (output / "coverage.json").unlink(missing_ok=True)
    previous.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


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
