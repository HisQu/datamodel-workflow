The version-one fixture contains synthetic, immutable attempt/output/checkpoint
records from two normal CQ stages run through `run_modelling` with `MockAdapter`.
The second stage consumes the first stage's typed CQ output. Its system message
and finish message expand named blocks before the resolved workflow is frozen.

`saved-workflow-v1.nt` fixes the deterministic PROV projection of those records.
`unrecorded-workflow-v1.nt` fixes the compatibility projection when the two
resolved-workflow fields are absent: saved identities and checkpoint facts remain,
but no execution binding is inferred from the raw prompt. Tests disable the current
prompt parser and pipeline resolver before loading either history, compare exact
projection bytes, and assert that the input records were not rewritten.

The resolved workflow version owns its structural execution DTO. It does not
reapply recipe-authoring placeholder rules or the current stage catalogue to
historical records. The PROV projector version is recorded in the exported graph.
