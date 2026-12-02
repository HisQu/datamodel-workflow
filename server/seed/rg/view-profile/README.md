# RG view profile: a targeted seed

Replaces RG's view item (`../items/artifacts/abox-view.json`, `dmw-abox-view/1`, document-view.md
§2) over exactly `b2d6c877ea731593d17799e655dadd2e8510828c`, and nothing else. That is the
item of 25 Nov (packages 2 and 3: Daniel's layout, RG's words at RG, the entity layer's name),
which the deployed reader shows (its entity layer reads "Entitätsannotation"); the 7 Nov load
had left `fba0b483…`. The new version adds `word_links` (#256): the attestation's link is the
one that says whose words a record carries. The item ID and the bindings stay as they are.

The expected old version is **inferred from what the deployed reader shows, not a confirmed live reference**. Before D-7, the release owner must confirm the deployed item reference through
the supported API. An unrelated revision must be reconciled by its owner, never overwritten
by loosening this guard. No live confirmation or data load is claimed by this seed change.

`just seed-rg-view-profile <email> <RG project ID>`; on a deployed server
`just deploy-load https://<domain> seed-rg-view-profile <email> <RG project ID> --password-stdin`,
which reports 1 replaced. It reads the project's versions first and writes nothing if the profile is
at another version. A full RG load (`seed-rg`, `seed-rg-full`) brings the same item with the rest.
