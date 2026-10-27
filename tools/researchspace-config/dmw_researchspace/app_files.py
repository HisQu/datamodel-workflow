"""The files of a generated app that `generate`, `compose` and `install` share: the label
settings ResearchSpace reads at startup, the generated templates a manifest lists, and the
configuration graphs that go to ResearchSpace's store."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

from rdflib import Dataset, Graph


def ui_prop(predicates: list[str], languages: list[str]) -> str:
    """`config/ui.prop`: preferred label predicates and UI languages, most preferred first."""
    return (
        "preferredLabels = "
        + ",".join(f"<{predicate}>" for predicate in predicates)
        + "\npreferredLanguages = "
        + ",".join(languages)
        + "\n"
    )


def template_name(filename: str) -> str:
    """A generated template's file name, refused if it could leave the templates folder."""
    if Path(filename).name != filename or not filename.endswith(".html"):
        raise ValueError("Unsafe generated template name")
    return filename


def remove_listed_templates(output: Path) -> dict[str, object]:
    """Delete the templates the folder's previous manifest lists; return that manifest (empty
    if there is none). Other files in the folder stay."""
    previous = output / "manifest.json"
    if not previous.exists():
        return {}
    manifest: dict[str, object] = json.loads(previous.read_text(encoding="utf-8"))
    listed = manifest.get("generated_templates", [])
    for filename in listed if isinstance(listed, list) else []:
        (output / "data/templates" / template_name(str(filename))).unlink(missing_ok=True)
    return manifest


def configuration_graphs(output: Path) -> Iterator[Graph]:
    """Every non-empty configuration graph of the app: the composed or generated
    `configurations.trig`, then the search overrides `prepare` wrote under `ldp/`."""
    for source in [output / "configurations.trig", *sorted((output / "ldp").rglob("*.trig"))]:
        if not source.exists():
            continue
        data = Dataset()
        data.parse(source, format="trig")
        for graph in sorted(data.graphs(), key=lambda graph: str(graph.identifier)):
            if len(graph):
                yield graph
