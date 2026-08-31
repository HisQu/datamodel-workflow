# Annotation Spans

This document summarizes how annotation spans are inferred, highlighted, and
backfilled for legacy MongoDB annotation documents.

## Runtime Span Logic

Annotation entities are stored with a `type`, a `value`, and, after span
inference, numeric `start` and `end` offsets. Subentry annotations also carry a
zero-based `subentry_index`.

The backend span utility lives in:

- `src/datamodel_workflow/annotation_spans.py`

The runtime matcher uses exact string matching from left to right:

1. Existing spans are accepted only if `text[start:end]` exactly equals the
   entity `value`.
2. Missing or invalid spans are inferred by searching for `value` from the
   current cursor position.
3. After a match, the cursor advances to `start + 1`. This allows nested or
   overlapping annotations, while still preferring left-to-right occurrences.
4. If the value cannot be found, the entity is omitted from the spanned result
   returned to the review UI.

For full regests, header entities are matched against the header text.
Subentry entities are grouped by their zero-based `subentry_index` and matched
against the corresponding subentry text.

## Frontend Highlighting

The review UI expects annotation entities that already have valid `start` and
`end` offsets. The frontend utility in:

- `frontend/src/utils/annotationSpans.ts`

is responsible for validating and rendering spans into highlighted text
segments. Label colors are independent from span inference. The frontend hashes label
names deterministically into color values, so old or currently unknown labels
can still be displayed consistently.

## Legacy Backfill Script

Legacy annotation documents may not contain `start` and `end` offsets. The
one-time migration script is:

- `scripts/backfill_annotation_spans.py`

The script scans annotation documents, loads the matching raw regest text,
infers missing spans with the same exact left-to-right rule, and optionally
writes the updated `header_entities` and `subentry_entities` arrays back to
MongoDB.

The script is standalone with all its rewriting logic only contained there so 
it can be safely deleted after conversion is done.

## Unresolved Entities

During backfill, unresolved entities are preserved in the document unchanged.
They are reported separately so they can be inspected or fixed manually.

An entity becomes unresolved when its `value` cannot be found in the relevant
header or subentry from the current cursor position. This can happen when:

- the value is not present in the raw text,
- the stored value differs from the raw text,
- the annotation order does not match the text order,
- the `subentry_index` is missing or points to a non-existing subentry.

The label `type` does not affect span matching. Only `value`, text section, and
annotation order matter. On normal NER-Assistant behaviour the above unresolved 
entities should never occur, since the prompt explicitly specifies all those 
constraints. 

## Commands

Dry-run the main annotation collection by their Github-Branch , limit only to the first 20 entries, write a JSON report, including unresolved entities (the flags can be disabled to only do a subset of those functionalities):

```bash
.venv/bin/python scripts/backfill_annotation_spans.py --branch main --limit 20 --report-json /tmp/span-backfill-report.json
```

Restrict the run to specific documents:

```bash
.venv/bin/python scripts/backfill_annotation_spans.py --branch main --regest-id 10506342 --version 1.5.8
```
Adding the `--write` flag will modify the retrieved entries with their spans. 
