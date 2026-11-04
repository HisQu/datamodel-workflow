# RG view profile: a targeted seed

Adds RG's view profile (`../items/artifacts/abox-view.json`, `dmw-abox-view/1`, abox-view.md
AB-5) and binds it to the role `abox_view` in RG's bindings, over exactly the bindings version RG
shipped before (`3ffb3471`), and nothing else. The regest view then folds the evidence layer RG's
modelling conventions ask for (mentions, entity attestations, evidence sets, the entry's
structure, the extraction run, `fcx:hasStatus`) under each statement.

`just seed-rg-view-profile <email> <RG project ID>`; on a deployed server
`just deploy-load https://<domain> seed-rg-view-profile <email> <RG project ID>`. It reads the
project's versions first and writes nothing if its bindings are at another version. A full RG load
(`seed-rg`, `seed-rg-full`) brings the same two items with the rest.
