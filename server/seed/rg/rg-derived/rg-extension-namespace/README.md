# RG extension namespace: a targeted seed

Adds RG's own module "RG extension" (`../items/ontology-modules/rg-extension.ttl`) to a server's RG
project, and nothing else; it holds no file of its own. The module declares the `rgx:` namespace,
`https://w3id.org/hisqu/rg-extension#`, as an `owl:Ontology` with its preferred prefix. That's
the first machine-readable statement of it: until now only RG's modelling conventions named it.

Johannes, 4 Nov 15:59: "Stop showing we can register later, we should not assume things that
aren't there yet". A Run shows an agent's bare address in a namespace the project's modules
declare as plain text, not as a link to a page that isn't there. RG's namespace needs this
declaration for that.

The module holds no terms yet. The `rgx:` terms RG's curators accept later go into RG extension
modules (the conventions, "Module boundaries and names"). Daniel Motz's pinned modules stay
unchanged.

```
just deploy-load https://<domain> seed-rg-extension-namespace <email> <RG project ID> --password-stdin < <card file>
```

It adds the module (`replaces` null) and stops before writing anything if the project already
holds it at another version. A run again finds it and changes nothing.
