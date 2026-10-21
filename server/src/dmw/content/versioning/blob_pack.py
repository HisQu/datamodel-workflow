"""Write a large batch of blobs as Git packs instead of thousands of loose files.

A pack (format v2) holds each blob whole and zlib-compressed, without deltas, so blob IDs
are the ones loose objects would have; trees and commits stay identical. The index (v2) is
written here too, so no Git binary is needed (the server image has none). Each pack is
published by renaming: the pack first, its index last, because Git and libgit2 find a
pack through its index. A pack stays below 2 GiB so every offset fits the index's
32-bit table; a larger batch becomes several packs.
"""

from __future__ import annotations

import hashlib
import os
import struct
import tempfile
import zlib
from pathlib import Path
from typing import TYPE_CHECKING, BinaryIO, Final

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

PACK_DIRECTORY: Final = Path("objects", "pack")
MAXIMUM_PACK_BYTES: Final = 2**31 - 1
"""The 32-bit offset table of an index addresses packs below 2 GiB."""
_BLOB_TYPE: Final = 3
_INDEX_HEADER: Final = b"\xfftOc" + struct.pack(">I", 2)


def write_blob_packs(
    repository: Path,
    contents: Iterable[bytes],
    *,
    durable: bool,
    maximum_pack_bytes: int = MAXIMUM_PACK_BYTES,
) -> None:
    """Store every content as a blob of the bare repository at `repository`. Each content
    once: a repeated one is skipped. `durable` syncs each file before it is published."""
    directory = repository / PACK_DIRECTORY
    directory.mkdir(parents=True, exist_ok=True)
    seen: set[bytes] = set()
    batch: list[tuple[bytes, bytes]] = []
    batch_bytes = 0
    for content in contents:
        object_id = _blob_id(content)
        if object_id in seen:
            continue
        seen.add(object_id)
        entry = _blob_header(len(content)) + zlib.compress(content)
        if batch and batch_bytes + len(entry) > maximum_pack_bytes - 32:
            _publish_pack(directory, batch, durable=durable)
            batch, batch_bytes = [], 0
        batch.append((object_id, entry))
        batch_bytes += len(entry)
    if batch:
        _publish_pack(directory, batch, durable=durable)


def _publish_pack(directory: Path, entries: list[tuple[bytes, bytes]], *, durable: bool) -> None:
    """Write one pack and its index under temporary names, then rename them into place."""
    header = b"PACK" + struct.pack(">II", 2, len(entries))
    checksum = hashlib.sha1(header, usedforsecurity=False)  # Git's object format.
    located: list[tuple[bytes, int, int]] = []
    offset = len(header)
    for object_id, entry in entries:
        located.append((object_id, zlib.crc32(entry), offset))
        checksum.update(entry)
        offset += len(entry)
    trailer = checksum.digest()

    def write_pack(stream: BinaryIO) -> None:
        stream.write(header)
        for _, entry in entries:
            stream.write(entry)
        stream.write(trailer)

    index = _index_bytes(located, trailer)
    temporary: list[Path] = []
    try:
        temporary.append(_write_temporary(directory, ".pack", write_pack, durable=durable))
        temporary.append(_write_temporary(directory, ".idx", index, durable=durable))
        name = f"pack-{trailer.hex()}"
        for path, suffix in zip(temporary, (".pack", ".idx"), strict=True):
            path.replace(directory / f"{name}{suffix}")
    finally:
        for path in temporary:
            path.unlink(missing_ok=True)
    if durable:
        _sync_directory(directory)


def _index_bytes(located: list[tuple[bytes, int, int]], pack_checksum: bytes) -> bytes:
    """An index v2: fan-out table, sorted IDs, CRC-32s and offsets, then both checksums."""
    ordered = sorted(located)
    fan_out = [0] * 256
    for object_id, _, _ in ordered:
        fan_out[object_id[0]] += 1
    running = 0
    for first_byte in range(256):
        running += fan_out[first_byte]
        fan_out[first_byte] = running
    body = b"".join(
        (
            _INDEX_HEADER,
            struct.pack(">256I", *fan_out),
            b"".join(object_id for object_id, _, _ in ordered),
            b"".join(struct.pack(">I", crc) for _, crc, _ in ordered),
            b"".join(struct.pack(">I", offset) for _, _, offset in ordered),
            pack_checksum,
        )
    )
    return body + hashlib.sha1(body, usedforsecurity=False).digest()


def _write_temporary(
    directory: Path, suffix: str, content: bytes | Callable[[BinaryIO], None], *, durable: bool
) -> Path:
    descriptor, name = tempfile.mkstemp(dir=directory, prefix="tmp_dmw_", suffix=suffix)
    path = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            if isinstance(content, bytes):
                stream.write(content)
            else:
                content(stream)
            _flush(stream, durable=durable)
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return path


def _flush(stream: BinaryIO, *, durable: bool) -> None:
    stream.flush()
    if durable:
        os.fsync(stream.fileno())


def _sync_directory(directory: Path) -> None:
    """Make the renames durable. Windows cannot open a directory for syncing."""
    if os.name == "nt":
        return
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _blob_id(content: bytes) -> bytes:
    object_header = b"blob %d\0" % len(content)
    return hashlib.sha1(object_header + content, usedforsecurity=False).digest()


def _blob_header(size: int) -> bytes:
    """A pack entry's type and size: 3 type bits and 4 size bits, then 7 bits a byte."""
    first, size = (_BLOB_TYPE << 4) | (size & 0x0F), size >> 4
    header = bytearray([first | (0x80 if size else 0)])
    while size:
        byte, size = size & 0x7F, size >> 7
        header.append(byte | (0x80 if size else 0))
    return bytes(header)
