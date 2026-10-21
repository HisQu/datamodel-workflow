# v1 parity of the RG modelling workflow (2026-10-21)

Status: built provisionally, awaiting acceptance · Johannes asked for v1 parity of the RG
modelling workflow and prioritised it. The design is
[v1-workflow-as-processes.md](../../components/v1-workflow-as-processes.md); this page
records what was built on top of MVP 1's slice, how, and what is left.

Everything ran on a disposable stack (MongoDB `dmw-pc-mongo`, the server from a snapshot of
`HEAD`, the fictional curator `curator@example.org`, a connector paired with the shared
connector data and its dedicated agent profiles) and reached the seeds only through
`dmw-seed-export`. After each export, two small scripts keep what an export would only
churn: an RDF item isomorphic to its seed file keeps the seed's bytes (as in the ontology
move), and an item whose version is unchanged keeps its earlier `provenance.json` entry.

## 1. Few-shot examples by similarity (v1 C2, D4)

The RG campaign authored this in the app on its own stack
([campaign.md](campaign.md#few-shot-examples-by-similarity-2026-10-20-evening)); it never
reached the seed. Its items were read from the campaign's content repository (read only;
`dmw-rgcamp-mongo` was not started) and proposed in the library as one change set
(`Few-shot examples by similarity (v1 C2, D4) from the RG campaign`), merged after the
curator's audit:

- **Byte for byte from the campaign** (campaign change sets `01a159ea…`, `01a159eb…`, each
  reviewed there by the curator and Ben Reviewer): the tools `embed_units`, `vector_query`,
  `lexical_match`, `merge_rankings`; the steps "Embed the candidate examples", "Rank the
  examples by vector similarity", "Rank the examples by lexical similarity", "Fuse the
  example rankings"; the sub-Workflow "Select similar examples" (exports `examples`). The
  versions are the campaign's, so its saved runs name the same versions.
- **Merged three-way** (RGC-36's method): the library's current propose prompt, propose
  step and modelling Workflow, plus exactly what the campaign's few-shot change set added:
  the prompt's "Similar examples" section with `{examples}`; the step's optional `similar`
  input (`item_refs`) and the `examples` placeholder (`few_shot_examples@1`, ranking from
  `similar`, at most 3, with notes, reduced before `questions`); the Workflow's
  `similar_examples` input sub-Workflow bound to `propose.similar`. The term candidates,
  PS-13's required `candidates` input, the bound corpus description and the alignment rules
  stay as they were.

Checks pass; the only findings are two warnings that were there before (PS-6 on an old tool
version, PS-13 on the import Workflow). The candidates are the project's few-shot examples
tagged `modelling`, through `few_shot_examples@1` (at most 20, RGC-31).
