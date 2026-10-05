from __future__ import annotations

from typing import Any


MOCK_ANNOTATION_REGEST_ID = "10100001"

MOCK_ANNOTATION_HEADER_TEXT = "Abardus Alamannus"

MOCK_ANNOTATION_SUBENTRY_TEXT = (
    "qui portavit litteras d. pape ex parte marchionis Moravie et revertitur ad "
    "ipsum cum litteris d. pape I 366 108v."
)


def build_mock_annotation_processed_data(regest_ids: list[str]) -> dict[str, Any]:
    """Return deterministic NER fixture data in the pipeline output shape."""
    processed_data: dict[str, Any] = {}

    for regest_id in regest_ids:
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
                            {
                                "type": "Kuriale Überlieferungseinheit",
                                "value": "litteras d. pape",
                            },
                            {"type": "Person", "value": "marchionis"},
                            {"type": "Ort", "value": "Moravie"},
                            {
                                "type": "Kuriale Überlieferungseinheit",
                                "value": "litteris d. pape",
                            },
                            {
                                "type": "Kuriale Überlieferungseinheit",
                                "value": "I 366 108v.",
                            },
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
