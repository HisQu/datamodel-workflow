# WP11 offline held-out comparison

`python -m scripts.evaluate_generation MANIFEST.json COMPARISON.json` compares
already saved Mode A results. It makes no provider, database, network or checker
calls. The [WP1 fixture gate](../workpackage1/EvaluationBaseline.md) must first
accept `MANIFEST.json` as reviewed. The committed empty scaffold cannot pass.

The comparison file has `schema_version: 1`, a reviewed `study` pinning both
prompts, and one `cases` entry per held-out
`document_id`. Each case supplies `baseline` and `candidate` objects with paths
to exported `PreparedModellingRun` and `ModellingOutput` JSON files, relative to
the comparison file. One run selects one exact source document. Export existing
attempt `work.prepared` and saved draft `body.content` as separate JSON files;
the command never reconstructs prompts or model answers. For example:

```json
{
  "schema_version": 1,
  "study": {
    "manifest_review_sha256": "REVIEWED_MANIFEST_FINGERPRINT",
    "prompt_pins": {
      "baseline": {"repository": "owner/repo", "commit": "40_CHAR_COMMIT", "path": "prompts/baseline.yaml", "sha256": "64_CHAR_SHA256"},
      "candidate": {"repository": "owner/repo", "commit": "OTHER_40_CHAR_COMMIT", "path": "prompts/candidate.yaml", "sha256": "OTHER_64_CHAR_SHA256"}
    },
    "approvals": []
  },
  "cases": [{
    "document_id": "REVIEWED_HELD_OUT_ID",
    "baseline": {"prepared": "baseline-prepared.json", "output": "baseline-output.json"},
    "candidate": {"prepared": "candidate-prepared.json", "output": "candidate-output.json"}
  }]
}
```

Fill `study.approvals` with named, dated `johannes` and `historian` entries. Each
entry's `review_sha256` is the canonical `review_fingerprint(study)` from
`scripts.evaluation_baseline`, excluding only the approvals themselves. The
study fingerprint binds both prompt pins to the reviewed fixture fingerprint;
changing either prompt pin requires fresh study approval. The command verifies
source revision, text hash, segment IDs/offsets and reviewed intent,
prepared/output hashes, the
reviewed ontology pin, both approved prompt pins, and paired provider, model and
snapshot. Baseline and candidate may use different prompt commits, bytes and
stage compositions. It reports each run's technical result and checker CQ statuses. A
checker pass does not by itself compare the reviewed natural-language expected
answer to the generated interpretation.

To record that comparison, each run may include `grades.johannes` and
`grades.historian`, each with `name`, `grade` (`accept_as_is`, `minor_edits`,
`major_edits`, or `unacceptable`), `output_sha256` of the exact exported JSON
bytes, and explicit `cq_answers_reviewed` and `relevant_terms_reviewed`
booleans. Both roles must grade both variants and assess the reviewed CQ and
relevant-term expectations before a paired case is ready. The same
person may fill both roles, preserving the two review perspectives. Any missing
run, stale source/pin, failed or unavailable technical check, unassessed CQ,
missing grade or worse candidate grade remains visible as a finding. Exit code
zero means the recorded comparison is complete under these declared checks;
it is not release approval, historical truth, or the WP11 acceptance decision.

The current repository has no approved held-out corpus or grades. Tests use
synthetic documents and a mock completion adapter solely to verify the command.
