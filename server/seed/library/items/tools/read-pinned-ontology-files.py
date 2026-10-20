# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a15b43-5293-75c7-aaba-5d7fa47110c6"
# name = "read_pinned_ontology_files"
# description = "Read another team's ontology files from a git checkout in the workspace, check that it is at the named commit, and return each file's SHA-256 as the pins of dmw-upstream-modules/1."
# runtime = "python"
# model_use = "none"
#
# [inputs.manifest]
# accepts = ["text"]
# required = true
# description = "Path, relative to the workspace, of the pin manifest: a JSON object with repository, commit, checkout (the clone's folder, relative to the workspace), licence and modules (each a path inside the checkout, a name and optionally the module's item ID)."
#
# [outputs.modules]
# kind = "text"
# description = "Each file as it is in the checkout, in a fenced turtle block headed by its path, module name and item ID, for the next step to propose unchanged."
#
# [outputs.pins]
# kind = "text"
# description = "The content of the dmw-upstream-modules/1 artifact: one pin per file, with the module item ID to create or replace."
#
# [outputs.report]
# kind = "text"
# description = "Per file: path, module name and item ID, bytes, SHA-256, and the ontology and version IRIs it declares. No other file contents."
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
from pathlib import Path
from dmw_tool_sdk import read_request, write_result

COMMIT = re.compile(r"^[0-9a-f]{40}$")
ITEM_ID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
ONTOLOGY = re.compile(r"<([^>\s]+)>\s+(?:a|rdf:type)\s+owl:Ontology")
VERSION_IRI = re.compile(r"owl:versionIRI\s+<([^>\s]+)>")


def inside(root, relative, what):
    path = Path(relative)
    if not relative or path.is_absolute() or path.drive or path.root:
        raise SystemExit(f"The {what} must be a path relative to the workspace.")
    resolved = (root / path).resolve(strict=True)
    if not resolved.is_relative_to(root):
        raise SystemExit(f"The {what} resolves outside the workspace.")
    return resolved


def git_directory(checkout):
    marker = checkout / ".git"
    if marker.is_dir():
        return marker
    if marker.is_file():
        text = marker.read_text(encoding="utf-8").strip()
        if text.startswith("gitdir:"):
            return (checkout / text.removeprefix("gitdir:").strip()).resolve()
    raise SystemExit("The checkout is not a git clone: it has no .git.")


def head_commit(git):
    head = (git / "HEAD").read_text(encoding="utf-8").strip()
    if COMMIT.match(head):
        return head
    if not head.startswith("ref: "):
        raise SystemExit("The checkout's HEAD names no commit.")
    ref = head.removeprefix("ref: ")
    common = git
    if (git / "commondir").is_file():
        common = (git / (git / "commondir").read_text(encoding="utf-8").strip()).resolve()
    for folder in (git, common):
        loose = folder / ref
        if loose.is_file():
            return loose.read_text(encoding="utf-8").strip()
    packed = common / "packed-refs"
    if packed.is_file():
        for line in packed.read_text(encoding="utf-8").splitlines():
            parts = line.split(" ")
            if len(parts) == 2 and parts[1] == ref:
                return parts[0]
    raise SystemExit(f"The checkout's branch {ref} names no commit.")


def new_item_id():
    """A UUIDv7, as DMW's item IDs are."""
    milliseconds = time.time_ns() // 1_000_000
    random = int.from_bytes(os.urandom(10), "big")
    value = (milliseconds << 80) | (0x7 << 76) | (((random >> 62) & 0xFFF) << 64)
    value |= (0b10 << 62) | (random & ((1 << 62) - 1))
    text = f"{value:032x}"
    return f"{text[:8]}-{text[8:12]}-{text[12:16]}-{text[16:20]}-{text[20:]}"


def read_manifest(root, relative):
    manifest = json.loads(inside(root, relative, "manifest path").read_text(encoding="utf-8"))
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
    source = inside(checkout, path, "module path")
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
    workspace = request["workspace"]
    if not workspace:
        raise SystemExit("A workspace must be opened to this tool by the permission profile.")
    root = Path(workspace["path"]).resolve(strict=True)
    manifest = read_manifest(root, request["inputs"]["manifest"].strip())
    checkout = inside(root, manifest["checkout"], "checkout")
    actual = head_commit(git_directory(checkout))
    if actual != manifest["commit"]:
        raise SystemExit(f"The checkout is at {actual}, not at the pinned {manifest['commit']}.")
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
        f"Checkout {manifest['checkout']} is at {actual}. {len(pins)} files pinned:\n"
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
