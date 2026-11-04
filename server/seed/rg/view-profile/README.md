# RG view profile: a targeted seed

Replaces RG's view profile (`../items/artifacts/abox-view.json`, `dmw-abox-view/1`, abox-view.md
AB-5) over exactly the version the deployed server holds (`379ca081`: the statement cards), and
nothing else. The new version adds each text's date and archive, dates and amounts read as one
value, the entity groups with their links, and the conclusions. RG's bindings already bind the
role `abox_view` to this item by its ID, so they stay as they are.

`just seed-rg-view-profile <email> <RG project ID>`; on a deployed server
`just deploy-load https://<domain> seed-rg-view-profile <email> <RG project ID> --password-stdin`,
which reports 1 replaced. It reads the project's versions first and writes nothing if the profile is
at another version. A full RG load (`seed-rg`, `seed-rg-full`) brings the same item with the rest.
