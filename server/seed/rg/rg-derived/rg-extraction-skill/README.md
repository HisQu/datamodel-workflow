# RG extraction with the extraction profile: a targeted seed

Johannes, 30 Nov 14:36: "a new process that is similar to the demo process, that has guidelines
as an input for how to use the model at hand … kinda just the same workflow as the 4 step
instance extraction workflow but with an added skill"; 1 Dec 04:36: "pls get the skill that
corrects and updates the workflow isntalled as one the Agent uses for the extraction"; 05:12:
"can we condense it woutout loosing functionality and still get the best performance out of the
model" ([his words](../../../../../docs/sources/johannes-intent-2026-10-27-frontend.md)). This
seed brings that Workflow, its extract step, RG's extraction skills with their reference, and
the demo they are made from to a server's RG project as one change set, and nothing else; it
holds no file of its own. The items are in `../rg-demo-examples/items/`.

- **"rg-extraction-profile"** (added, `skills/`): how to extract an RG entry, in about 100
  lines: the goal, the few rules the checks enforce with their reasons, where judgment is
  wanted, one example and a self-check.
- **"Extraction profile for the Repertorium Germanicum"** (added, `artifacts/`): the full profile,
  unchanged from HisQu/Ontology-Development `core@5fbe063`, `src/guide/extraction.md`. The skill
  bundles it as `references/extraction-profile.md`, which the agent reads on demand.
- **"rg-worked-vitae"** (replaced, `skills/`): point 5 now keeps every `fco:ExplicitMention` and
  `fco:EntityAttestation`, and allows PROV's `prov:wasDerivedFrom` where the profile asks for it
  (his 30 Nov 16:04 answer: yes). The old point 5 told the agent to leave out the vitae's
  anchoring terms; the orchestrator found that the 30 Nov Runs left out the mentions with them.
- **The demo Extraction and its extract step** (replaced, `workflows/`, `steps/`): the step
  requests the new "rg-worked-vitae", and the Workflow runs that step; nothing else changes.
- **"Extract a regest's instance data with the extraction profile"** ("Instanzdaten eines
  Regests mit dem Extraktionsprofil gewinnen", added, `workflows/`): a copy of the demo
  Extraction, `derived_from` its version in this seed. The same four steps, except that its
  extract step is its own copy:
- **"Extract instance data with the extraction profile"** (added, `steps/`): a copy of the demo's
  extract step, `derived_from` its version in this seed, which requests "rg-extraction-profile"
  beside "rg-worked-vitae".

A copy's `derived_from` must name a version the server holds (P-16), so the demo comes along:
the copies derive from the version both a fresh load and this seed bring.

```
just deploy-load https://<domain> seed-rg-extraction-skill <email> <RG project ID> --password-stdin < <card file>
```

It reports 4 added and 3 replaced. It reads the project's versions first and writes nothing if
"rg-worked-vitae" is at another version than `372ab949…` (the 4 Nov D-7 load's, which the
orchestrator read on live on 30 Nov), the demo's extract step at another than `7f3a86b7…` or its
Extraction at another than `ebc3cb0a…` (b89's, 5 Nov), or one of the four new items is there at
another version. A run again finds all seven at this seed's versions and changes nothing. An
edit made on the server since is refused, never overwritten.

"Model a new regest entry (demo)" on the server keeps the propose step it pins, with the old
"rg-worked-vitae"; in this seed it pins the new one.
