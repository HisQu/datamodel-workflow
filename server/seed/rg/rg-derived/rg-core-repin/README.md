# RG core repin: a targeted seed

Johannes, 3 Nov 2026, 15:29: "make sure the ontology is pinned to the newest version (we just
ran the workflow that was created here and it told us no date time is in, and Daniel said that
was one of the latest changes in the core branch) i want to make sure the newest ontology can
actually be used."

This seed moves a server's RG project from the modules RG shipped at `core@946e76d4` to the RG
seed's current ones, with RG's regest rendering, and nothing else. It holds no file of its own: `seed.json` names RG's
module items and its "Upstream ontology modules" artifact in `../items` and `../../items`,
each with the version (Git blob) the project must hold now, so the load never overwrites a
version someone made on the server; it stops before writing anything if one differs.

- Daniel Motz's six modules at HisQu/Ontology-Development `core@c73ab706`, `core`'s head
  (F158): FCX's and RGO's definition texts change (`fcx:statedDate`, `fcx:contentDate`, the
  non-obstance clause); no term is added, removed, renamed or retyped.
- **W3C OWL-Time**, new (`upstream-owl-time.ttl`): FCX writes its date records in it
  (`fcx:dateRecord` to a `time:GeneralDateTimeDescription` with `time:hasTRS`, `time:year`,
  `time:month`, `time:day`, `time:unitType`) but does not import it, and DMW follows no
  `owl:imports` (content D-8). Without the module those terms are declared nowhere, so no
  extraction is offered them: a Run wrote a date record with its role and original
  expression, but no date. The pin is `rdf/time.ttl` of w3c/sdw-time at `dfe369f0`, the file
  http://www.w3.org/2006/time serves (CC BY 4.0), not the editors' draft.
- The pins artifact names all seven.
- **"Render the regests"**, its tool, step and Workflow (`../../items/`), at the regest
  review's versions (origin/v2 `c2110078b`: the regest's date and archive reference, "Nicht
  gezeigt" for statements the view does not show, institutions under "Institutionen"), over
  the versions RG shipped at `73c110e82`. A plain load keeps an existing item, so without this
  seed a server would keep the old rendering.

All of it is one load and one change set.

Load it into one project by its ID (a server may hold two projects named "RG"):

```
just deploy-load https://<domain> seed-rg-core-repin <email> <RG project ID>
```

Run again, it finds its own versions and changes nothing. On a project where any of these
items is at another version it stops with "nothing was loaded" and names each one.
