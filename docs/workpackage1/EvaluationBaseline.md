# Evaluation baseline: candidate scaffold and review gate

Status: offline tooling implemented; the candidate core ontology is pinned and Johannes
represents both review perspectives. Corpus selection, prompt/CQ pins and domain approval
are pending. No reviewed gold dataset or generation-quality result is supplied by this
workpackage. The [manifest](../../tests/fixtures/evaluation/manifest.json) intentionally
contains **zero documents**, null prompt/CQ reference pins, a null grading rubric and no approvals.

## Confirmed selection and reviewer assignment

Johannes confirmed that he can represent both the workflow-owner and historian
perspectives. Two distinct people are not required: eventual approval records may use
his name for both `johannes` and `historian` roles. These remain two explicit review
perspectives, and this assignment does not approve the as-yet unfinished dataset.

The selected ontology is the six-file Core Ontology set from the `core` branch of
Ontology-Development. The candidate manifest pins the observed revision
`ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4`; see
[CoreOntologyBaseline](CoreOntologyBaseline.md) for file/import verification and the
integration gaps. Later branch changes require a deliberate new pin and fresh review.
Patrick's ongoing frontend integration is a separate dependency, reported by Johannes;
its delivery is not established by this ontology inspection.

The explicit proposed split is **roughly 20 documents total: 10 development plus 10
held-out**, not 20 development plus another 10. Johannes and the historians must approve
the selection, expected output and grading rubric. The split is a proposal until that
review happens; the committed scaffold does not silently treat it as approved.

## Personas and workflow modes

The two end-user perspectives apply to **both** workflow modes:

| Persona | User story to evaluate |
|---|---|
| Johannes | Direct and configure the modelling/extraction task, its datamodel and evaluation criteria, then judge whether the resulting behaviour serves the intended workflow. |
| Historians | Inspect the source evidence and proposed output, identify unsupported or missing claims, and correct or accept the result using the agreed historical criteria. |

`expert_modelling` and `batch_extraction` identify workflow modes, not different users.
Johannes and the historians jointly define and approve good output in each mode.

| Workflow mode | Good output must demonstrate | Approval owner |
|---|---|---|
| `expert_modelling` | A historian can inspect proposed modelling/annotations against the source, relevant terms, intent and CQ answers, then accept or request a concrete correction. | Johannes **and** the historians |
| `batch_extraction` | Extraction into an approved released datamodel produces evidence-backed data that meets the agreed CQ and validation expectations, with failures left visible for review. | Johannes **and** the historians |

This script does not implement either generation workflow. Both workflow modes must
appear in the reviewed manifest. Their balance
within each split, annotation requirements and concrete acceptance thresholds remain
review decisions. DMW owns the backend behaviour and the evaluation evidence. Frontend
implementation is independent; intentional inbox changes may be evaluated when their
behaviour is specified. Keeping a historical screen unchanged is not a quality criterion.

## Offline commands

Run from the repository root with Python 3.12 or later; only the standard library is
needed. No application configuration, credentials, MongoDB, GitHub, provider or network
access is used.

```console
python scripts/evaluation_baseline.py validate tests/fixtures/evaluation/manifest.json
python scripts/evaluation_baseline.py validate tests/fixtures/evaluation/manifest.json --require-reviewed
```

The first command returns exit code 0 for a structurally valid candidate and lists all
pending inputs. **Exit code 0 here is not domain approval.** `reviewed_ready` remains
false. The second command deliberately returns exit code 1 for the current scaffold;
it is the gate to use before reporting a reviewed generation comparison. Malformed
manifests or local evidence mismatches return exit code 1 in either mode. The output is
JSON and includes counts and a review fingerprint.

Use an approved local export of a real source document to create candidate metadata:

```console
python scripts/evaluation_baseline.py candidate tests/fixtures/evaluation/sources/REAL_ID.txt --root tests/fixtures/evaluation --document-id REAL_ID --revision SOURCE_REVISION --origin SOURCE_CATALOGUE_REFERENCE --split development --user-story expert_modelling
```

The names in this command are placeholders, not documents known to exist. The command
requires the actual UTF-8 text file and prints one document record. Add that record to
`documents` in a working manifest; it has no intent, gold terms or CQ outcomes until
reviewers supply them. It does not copy source content, fetch corpus data, change the
manifest or approve anything. `--root` must be the directory containing that manifest;
source files must be inside it. For material that cannot be committed, keep both manifest
and sources in an approved local directory and invoke the same commands there. Do not
commit raw debug prompts or private corpus material merely to populate this scaffold.

