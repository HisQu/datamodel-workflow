# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "019a024a-14c0-7000-8000-000000000006"
# name = "researchspace_configuration"
# description = "Generate local ResearchSpace pages, forms and search from release model graphs."
# runtime = "python"
# model_use = "none"
# [inputs.release]
# accepts = ["workspace_file"]
# required = true
# [inputs.configuration]
# accepts = ["workspace_file"]
# required = true
# [inputs.model_graphs]
# accepts = ["text"]
# required = true
# description = "One release model graph IRI per line. Instance graphs are never model inputs."
# [outputs.configuration]
# kind = "derived"
# [outputs.report]
# kind = "text"
# [limits]
# timeout_seconds = 180
# memory_megabytes = 512
# output_megabytes = 32
# ///
# /// script
# requires-python = "==3.13.*"
# dependencies = ["dmw-researchspace-config==0.1.0", "rdflib==7.6.0", "pyparsing==3.3.3"]
# [tool.uv]
# exclude-newer = "2026-10-20T00:00:00Z"
# ///
"""Local, network-free connector entrypoint. Publish only its derived manifest."""

import hashlib
import json
import shutil

from dmw_tool_sdk import (
    derived_data,
    input_file,
    output_folder,
    read_request,
    write_result,
)

from dmw_researchspace.generate import generate


def main() -> None:
    request = read_request()
    output = output_folder("configuration")
    graphs = [
        line.strip() for line in request["inputs"]["model_graphs"].splitlines() if line.strip()
    ]
    generate(input_file("release"), input_file("configuration"), output, graphs)
    manifest = {
        "format": "dmw-researchspace-config/1",
        "files": {
            path.relative_to(output).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(output.rglob("*"))
            if path.is_file()
        },
    }
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    digest = "sha256:" + hashlib.sha256(canonical).hexdigest()
    destination = derived_data(digest)
    shutil.copytree(output, destination, dirs_exist_ok=True)
    write_result(
        {
            "configuration": {
                "kind": "researchspace_config/1",
                "digest": digest,
                "manifest": manifest,
            },
            "report": (
                f"Generated {len(manifest['files'])} local files from {len(graphs)} model graphs."
            ),
        }
    )


if __name__ == "__main__":
    main()
