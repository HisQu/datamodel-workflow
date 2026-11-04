# RG demo Workflows: a targeted seed

Johannes, 3 Nov 2026, 21:41: "two demo workflows in the mornign that fully work and produce good
outputs … for - tbox creation on a new regesta - abox creation … And including a review step"
([his words](../../../../../docs/sources/johannes-intent-2026-10-27-frontend.md)). This seed
moves a server's RG project to these demo items, and nothing else; it holds no file of its own.
Its `replaces` names the versions live RG holds before the load; the items are in
`../rg-demo-examples/items` (the Workflows, steps, skill), `../items` and `../../items` (RG's
corpus description, conventions, shapes and test data).

- **"Model a new regest entry (demo)"** (TBox): from one entry, the agent annotates it, drafts
  questions, proposes the classes and properties RG's model lacks, and checks them, all in one
  change set. Only the last step waits for a person (Johannes, 4 Nov 06:51: "only the very last
  gate for the datamodel merge waits for a curator"): "Review the change (demo)" shows the
  change set, the annotations, their check and the questions' flags, then merges.
- **"Extract a regest's instance data (demo)"** (ABox): one decision, accepting into the
  knowledge data in the regest view; the agent reads Daniel Motz's three worked vitae on demand.
- RG's date shape and its test data, and a corpus description that names no abbreviations table
  for the agents. RG's conventions, rule 2.9's two-digit-year sentence among them, moved with this
  seed until 4 Nov; since then they move on their own (`../rg-conventions-update`).

```
just deploy-load https://<domain> seed-rg-demo-workflows <email> <RG project ID>
```

It stops before writing anything if the project holds any of these items at another version
than the one named in `seed.json`. The Workflows name library history 29's versions, so the
project's library pin must be history 29 or later (it moves at each deploy).
