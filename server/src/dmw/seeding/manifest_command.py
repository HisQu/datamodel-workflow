"""Upgrade just a seed manifest: `python -m dmw.seeding.manifest_command seed/rg`."""

import argparse
import json
from pathlib import Path

from dmw.kernel.json_forms import readable_json_bytes
from dmw.seeding.manifest_upgrades import upgrade_manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Upgrade a seed manifest; keep item bytes.")
    parser.add_argument("directory", type=Path)
    options = parser.parse_args()
    path = options.directory / "seed.json"
    document = json.loads(path.read_bytes()) if path.is_file() else {}
    path.write_bytes(readable_json_bytes(upgrade_manifest(document)))


if __name__ == "__main__":
    main()
