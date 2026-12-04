"""A JSON body with a strong ETag, the digest of its bytes, and 304 for a cache that has it.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

import hashlib

from fastapi import Request, Response

from dmw.kernel.json_forms import compact_json_text


def json_with_etag(
    request: Request, document: object, *, cache_control: str = "no-cache"
) -> Response:
    """`document` as compact JSON with sorted keys, tagged by its bytes' digest."""
    body = compact_json_text(document, sort_keys=True).encode("utf-8")
    etag = f'"{hashlib.sha256(body).hexdigest()[:32]}"'
    headers = {"ETag": etag, "Cache-Control": cache_control}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return Response(content=body, media_type="application/json", headers=headers)
