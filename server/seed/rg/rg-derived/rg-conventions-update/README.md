# RG conventions update: a targeted seed

Moves a server's "Modelling conventions for the RG" (`../../items/artifacts/modelling-conventions.md`)
from the version live RG has held since 4 Nov (`139e2a67`, rule 2.9's two-digit year) to the one
with F165, and nothing else; it holds no file of its own. Johannes, 4 Nov 15:57: "Yes i take that
recommendation and get it in the 21:00 version" ([F165](../../../../../docs/decisions-frontend.md)).
Under "New terms" it says:

- a register form that matches a concept of the bound taxonomy means reuse: the RGO term whose
  definition covers the concept, modelled in FCO's and RGO's structure, with no class just to
  express doubt;
- a new term maps with `skos:exactMatch`, `closeMatch`, `broadMatch` or `narrowMatch`, never
  `skos:relatedMatch`, as AL-3 requires; `dmwt:noReferenceMatch` only when no concept fits.

```
just deploy-load https://<domain> seed-rg-conventions-update <email> <RG project ID>
```

It stops before writing anything if the project holds the conventions at another version. The
conventions are an artifact, not an executable item, so a load by one of RG's curators merges its
change set once its checks pass; it stays in RG's history as that change set.
