"""Keep the RG seed's document records (`document-records.json`) on the corpus its
`corpus/source.json` pins: each record's text digest is that of the entry as the RG converter
makes it from that RG_data commit, so a load maps the mockup examples' sources to the loaded
documents (F158; seeding/document_versions.py). Run after every repin of `corpus/source.json`;
tests/seed/test_rg_seed.py fails while the records name another commit. Each record's version
stays as minted: the examples name it as their `source`, and a load replaces it whole. The
records of documents no example names (the retired annotation sets', as their recordings
digested them) stay exactly as they are.

Run from `server/`:

    uv run python seed/rg/document_records.py --rg-data ../../components/RG_data

It reads the RG_data clone only as an object source, in a disposable checkout of the pinned
commit (dmw_rg.recorded_source), converts only the volumes the examples' records name, and
rewrites their digests and the commit; each record keeps its key and its minted version.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Final

SEED_DIRECTORY: Final = Path(__file__).resolve().parent
RECORDS: Final = SEED_DIRECTORY / "document-records.json"
SOURCE: Final = SEED_DIRECTORY / "corpus" / "source.json"
EXAMPLES: Final = SEED_DIRECTORY / "rg-derived" / "items" / "few-shot-examples"
sys.path.insert(0, str(SEED_DIRECTORY.parents[2] / "tools" / "rg"))

from dmw_rg.documents import compose_document  # noqa: E402
from dmw_rg.recorded_source import recorded_checkout  # noqa: E402
from dmw_rg.source import VolumeReader, find_volumes  # noqa: E402

from dmw.kernel.json_forms import readable_json_bytes  # noqa: E402


def converted_texts(rg_json: Path, keys: set[str]) -> dict[str, str]:
    """The entries' document texts, reading only the volumes the keys name (10<VV><NNNNN>)."""
    volumes = {volume.stem: volume for volume in find_volumes(rg_json)}
    texts: dict[str, str] = {}
    for stem in sorted({f"rg{int(key[1:3])}" for key in keys}):
        for read in VolumeReader(volumes[stem]).entries():
            if read.rg_id in keys and read.entry is not None:
                document = compose_document(read.entry, volumes[stem]).document
                if document is not None:
                    texts[read.rg_id] = document.text
    return texts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rg-data", type=Path, required=True, help="a clone of HisQu/RG_data")
    options = parser.parse_args()
    records = json.loads(RECORDS.read_text(encoding="utf-8"))
    commit = json.loads(SOURCE.read_text(encoding="utf-8"))["commit"]
    sources = {json.loads(path.read_bytes()).get("source") for path in EXAMPLES.glob("*.json")}
    converted = [record for record in records["documents"] if record["version"] in sources]
    keys = {record["key"] for record in converted}
    with recorded_checkout(options.rg_data, SOURCE) as checkout:
        texts = converted_texts(checkout / "rg_json", keys)
    missing = sorted(keys - texts.keys())
    if missing:
        sys.stderr.write(f"RG_data {commit} has no document for {', '.join(missing)}\n")
        return 1
    for record in converted:
        text = texts[record["key"]]
        record["text_sha256"] = "sha256:" + hashlib.sha256(text.encode()).hexdigest()
    records["source_commit"] = commit
    RECORDS.write_bytes(readable_json_bytes(records))
    sys.stdout.write(f"{RECORDS.name}: {len(keys)} records on RG_data {commit}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
