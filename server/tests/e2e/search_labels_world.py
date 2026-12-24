"""Two fictional entries whose labels lie in different parts, for the walk of a search filtered by a
label (#167, #218, #222), staged for `just sandbox walk`.

    python -m tests.e2e.search_labels_world --sandbox-stage

Stages, through every real module, with no LLM and no Run, a register that names its kinds of
segment in German and English and is cited as `V7/12/1`. All five of its numbered parts say "Asks";
a place is marked in V7/12's first part and in V7/13's head, so three of them have a place on
themselves or on their head, and V7/12's other two have none. Pages: `documents`, the Documents
page, whose sidebar searches. Ada Fictional administers the project. Fictional people and texts
only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final

from tests.api.threads_setup import _ok, build_api_world
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.e2e.visible_text_world import _merge_workflow, merge_annotations
from tests.support import at, each, facts_of

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

NAMED_SEGMENTATION: Final[dict[str, JsonValue]] = {
    "format": "dmw-segmentation/1",
    "document_segment_type": "entry",
    "rules": {
        "entry": {
            "boundary_pattern": r"(?m)^\d+\.\s",
            "leading_segment_type": "head",
            "repeated_segment_type": "part",
            "trim_whitespace": True,
        }
    },
    "segment_labels": {
        "head": [{"language": "en", "text": "Head"}, {"language": "de", "text": "Kopf"}],
        "part": [{"language": "en", "text": "Petition"}, {"language": "de", "text": "Gesuch"}],
    },
    "citation_forms": [{"short": "{document}/{segment}", "first": 0}],
}
ENTRIES: Final = {
    "V7/12": "Hugo Klammer, notary of a made-up town.\n1. Asks for a seal in Sonstwo.\n"
    "2. Asks for a letter of protection.\n3. Asks for a dispensation.",
    "V7/13": "Imma Erfunden, abbess of Nirgendwo.\n1. Asks for a chaplain.\n2. Asks for a seal.",
}
MARKS: Final = (
    ("V7/12", "person", "head", "Hugo Klammer"),
    ("V7/12", "place", "part.1", "Sonstwo"),
    ("V7/13", "place", "head", "Nirgendwo"),
)


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    label_list = _merge_workflow(client, world)
    corpus = str(at(facts_of(world.thread_body), "bindings", "corpus_version")).split("@")[0]
    imported = _ok(
        client.post(
            f"/api/corpora/{corpus}/imports",
            json={
                "mode": "replace_all",
                "expected_version": None,
                "segmentation": NAMED_SEGMENTATION,
                "documents": [
                    {"key": key, "text": text, "metadata": {}} for key, text in ENTRIES.items()
                ],
            },
            headers=world.headers,
        )
    )
    version = str(imported["version"]).split("@")[1]
    listing = _ok(
        client.get(f"/api/corpora/{corpus}/versions/{version}/documents", headers=world.headers)
    )
    references = {
        str(at(entry, "key")): str(at(entry, "reference")) for entry in each(listing, "documents")
    }
    for key, text in ENTRIES.items():
        annotations: list[dict[str, JsonValue]] = [
            {
                "segment": f"{references[key]}#{path}",
                "start": text.index(quote),
                "end": text.index(quote) + len(quote),
                "quote": quote,
                "label": label,
                "note": "",
            }
            for marked, label, path, quote in MARKS
            if marked == key
        ]
        merge_annotations(
            client,
            world,
            references[key],
            label_list,
            name=f"Annotations of {key}",
            annotations=annotations,
        )
    return Seed({"administrator": administrator(world)}, {"documents": "/documents"})


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
