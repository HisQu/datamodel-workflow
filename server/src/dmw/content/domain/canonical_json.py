"""The byte form of every JSON file DMW writes into a content repository (D-4).

The readable layout (Q-133 (b), `dmw.kernel.json_forms.readable`): UTF-8, sorted keys,
two-space indent, a container of scalars on one line when it fits in 100 columns,
non-ASCII characters as they are, one trailing newline. Equal content always gives equal
bytes and the same blob ID, which is the item's version that pins name.

The layout is part of the item version, not of an item kind's `format`: changing it gives
every item file a new blob ID, so it changes only with a migration that repins every seed.
"""

from __future__ import annotations

from dmw.kernel.json_forms import readable_json_bytes

canonical_json_bytes = readable_json_bytes
