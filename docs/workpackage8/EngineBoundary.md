# WP8 annotation engine boundary

`prepare_annotation(AnnotationInput, prompt_yaml=..., source=...)` is the single pure
preview and execution preparation path. The caller loads exact document text,
source-section offsets, immutable ontology closure, guidelines, selected WP7
knowledge context, authorized WP6 accepted examples, and a Git-pinned YAML prompt
before calling it. Preparation validates exact document and example text hashes,
section offsets, project scope, and example snapshot identity. It pins the prompt
repository/commit/path and content SHA-256, exact ordered provider messages,
initial user intent, configuration, provider/model/options, WP7 index identity,
and ordered example document references in a serializable `PreparedRun`. The
worker must persist that object with its attempt before any provider call.
The configured `request_token_budget` checks GTA's estimated tokens for the
complete rendered message list plus the output reserve. The same cap is
rechecked before a feedback call as message history grows; if it would be
exceeded, the invalid draft remains reviewable with a budget issue. This is a
rough preflight estimate, not a provider-reported or model-specific guarantee.

`run_annotation(prepared, service=..., credentials=...)` calls GTA's
`CompletionService` and returns a serializable `StageResult`. It parses every
response, preserves raw invalid attempts and usage, assigns exact Unicode
code-point spans with the existing annotation-span routine, and sends at most
`feedback_limit` correction requests. Budget exhaustion yields `needs_review`
with a full issue report. GTA rate limits and provider errors propagate to the
queue's policy; this engine does not repeat GTA transport or paid calls. It
does not write drafts, accept outputs, run WP10 RDF/SHACL/CQ checks, or choose
examples/context itself.

Generated and owner-edited annotation content both carry `draft`, `report`,
and `section_spans` (exact half-open offsets in the referenced source text).
The worker stores the generated result; the edit service validates against and
copies the offsets from the pinned prepared run. WP6 returns accepted content with the exact current
source text. The prompt formatter slices that text by these spans, checks that
the sections recompose it exactly, and formats the reviewed draft. This avoids
re-reading another thread or guessing boundaries at line breaks.

The bundled `rg_annotation_v1.yaml` ports the pinned NER instruction text.
A frozen side-by-side test uses rendered messages from the installed NER pin
`ea049def872c2566c45dff5d214d29ee60fe04b0`, with the source hash recorded in the
[fixture](../../tests/fixtures/ner_prompt_baseline.json). It finds identical
instructions after removing the intentional new initial-intent block and trimming
trailing spaces. It runs without a sibling checkout or network. A nonempty WP7 context adds a
separate relevant-datamodel block. The default prompt is included as package
data. Production prompts
should be read through `read_pinned_prompt` at an exact shared Git commit;
default and personal edits share the same safe parser, and personal writes
require the authenticated owner and an injected Git writer.

The backend exposes `GET /api/prompt-sets/default`, team-readable
`GET /api/prompt-sets/personal/{owner_id}/{set_id}`, and owner-scoped
`PUT /api/prompt-sets/personal/{set_id}`. The PUT body supplies YAML content
and the expected current Git blob SHA (null for a new file). A stale blob
returns 409. The server derives `prompts/personal/{owner_id}/{set_id}.yaml`
from the authenticated owner and YAML set ID; it never takes a writable path
from the request. Writes require a configured branch and use the shared GitHub
App writer with a bounded HTTP timeout. The PUT response returns the new
verified blob SHA and an exact `PromptSource` at the resulting commit; a
missing or mismatched Git write receipt is an error. Malformed YAML is rejected
as 422 on PUT or 409 when already stored. A start request may choose a
team-visible personal set by owner,
set ID and exact commit SHA; the prepared run retains that source and its
rendered messages. The current engine accepts exactly one `annotate` stage
with no tools or dependencies and rejects unsupported declarations before a
provider call. No listing, deletion, branch creation or UI editor is part
of this first backend slice.

The engine's output is a draft for WP5 review. A separate WP9 runtime must
authorize the project and source inputs, persist the prepared run and turns,
and expose the existing frontend consumers only after their adapters are
tested. WP10 validation applies after a typed RDF ABox exists; its results
must be attached by that caller rather than hidden inside this annotation
parser.
