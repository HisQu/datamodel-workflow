"""Write the JSON Schemas of DMW's socket protocols: `dmw-export-schemas <schema folder>`.

Writes `<schema folder>/error-codes.schema.json` from the kernel error registry,
`<schema folder>/process-vocabulary.schema.json` from the DMW process ontology's file (its
release, namespace and terms, for the web app) and
`<schema folder>/connector-protocol/*.schema.json` from the connector protocol's
models (connector-protocol.md, Schema and generated types) and C's frozen source scope, and
`<schema folder>/thread-live/*.schema.json` from the browser live socket's (threads.md
T-17). The connector runs it through
`npm run protocol:generate`, and CI fails when the committed files differ from a fresh
export, as it does for the OpenAPI document.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Final

from dmw.content.public.process import write_process_vocabulary_schema
from dmw.kernel.error_schema import write_error_codes_schema
from dmw.threads import (
    write_connector_protocol_schemas,
    write_frozen_source_scope_schema,
    write_thread_live_schemas,
)

EXIT_CODE_USAGE: Final = 2


def main() -> int:
    if len(sys.argv) != 2:
        sys.stderr.write("Usage: dmw-export-schemas <schema folder>\n")
        return EXIT_CODE_USAGE
    write_error_codes_schema(Path(sys.argv[1]))
    write_process_vocabulary_schema(Path(sys.argv[1]))
    write_connector_protocol_schemas(Path(sys.argv[1]))
    write_frozen_source_scope_schema(Path(sys.argv[1]))
    write_thread_live_schemas(Path(sys.argv[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
