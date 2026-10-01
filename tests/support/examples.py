"""In-memory accepted-example store and reviewed annotation records."""

SNAPSHOT = "b" * 64


class AcceptedExamplesStore:
    def __init__(self, eligible, records):
        self.eligible = eligible
        self.records = records
        self.batch_calls = []
        self.eligibility_calls = 0

    async def eligible_document_refs(self, **kwargs):
        self.eligibility_calls += 1
        return self.eligible

    async def accepted_many(self, scopes):
        self.batch_calls.append(scopes)
        return [self.records.get(scope.document.document_id) for scope in scopes]


def annotation_record(label: str, snapshot: str = SNAPSHOT, text: str = "accepted"):
    return {
        "revision": 1,
        "content": {
            "section_spans": [[0, len(text)]],
            "draft": {
                "header": [
                    {"type": label, "value": text, "start": 0, "end": len(text)}
                ],
                "subentries": [],
            },
            "report": {"valid": True, "issues": []},
        },
        "provenance": {
            "snapshot": {"closure_sha256": snapshot},
            "thread_id": "thread",
            "attempt_id": "attempt",
            "draft_item_id": "draft",
            "draft_revision": 1,
            "operation_id": "accept",
        },
    }
