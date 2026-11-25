# RG view profile: a targeted seed

Replaces RG's view item (`../items/artifacts/abox-view.json`, `dmw-abox-view/1`, document-view.md
§2) over exactly `fba0b483383f29f4e4404f6e23e412cbd5415674`, and nothing else. That is the
version the 7 Nov D-7 load left on the deployed server (`616c19fd…` → `fba0b483…`, 1 replaced),
as the orchestrator's log records it; the seed has carried the document view's version since
(packages 2 and 3: Daniel's layout, RG's words at RG, the entity layer's name). The item ID and
the bindings stay as they are.

The expected old version is **the last recorded load, not a confirmed live reference**. Before D-7, the release owner must confirm the deployed item reference through
the supported API. An unrelated revision must be reconciled by its owner, never overwritten
by loosening this guard. No live confirmation or data load is claimed by this seed change.

`just seed-rg-view-profile <email> <RG project ID>`; on a deployed server
`just deploy-load https://<domain> seed-rg-view-profile <email> <RG project ID> --password-stdin`,
which reports 1 replaced. It reads the project's versions first and writes nothing if the profile is
at another version. A full RG load (`seed-rg`, `seed-rg-full`) brings the same item with the rest.
