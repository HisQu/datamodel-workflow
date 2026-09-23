from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any


MOCK_ANNOTATION_REGEST_ID = "10100001"

MOCK_ANNOTATION_HEADER_TEXT = "Abardus Alamannus"

MOCK_ANNOTATION_SUBENTRY_TEXT = (
    "qui portavit litteras d. pape ex parte marchionis Moravie et revertitur ad "
    "ipsum cum litteris d. pape I 366 108v."
)


def _first_source_token(text: str) -> str | None:
    match = re.search(r"\w+", text, flags=re.UNICODE)
    return match.group(0) if match else None


def build_mock_annotation_processed_data(
    regest_ids: list[str], raw_texts: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Return deterministic NER fixture data in the pipeline output shape."""
    processed_data: dict[str, Any] = {}

    for regest_id in regest_ids:
        raw = raw_texts.get(regest_id) if raw_texts is not None else None
        if raw is not None:
            header = raw.get("header")
            header_text = header if isinstance(header, str) else ""
            header_token = _first_source_token(header_text)
            subentries = raw.get("subentries")
            subentry_texts = subentries if isinstance(subentries, list) else []
            processed_data[regest_id] = {
                "header": {
                    "text": header_text,
                    "entities": ([{"type": "Person", "value": header_token}]
                                 if header_token else []),
                },
                "subentries": {
                    f"subentry_{index}": {
                        "text": text,
                        "entities": ([{"type": "Quelle", "value": token}]
                                     if (token := _first_source_token(text)) else []),
                    }
                    for index, text in enumerate(subentry_texts)
                    if isinstance(text, str)
                },
            }
            continue
        if regest_id == MOCK_ANNOTATION_REGEST_ID:
            processed_data[regest_id] = {
                "header": {
                    "text": MOCK_ANNOTATION_HEADER_TEXT,
                    "entities": [
                        {"type": "Person", "value": "Abardus Alamannus"},
                    ],
                },
                "subentries": {
                    "subentry_0": {
                        "text": MOCK_ANNOTATION_SUBENTRY_TEXT,
                        "entities": [
                            {"type": "Quelle", "value": "litteras d. pape"},
                            {"type": "Amt", "value": "marchionis"},
                            {"type": "Ort", "value": "Moravie"},
                            {"type": "Quelle", "value": "litteris d. pape"},
                            {"type": "Quelle", "value": "I 366 108v."},
                        ],
                    },
                },
            }
            continue

        processed_data[regest_id] = {
            "header": {"entities": []},
            "subentries": {},
        }

    return processed_data