## Manifest contract

`schema_version` is 1. `status` is `candidate` or `reviewed`. `proposed_split` records the
development and held-out target counts. Reviewed manifests must contain those exact
counts; changing the targets changes the review fingerprint and requires fresh approval.

`grading_rubric` is a single nonempty text field containing the agreed grading criteria
for both personas across both workflow modes. Null or an omitted field means pending;
blank or non-text values are invalid. A reviewed manifest must have this rubric before
it can pass the gate. The rubric participates in the review fingerprint, so changing
it invalidates existing approvals. This is a record of reviewer agreement, not an
automatic scoring engine or a check that the criteria are historically adequate.

`references` has three entries: `ontology`, `prompt_set`, and `cq_catalogue`. Each is
null while unavailable, or an object with `repository`, a full 40- or 64-character Git
`commit`, and a nonempty `paths` array identifying the exact repository files used.
Resolve and review the actual ontology modules and prompt set before filling these
fields. Branch names, tags and abbreviated commits fail validation. The offline check
validates pin format; it does **not** fetch the repository, prove the commit exists or
assert that those files were used by a previous run. The reviewer must confirm the
content at each pin. Keep prompt **references**, not raw historical debug prompts, in
this manifest. A prompt set without an immutable repository revision is still a pending
input to this bounded format.

Each `documents` entry contains:

| Field | Meaning |
|---|---|
| `document_id` | Stable corpus document identity; unique across the entire manifest. Do not allocate a second identity to a revision of the same document. |
| `source.path`, `source.sha256` | Manifest-relative source file and SHA-256 of its exact UTF-8 bytes, including newlines. Traversal and symlink escapes are rejected. |
| `source.revision`, `source.origin` | Explicit source revision and provenance reference supplied by the corpus owner. |
| `split` | `development` or `held_out`. |
| `user_story` | The existing field/CLI name for the workflow mode: `expert_modelling` or `batch_extraction`. It does not select a persona; both personas apply to both modes. |
| `segments` | Nonempty array of stable `segment_id`, `start`, `end` and `sha256`. Offsets are zero-based, half-open Unicode character offsets in the unnormalised decoded source. The hash covers the UTF-8 encoding of that exact substring. |
| `intent` | The user's modelling/extraction intent; null means pending. |
| `expected_relevant_terms` | Reviewed full IRIs; null means unknown, while `[]` asserts that the reviewed relevant set is empty. The script checks list structure and duplicates, not ontology membership. |
| `expected_cqs` | Explicit scoped CQ outcomes described below; an empty list is pending. |

The candidate command creates one whole-document segment named `document`. Replace it
with the real segment identities and boundaries needed by the corpus before review.
The validator checks local hashes and boundaries; it does not infer historical meaning
or require segments to cover all text. Duplicate document IDs and duplicate source text
(also after whitespace normalisation) are rejected, including across splits. Near
duplicates and related entries still need a human leakage review.

Each CQ entry has `cq_id` (the question identity at the pinned catalogue revision),
`scope` (the source/segment and interpretation to which it applies), and `outcome`:

| `outcome` | Required evidence |
|---|---|
| `pending` | No reviewed outcome yet; blocks the reviewed gate. |
| `answer` | Nonempty `expected_answer` text recording the concrete expected answer. |
| `no_answer` | Nonempty `reason` explaining why the source cannot support an answer. |
| `out_of_scope` | Nonempty `reason` explaining the deliberate exclusion. |

This distinguishes an unanswered question from an intentional negative or scope
decision. Store the expected answer, not just “should pass”. Later CQ execution can
translate reviewed expectations into queries, but this script does not execute SPARQL,
validate generated RDF/SHACL, calculate ranking recall or grade generated output.

## Reviewing and freezing the baseline

1. Johannes and the historians select the real documents, approve the two personas'
   needs in both workflow modes, agree the proposed split and check near-duplicate or
   related-source leakage. Record the agreed criteria in `grading_rubric`.
2. Record source revisions, exact text hashes and real segments. Pin the confirmed
   ontology modules, prompt set and CQ catalogue. Fill intent, relevant terms and CQ
   outcomes against that material. Preserve the previous frozen manifest if replacing
   an existing baseline; record the reason in the replacement manifest.
