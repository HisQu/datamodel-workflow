# Deployment checklist (Phase 5)

**For Johannes, before the server runs the refactored DMW for real users.** The local setup
is for testing only. Tick each item on the server.

## Database (MongoDB)

- [ ] Runs as a replica set (MongoDB 5+). The API and worker refuse to start otherwise.
- [ ] TLS is required for every client connection; `MONGO_URI` uses `tls=true`.
- [ ] Authentication is on. The application user has rights only on the DMW database.
- [ ] The firewall allows the Mongo port only from the API and worker hosts.
- [ ] Backups run and one restore has been tried. Restoring also needs the
      `DMW_CONNECTION_KEYRING` used at backup time (W17-AC5).

## Corpus access

- [ ] The corpus source uses a **read-only** account (WP27 connectors, and the source
      behind `corpus-source`).
- [ ] The corpus read policy names the people allowed to read sources.

## Application secrets and settings

- [ ] `JWT_SECRET` is at least 32 bytes, random, and not shared with any other system.
- [ ] `DMW_CONNECTION_KEYRING` is set and stored outside the database. Without it,
      personal API keys cannot be decrypted.
- [ ] `ALLOWED_ORIGINS` lists only the real frontend address.
- [ ] Installation API keys are configured only if the project policy allows the
      `installation` route. Personal and local routes need none.
- [ ] GitHub App credentials have write access only to the model and prompt repositories.
- [ ] Every `prompt_source` and the snapshot catalogue are pinned at exact commits.
- [ ] Export destinations hold their bearer tokens in environment variables, not in the
      project file.

## Login protection

- [ ] **Login throttling is in place.** The application has no built-in login rate limit.
      Add one at the reverse proxy (for example nginx `limit_req` on `/auth/login`)
      before going live.
- [ ] HTTPS everywhere at the reverse proxy; HTTP redirects to HTTPS.

## Worker

- [ ] Exactly one worker per deployment, with `--lock-file` on storage the whole
      deployment shares. A second worker refuses to start.
- [ ] After a crash, interrupted runs show as failed and are never repeated
      automatically. Check this once by stopping the worker during a run.
- [ ] The sandbox settings (`sandbox.workers`, task limits) fit the server's CPU and
      memory.

## Release and rollback

- [ ] One rollback rehearsal: deploy, create a draft and an accepted result, roll back,
      roll forward. Nothing is lost, and the old code does not write new-format data
      (W15-AC5).
- [ ] No public export until Lotta's FCO mapping is in place (WP20).
- [ ] The upstream branches (GTA, Embedding, MongoDBAPI, Ontology-Development) are
      merged in the agreed order before the server pulls this branch.
