# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a15b43-5293-75c7-aaba-5d7fa47110c6"
# name = "read_pinned_ontology_files"
# description = "Read ontology files from a local Git clone, verify their commit and calculate file checksums for import."
# runtime = "python"
# model_use = "none"
#
# [translations."de"]
# name = "read_pinned_ontology_files"
# description = "Liest Ontologiedateien aus einem lokalen Git-Klon, prüft ihren Commit und berechnet ihre Dateiprüfsummen für den Import."
# input_labels = {"manifest" = "Modulliste"}
# input_descriptions = {"manifest" = "Die Datei im Arbeitsverzeichnis, die das Repository, den Ort seiner Kopie im Arbeitsverzeichnis, die genaue zu lesende Version, jedes zu importierende Ontologiemodul und, falls vorhanden, die Lizenz nennt; die Kopie muss auf dieser Version ausgecheckt sein."}
# output_labels = {"modules" = "Moduldateien", "pins" = "Festlegungen", "report" = "Bericht"}
# output_descriptions = {"modules" = "Jede Moduldatei genau wie im Repository, damit der nächste Schritt sie unverändert vorschlägt.", "pins" = "Was das Projekt festhält, um jedes importierte Modul bei seiner geprüften Version zu halten.", "report" = "Für jede Datei: ihr Modul, ihre Größe, ihre Prüfsumme und die Ontologie, die sie angibt; keine weiteren Dateiinhalte."}
#
# [inputs.manifest]
# label = "Module list"
# accepts = ["text"]
# required = true
# description = "The file in the workspace that names the repository, where its copy lies in the workspace, the exact version to read, each ontology module to import and, if there is one, the licence; the copy must be checked out at that version."
#
# [outputs.modules]
# label = "Module files"
# kind = "text"
# description = "Each module file exactly as it is in the repository, for the next step to propose unchanged."
#
# [outputs.pins]
# label = "Pins"
# kind = "text"
# description = "What the project records to keep each imported module at its reviewed version."
#
# [outputs.report]
# label = "Report"
# kind = "text"
# description = "For each file: its module, its size, its checksum and the ontology it declares; no other file contents."
#
# [limits]
# timeout_seconds = 60
# memory_megabytes = 256
# output_megabytes = 4
# ///
# /// script
# requires-python = "==3.12.*"
# dependencies = []
# [tool.uv]
# exclude-newer = "2026-10-20T00:00:00Z"
# ///

"""Pin another team's ontology files by commit and digest; the files themselves are added
unchanged as module items by the next step."""

import hashlib
import json
import os
import re
import time
from dmw_tool_sdk import path_inside, pinned_checkout, read_request, workspace_root, write_result

COMMIT = re.compile(r"^[0-9a-f]{40}$")
ITEM_ID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
ONTOLOGY = re.compile(r"<([^>\s]+)>\s+(?:a|rdf:type)\s+owl:Ontology")
VERSION_IRI = re.compile(r"owl:versionIRI\s+<([^>\s]+)>")


def new_item_id():
    """A UUIDv7, as DMW's item IDs are."""
    milliseconds = time.time_ns() // 1_000_000
    random = int.from_bytes(os.urandom(10), "big")
    value = (milliseconds << 80) | (0x7 << 76) | (((random >> 62) & 0xFFF) << 64)
    value |= (0b10 << 62) | (random & ((1 << 62) - 1))
    text = f"{value:032x}"
    return f"{text[:8]}-{text[8:12]}-{text[12:16]}-{text[16:20]}-{text[20:]}"


def read_manifest(root, relative):
    manifest = json.loads(path_inside(root, relative, "manifest path").read_text(encoding="utf-8"))
    for key in ("repository", "commit", "checkout", "modules"):
        if key not in manifest:
            raise SystemExit(f"The manifest lacks {key}.")
    if not COMMIT.match(manifest["commit"]):
        raise SystemExit("The manifest's commit must be a full 40-character commit ID.")
    if not manifest["modules"]:
        raise SystemExit("The manifest names no module.")
    return manifest


def pin(checkout, module, manifest):
    path = module.get("path", "")
    source = path_inside(checkout, path, "module path")
    if not source.is_file():
        raise SystemExit(f"{path} is not a file in the checkout.")
    raw = source.read_bytes()
    text = raw.decode("utf-8")
    normalised = text.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")
    item_id = module.get("module") or new_item_id()
    if not ITEM_ID.match(item_id):
        raise SystemExit(f"The module item ID for {path} is no UUIDv7.")
    found = {
        "module": item_id,
        "repository": manifest["repository"],
        "commit": manifest["commit"],
        "path": path,
        "sha256": hashlib.sha256(normalised).hexdigest(),
    }
    if manifest.get("licence"):
        found["licence"] = manifest["licence"]
    ontology = ONTOLOGY.search(text)
    version = VERSION_IRI.search(text)
    name = module.get("name", path)
    line = (
        f"- {path}: module \"{name}\" ({item_id}), {len(raw)} bytes, "
        f"sha256 {found['sha256']}; ontology {ontology.group(1) if ontology else 'none declared'}"
        f", version IRI {version.group(1) if version else 'none'}"
    )
    block = f"### {path}\n\nModule \"{name}\", item ID {item_id}.\n\n````turtle\n{text}\n````\n"
    return found, line, block


def main():
    request = read_request()
    manifest = read_manifest(workspace_root(), request["inputs"]["manifest"].strip())
    checkout = pinned_checkout(manifest["checkout"], manifest["commit"])
    pins, lines, blocks = [], [], []
    for module in manifest["modules"]:
        found, line, block = pin(checkout, module, manifest)
        pins.append(found)
        lines.append(line)
        blocks.append(block)
    content = {
        "description": manifest.get("description")
        or f"Ontology modules pinned to {manifest['repository']} at {manifest['commit']}.",
        "modules": pins,
    }
    report = (
        f"Checkout {manifest['checkout']} is at {manifest['commit']}. {len(pins)} files pinned:\n"
        + "\n".join(lines)
        + "\nAdd each file unchanged as its module item; propose the pins as the artifact bound to upstream_modules."
    )
    write_result(
        {
            "pins": json.dumps(content, indent=2, ensure_ascii=False),
            "modules": "\n".join(blocks),
            "report": report,
        }
    )


if __name__ == "__main__":
    main()
