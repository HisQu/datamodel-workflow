# RG demo Workflows: a targeted seed

Johannes, 3 Nov 2026, 21:41: "two demo workflows in the mornign that fully work and produce good
outputs … for - tbox creation on a new regesta - abox creation … And including a review step"
([his words](../../../../../docs/sources/johannes-intent-2026-10-27-frontend.md)). This seed
loads them into a server's RG project, and nothing else; it holds no file of its own. The items
are in `../rg-demo-examples/items` (the Workflows) and `../../items` (RG's shapes).

- **"Model a new regest entry (demo)"** (TBox, added): from one entry, the agent proposes the
  classes and properties RG's model lacks, checked, for a curator to review and merge.
- **"Extract a regest's instance data (demo)"** (ABox): the next version of the demo Extraction
  F163 added, replaced over exactly the version live RG holds since 3 Nov 21:30 (`b3bb1f22`,
  loaded from `b6d4127d1`), ending in one decision: accept into the knowledge data in the
  regest view.

```
just deploy-load https://<domain> seed-rg-demo-workflows <email> <RG project ID>
```

It stops before writing anything if the project holds any of these items at another version
than the one named in `seed.json`. The Workflows name library versions first shipped in batch
73's library, so the project's library pin must be batch 73's or later.