3. Run candidate validation and resolve structural errors and domain-dependent pending
   inputs. Keep held-out content out of ranking/prompt tuning and accepted examples.
   Reviewers may establish held-out expectations before freezing; generation developers
   should not use its outcomes to tune the development run. This CLI is not an access
   control system and cannot enforce that separation.
4. Record genuine approvals in `approvals`. Each entry has `role` (`johannes` or
   `historian`), `name`, ISO `date` and `review_sha256` copied from validation output.
   At least one named approval in **each** role is required. A recorded role is a human
   attestation, not authenticated identity; do not add approvals on anyone's behalf.
5. Set `status` to `reviewed` and run `--require-reviewed`. The review fingerprint is
   SHA-256 of canonical JSON with sorted keys, compact separators and UTF-8 characters,
   excluding only `status` and `approvals`. Any content change, including a reference,
   split, intent, source revision, grading rubric or expected answer, invalidates existing approvals.
   The validator also rechecks source bytes, so editing a file cannot bypass the gate.

The fixture review approves expected output, not a model run. The `grading_rubric` must
record how Johannes and the historians apply `accept as is`, `minor edits` and `major
edits`, what constitutes an unacceptable error, and the thresholds required in each
workflow mode from both personas' perspectives. Record validation results and both reviewers' grades with the run's exact
baseline fingerprint, code/environment/dependency pins, actual model identity and
settings. Technical success and historical accuracy are separate judgments. No score,
threshold or domain approval is invented by these tests.

## Historical availability and cost

A read-only inspection on 2026-09-22 of the source checkout's local `debug_output`
directory found 21 readable JSON files, including one non-object value. Seventeen
contained `prompts`, `ontology_version` and
`context_mode_estimated_ontology_tokens`; three contained `ontology_ref`. A recursive
scan of JSON field names found no `usage`, `input_tokens`, `output_tokens`,
`cached_tokens`, `prompt_tokens`, `completion_tokens`, `total_tokens`, `cost` or
`latency_ms` fields. These are availability counts for local files, not run or document
counts; they are not a historical quality benchmark. No raw content was copied here.

Observed ontology-context estimates are not billed input tokens and do not measure
cached tokens, retries, output, queue time or monetary cost. Historical cost is therefore
**unknown**, not zero, on this evidence. Future measurements must preserve:

- `null`/missing for unavailable input, output, cached tokens, latency or cost;
- numeric `0` only when the provider or measurement actually reports zero;
- the provider field mapping, whether cached tokens are already included in input, and
  the price/version and currency used for any computed cost;
- measured and estimated values as separate observations, including retries and queue
  time where available. Report measurement coverage when aggregating; never fill missing
  usage with zero to produce an apparently complete cost total.

Keep old-ontology historical cost separate from new-core quality. Legacy generated
annotations and ontologies are not automatically examples or gold for the new core.
No historical provider run was reproduced and no paid generation was performed here.

## Exact pending inputs

- Corpus owner supplies/selects roughly 20 real source documents with provenance,
  text revisions, lawful storage location and segment identities; approves the proposed
  10/10 split and exclusions with Johannes and historians.
- Ontology owner confirms the six-module candidate pinned in
  [CoreOntologyBaseline](CoreOntologyBaseline.md), including unresolved import details.
  A pinned candidate does not itself establish an approved complete closure.
- Prompt owner supplies the immutable pre-change prompt-set revision and relevant paths.
- CQ reviewers identify the applicable pinned catalogue and approved question IDs. The
  RG catalogue in `docs/references/kompetenzfragen_RG_gesamtkatalog_1.md` is available
  for review, but is not assumed to be approved. The English
  [factoid_core.md](https://github.com/HisQu/Ontology-Development/blob/ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4/src/cq/factoid_core.md)
  is now located in the pinned core repository and also awaits fixture/expectation review.
  These benchmark inputs do not gate exploratory modelling from a new user request.
- Johannes, representing both user perspectives, supplies intent, relevant terms, CQ scope and
  expected answers/reasons for each document, and the `grading_rubric` with acceptance
  thresholds addressing both personas in both workflow modes, then approve the exact
  manifest fingerprint.
- The owner of historical runs supplies measured usage/latency and immutable run
  references if an actual historical cost comparison is required. Current debug files
  cannot supply those measurements.

Workpackage1's fixture tooling can be verified now. **W1-AC3 remains pending** until
the real snapshot and reviewed expectations exist. Unit tests use temporary synthetic
strings only to verify hash integrity, gates and error behaviour; they are not committed
evaluation documents or evidence of domain quality.
