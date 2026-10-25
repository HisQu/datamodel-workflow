"""The byte form of every JSON file DMW writes into a content repository (D-4).

UTF-8, sorted keys, two-space indent, non-ASCII characters as they are, one trailing
newline. So equal content always gives equal bytes and the same blob ID.

The blob ID is the item's version, which pins name, so this form is frozen
(`legacy_sorted_indent_json_bytes`, Q-133) until a versioned migration moves item files
to the readable layout. Other JSON files use `dmw.kernel.json_forms.readable_json_bytes`.
"""

from __future__ import annotations

from dmw.kernel.json_forms.stored_forms import legacy_sorted_indent_json_bytes

canonical_json_bytes = legacy_sorted_indent_json_bytes
