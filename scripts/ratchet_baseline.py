"""One shrinking, reasoned TOML baseline; growth never authorizes a write."""

from __future__ import annotations

import json
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

type Key = tuple[str, ...]


@dataclass(frozen=True)
class Baselined:
    count: int
    reason: str


@dataclass(frozen=True)
class Change:
    key: Key
    before: int | None
    after: int


class Baseline:
    def __init__(
        self, path: Path, table: str, fields: tuple[str, ...], count_field: str
    ) -> None:
        self.path = path
        self.table = table
        self.fields = fields
        self.count_field = count_field
        self.original = path.read_text(encoding="utf-8")
        self.entries: dict[Key, Baselined] = {}
        for row in tomllib.loads(self.original).get(table, []):
            key = tuple(row[field] for field in fields)
            count = row[count_field]
            reason = row.get("reason", "")
            if not isinstance(reason, str) or not reason.strip():
                raise ValueError(f"{path.name}: {':'.join(key)} has no reason.")
            if key in self.entries or type(count) is not int or count < 1:
                raise ValueError(f"invalid or duplicate baseline entry: {key}")
            self.entries[key] = Baselined(count, reason)

    def write(self, counts: Mapping[Key, int]) -> bool:
        """Refuse growth/new keys, then lower or remove entries under the original header."""
        if compare(counts, self.entries, tighten=True):
            return False
        blocks = [line for line in self.original.splitlines() if line.startswith("#")]
        for key, listed in sorted(self.entries.items()):
            count = counts.get(key, 0)
            if count:
                fields = zip(self.fields, key, strict=True)
                blocks.append(
                    f"\n[[{self.table}]]\n"
                    + "\n".join(f"{field} = {json.dumps(value)}" for field, value in fields)
                    + f"\n{self.count_field} = {count}\nreason = {json.dumps(listed.reason)}"
                )
        self.path.write_text("\n".join(blocks) + "\n", encoding="utf-8", newline="\n")
        return True


def compare(
    counts: Mapping[Key, int], entries: Mapping[Key, Baselined], tighten: bool = False
) -> list[Change]:
    changes = []
    for key in sorted(counts.keys() | entries.keys()):
        listed = entries.get(key)
        actual = counts.get(key, 0)
        if listed is None:
            changes.append(Change(key, None, actual))
        elif actual > listed.count or (actual < listed.count and not tighten):
            changes.append(Change(key, listed.count, actual))
    return changes

