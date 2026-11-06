# RG view profile: a targeted seed

Replaces RG's view profile (`../items/artifacts/abox-view.json`, `dmw-abox-view/1`, abox-view.md
AB-5) over exactly the recorded seed baseline `616c19fd8ae70a177361c42991d18a234912f29e`,
and nothing else. The new version explicitly selects `fco:ExtractedContent` as statements
and declares no part role (Johannes, 6 Nov). All existing presentation bindings, interim
role words and the item ID stay as they are. The provenance mapping's fragment class still
describes evidence spans; it is not a view part role. The API fallback remains for older profiles.

The expected old version is **provisional seed-baseline evidence, not a confirmed live
reference**. Before D-7, the release owner must confirm the deployed item reference through
the supported API. An unrelated revision must be reconciled by its owner, never overwritten
by loosening this guard. No live confirmation or data load is claimed by this seed change.

`just seed-rg-view-profile <email> <RG project ID>`; on a deployed server
`just deploy-load https://<domain> seed-rg-view-profile <email> <RG project ID> --password-stdin`,
which reports 1 replaced. It reads the project's versions first and writes nothing if the profile is
at another version. A full RG load (`seed-rg`, `seed-rg-full`) brings the same item with the rest.
