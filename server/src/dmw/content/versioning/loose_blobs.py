"""Streamed Git loose-blob writer and bounded loose/packed blob reader.

Used by `Pygit2VersionStore` so large uploads and single-file reads stay bounded in memory
without loading full blobs into RAM or holding the GIL during hashing and compression.
"""

from __future__ import annotations

import hashlib
import os
import tempfile
import zlib
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.versioning.blob_pack import open_packed_blob_stream
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import GitObjectId

if TYPE_CHECKING:
    import io
    from collections.abc import Iterator
    from typing import BinaryIO

BLOB_STREAM_CHUNK_BYTES: Final = 65_536
"""Chunk size for streamed loose blobs: large enough for hashlib and zlib to release the GIL."""


def write_loose_blob_stream(
    repository_path: Path, stream: io.IOBase, *, size: int, durable: bool
) -> GitObjectId:
    """Stream `size` bytes straight to a Git loose blob using GIL-releasing SHA-1 and zlib."""
    if size < 0:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A blob size cannot be negative.",
            details={"field": "size", "rule": "non_negative"},
        )
    objects_dir = repository_path / "objects"
    objects_dir.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(dir=objects_dir, prefix="tmp_dmw_blob_")
    temp_path = Path(temp_name)
    try:
        with os.fdopen(descriptor, "wb") as output:
            hex_id = _compress_blob_stream(stream, output, size=size, durable=durable)
        _publish_loose_blob(objects_dir, temp_path, hex_id, durable=durable)
        return GitObjectId(hex_id)
    except BaseException:
        temp_path.unlink(missing_ok=True)
        raise


def open_disk_blob_stream(
    repository_path: Path, blob: GitObjectId, *, chunk_size: int
) -> Iterator[bytes] | None:
    """Open a bounded decompressed byte stream for a loose or non-delta packed blob."""
    loose = repository_path / "objects" / blob.hexadecimal[:2] / blob.hexadecimal[2:]
    if loose.is_file():
        return _stream_loose_blob(loose, chunk_size=chunk_size)
    return open_packed_blob_stream(
        repository_path, bytes.fromhex(blob.hexadecimal), chunk_size=chunk_size
    )


def chunk_bytes(data: bytes, *, chunk_size: int) -> Iterator[bytes]:
    for offset in range(0, len(data), chunk_size):
        yield data[offset : offset + chunk_size]


def _compress_blob_stream(stream: io.IOBase, output: BinaryIO, *, size: int, durable: bool) -> str:
    header = f"blob {size}\0".encode("ascii")
    digest = hashlib.sha1(header, usedforsecurity=False)  # Git's object format.
    compressor = zlib.compressobj()
    compressed_header = compressor.compress(header)
    if compressed_header:
        output.write(compressed_header)
    written = 0
    while chunk := stream.read(BLOB_STREAM_CHUNK_BYTES):
        if not isinstance(chunk, bytes | bytearray):
            raise DmwError(ErrorCode.CONTENT_STORE_FAILED, "Blob stream returned non-bytes.")
        written += len(chunk)
        if written > size:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Blob stream exceeded its declared size.",
                details={"field": "upload", "rule": "archive"},
            )
        digest.update(chunk)
        compressed = compressor.compress(chunk)
        if compressed:
            output.write(compressed)
    if written != size:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Blob stream ended before its declared size.",
            details={"field": "upload", "rule": "archive"},
        )
    tail = compressor.flush()
    if tail:
        output.write(tail)
    output.flush()
    if durable:
        os.fsync(output.fileno())
    return digest.hexdigest()


def _publish_loose_blob(objects_dir: Path, temp_path: Path, hex_id: str, *, durable: bool) -> None:
    target_dir = objects_dir / hex_id[:2]
    target = target_dir / hex_id[2:]
    if target.exists():
        temp_path.unlink(missing_ok=True)
    else:
        target_dir.mkdir(parents=True, exist_ok=True)
        try:
            temp_path.replace(target)
        except OSError:
            if not target.exists():
                raise
            temp_path.unlink(missing_ok=True)
    if durable and os.name != "nt":
        _fsync_directory(target_dir)
        _fsync_directory(objects_dir)


def _fsync_directory(directory: Path) -> None:
    dir_fd = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(dir_fd)
    finally:
        os.close(dir_fd)


def _stream_loose_blob(path: Path, *, chunk_size: int) -> Iterator[bytes]:
    """Stream-decompress a loose Git blob, capping each decompressed chunk to `chunk_size`."""
    header_done = False
    header_buffer = bytearray()
    for plain in _decompress_bounded(path, chunk_size=chunk_size):
        if header_done:
            yield plain
            continue
        header_buffer.extend(plain)
        nul = header_buffer.find(b"\x00")
        if nul < 0:
            if len(header_buffer) > 64:
                raise DmwError(ErrorCode.CONTENT_STORE_FAILED, "Malformed loose Git blob header.")
            continue
        header_done = True
        remainder = bytes(header_buffer[nul + 1 :])
        header_buffer.clear()
        if remainder:
            yield remainder


def _decompress_bounded(path: Path, *, chunk_size: int) -> Iterator[bytes]:
    decompressor = zlib.decompressobj()
    with path.open("rb") as raw:
        while not decompressor.eof:
            source = decompressor.unconsumed_tail
            if not source:
                source = raw.read(chunk_size)
                if not source:
                    break
            plain = decompressor.decompress(source, chunk_size)
            if plain:
                yield plain
        tail = decompressor.flush()
        if tail:
            yield tail
