# RG extraction skill: a targeted seed

Johannes, 30 Nov 14:36: "a new process that is similar to the demo process, that has guidelines
as an input for how to use the model at hand … kinda just the same workflow as the 4 step
instance extraction workflow but with an added skill and i would like to see the skill and i
woudl like to be able to review and edit the Process schema myself"
([his words](../../../../../docs/sources/johannes-intent-2026-10-27-frontend.md)). This seed
brings RG's two skills for that to a server's RG project as one change set, and nothing else;
it holds no file of its own. The items are in `../rg-demo-examples/items/skills/`.

- **"rg-extraction-profile"** (added): Daniel Motz's extraction profile for the RG,
  HisQu/Ontology-Development `core@5fbe063`, `src/guide/extraction.md`, unchanged inside the skill
  (his 15:15 answer: yes), after a short part on applying it in DMW. No step uses it yet:
  Johannes adds it to his own copy of the demo Extraction.
- **"rg-worked-vitae"** (replaced): point 5 now keeps every `fco:ExplicitMention` and
  `fco:EntityAttestation` (his 16:04 answer: yes). The old point 5 told the agent to leave out
  the vitae's anchoring terms; the orchestrator found that the 30 Nov Runs left out the mentions
  with them.

```
just deploy-load https://<domain> seed-rg-extraction-skill <email> <RG project ID> --password-stdin < <card file>
```

It reports 1 added and 1 replaced. It reads the project's versions first and writes nothing if
"rg-worked-vitae" is at another version than `372ab949…`, the one the 4 Nov D-7 load of
`../rg-demo-workflows` left, or "rg-extraction-profile" is there at another version. A run again
finds both at this seed's versions and changes nothing. The expected old version is the last
recorded load, not a confirmed live reading: an edit made on the server since is refused, never
overwritten.

The demo steps on the server keep the version of "rg-worked-vitae" they pin. In this seed they pin
the new one, so a fresh load runs the new point 5; on a server, a step takes it when its skill is
chosen again in the step editor.
