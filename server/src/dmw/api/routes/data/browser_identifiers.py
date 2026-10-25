"""HTML destinations for issued IRIs; machine representations stay at the resolver."""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import quote

from dmw.api.resources import application_resources
from dmw.data import DatasetIri, ExtractionIri, ItemVersionIri, ResultKey, ThreadIri
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from fastapi import Request

    from dmw.data import ResolvedIri


def prefers_html(accept: str) -> bool:
    """Explicit HTML must outrank JSON/RDF. Wildcards retain the JSON default."""
    qualities: dict[str, float] = {}
    for entry in accept.split(","):
        media, *parameters = entry.strip().lower().split(";")
        quality = 1.0
        for parameter in parameters:
            if parameter.strip().startswith("q="):
                try:
                    quality = float(parameter.strip()[2:])
                except ValueError:
                    quality = 0.0
        qualities[media] = max(qualities.get(media, 0.0), quality)
    html = qualities.get("text/html", 0.0)
    machine = max(
        (
            qualities.get(media, 0.0)
            for media in ("application/json", "application/n-quads", "application/trig")
        ),
        default=0.0,
    )
    return html > 0 and html > machine


async def browser_destination(resolved: ResolvedIri, request: Request) -> str | None:
    """The destination's ordinary API read enforces access and renders errors in the UI."""
    match resolved:
        case ExtractionIri(source=source):
            key = ResultKey.parse(str(source))
            path = f"/data/extractions/{key.thread_id}/{key.entry_number}"
            return path + (f"?revision={key.revision}" if key.revision else "")
        case DatasetIri(dataset_id=dataset_id, version=version):
            return f"/data/datasets/{dataset_id}" + (f"#version-{version}" if version else "")
        case ItemVersionIri(reference=reference, segment=segment):
            content = application_resources(request).content
            try:
                await content.project_content.collection_of_item(reference.item_id)
                path = f"/items/{quote(str(reference), safe='')}"
            except DmwError as error:
                if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
                    raise
                try:
                    await content.corpora.corpus_of_item(reference.item_id)
                    path = f"/sources/{quote(str(reference), safe='')}"
                    if segment is not None:
                        path += f"#{quote(str(segment.segment_path), safe='/')}"
                except DmwError as missing:
                    if missing.code is not ErrorCode.RESOURCE_NOT_FOUND:
                        raise
                    path = f"/items/{quote(str(reference), safe='')}"
            return path
        case ThreadIri(thread_id=thread_id, entry=entry):
            return f"/threads/{thread_id}" + (f"#{entry.entry_number}" if entry else "")
        case _:
            return None
