# RG library move, the demos: a targeted seed

After `seed-rg-library-move` (`../../library-move`) gave RG its own "Propose the model change"
prompt, this seed moves the modelling demo onto it, and nothing else: the step "Propose data
model changes (demo)" pins RG's prompt instead of the library's, and the Workflow "Model a new
regest entry (demo)" pins that step's new version. `seed.json` names both with the version the
project must hold now (the RG demo seed's, `../rg-demo-examples`); a project that holds
another version, or no demo, is refused before anything is written. Both are process changes,
so one curator's approval merges them.

```
just deploy-load https://<domain> seed-rg-library-move-demos <email> <RG project ID> --password-stdin
```

Run again after it merged, it finds both at the seed's version and changes nothing.
