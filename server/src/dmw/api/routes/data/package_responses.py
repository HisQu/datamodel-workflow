"""The one response for a dataset version's package, whichever route serves it: the download
route and the version's IRI (K-5, K-10). It says whether the version passed its release
checks (D4): in a header, and in the file name of an unchecked one. The package bytes cannot
say it, because an old version's digest fixes them.

The strong `ETag` is the digest of the bytes sent, so N-Quads and TriG differ and the same
bytes have the same tag on both routes. For N-Quads it equals `package_digest`, the
package's canonical identity, which hashes those bytes.

No `from __future__ import annotations`: FastAPI reads these annotations at runtime.
"""

from typing import Final

from fastapi import Response

from dmw.data import DatasetVersion, NanopublicationExport, PackageFormat
from dmw.kernel.digests import sha256_digest

RELEASE_CHECKS_HEADER: Final = "DMW-Release-Checks"
"""`pass`, or `unchecked` for a version made before the release checks."""
LEFT_OUT_HEADER: Final = "DMW-Left-Out-Without-Statements"
"""How many accepted members a nanopublication export left out for having no statements."""


def package_response(
    version: DatasetVersion,
    package_format: PackageFormat,
    content: bytes,
    *,
    headers: dict[str, str] | None = None,
) -> Response:
    """`content`, the version's package in `package_format`, with its file name, digest and
    release-check label, and any further `headers` of the route."""
    release = version.release
    label = "pass" if version.checks_passed else "unchecked"
    suffix = "" if version.checks_passed else f"-{label}"
    file_name = f"{release.dataset_id}-v{release.number}{suffix}.{package_format.file_extension}"
    return Response(
        content=content,
        media_type=package_format.media_type,
        headers={
            **(headers or {}),
            "Content-Disposition": f'attachment; filename="{file_name}"',
            # A project's data: asked again every time, so a kept copy can't skip the
            # session check.
            "Cache-Control": "private, no-cache",
            "ETag": f'"{sha256_digest(content)}"',
            RELEASE_CHECKS_HEADER: label,
        },
    )


def nanopublications_response(
    version: DatasetVersion, export: NanopublicationExport, *, headers: dict[str, str] | None = None
) -> Response:
    """The version's nanopublication export (`graphs/nanopublications.py`), as TriG, with its
    file name, digest and how many members it left out, whichever route serves it."""
    release = version.release
    file_name = f"{release.dataset_id}-v{release.number}-nanopublications.trig"
    return Response(
        content=export.content,
        media_type=PackageFormat.TRIG.media_type,
        headers={
            **(headers or {}),
            "Content-Disposition": f'attachment; filename="{file_name}"',
            "Cache-Control": "private, no-cache",
            "ETag": f'"{export.digest}"',
            LEFT_OUT_HEADER: str(export.left_out_without_statements),
        },
    )
