"""The JSON forms DMW writes (Q-133), the only code that calls `json.dumps`:

- `readable`: the layout for everything people read, stored files first;
- `rfc8785`: the JSON Canonicalization Scheme, the input of every new digest;
- `wire`: compact JSON for transport;
- `stored_forms`: the forms existing stored digests and version IDs were computed over,
  frozen until their versioned migration.
"""

from dmw.kernel.json_forms.readable import (
    READABLE_JSON_WIDTH,
    readable_json_bytes,
    readable_json_text,
)
from dmw.kernel.json_forms.rfc8785 import jcs_digest, jcs_text
from dmw.kernel.json_forms.wire import compact_json_text

__all__ = [
    "READABLE_JSON_WIDTH",
    "compact_json_text",
    "jcs_digest",
    "jcs_text",
    "readable_json_bytes",
    "readable_json_text",
]
