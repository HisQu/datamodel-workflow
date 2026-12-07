"""The committed error metadata must remain an exact export of the kernel registry, which
decides for every client whether trying again helps and which codes carry a typed cause."""

from pathlib import Path

from dmw.kernel.error_schema import write_error_codes_schema


def test_committed_error_metadata_matches_registry(tmp_path: Path) -> None:
    exported = write_error_codes_schema(tmp_path)
    committed = Path(__file__).resolve().parents[3] / "schema" / exported.name
    assert committed.read_bytes() == exported.read_bytes(), (
        "Error metadata drifted: run npm --prefix connector run protocol:generate"
    )
