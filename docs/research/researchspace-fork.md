# DMW's ResearchSpace 4.1.0 fork

Johannes approved this fork on 2026-10-21. [HisQu/RS-DMW-fork](https://github.com/HisQu/RS-DMW-fork)
is a GitHub fork of the canonical [researchspace/researchspace](https://github.com/researchspace/researchspace).
Upstream history, `LICENSE`, `COPYING` and `COPYING.GPLv3` are retained.
The default branch is `dmw/4.1.0`, based on upstream tag `v4.1.0`, commit
`6150c87be1b0a02c7d4c879f807464a7761348f5`. This is the release behind the image
currently pinned in `compose.researchspace.yml`, as confirmed by
[trial RS-1](researchspace-trial.md#rs-1--release-and-deployment).

**Rule: no upstream PRs until Johannes decides per feature.** No upstream pull request
or issue was opened. Keep this pinned fork until upstream releases the fixes.

## Changes

Each defect has its own commit. Paths below are relative to the fork.

- `951ea3850`: `src/main/resources/org/researchspace/security/sso/shiro-sso-oidc-default.ini`
  names `org.pac4j.jee.filter.SecurityFilter`, `CallbackFilter` and `LogoutFilter`.
  Lane R's companion sign-in failed at startup because the shipped
  `io.buji.pac4j.filter.*` classes do not exist in buji-pac4j 8.2.0.
- `8441c8565`: `src/main/java/org/researchspace/security/sso/SSOEnvironment.java`
  resolves `RS_SSO_*` client credentials from process environment variables before
  falling back to the configured secret resolver. Lane R's Hydra login reached the
  OIDC client with blank credentials because the existing resolver only reads
  `secret.*` JVM properties. Discovery and role paths keep Shiro's interpolation.
- `7502af16d`: `src/main/java/org/researchspace/repository/sparql/bearertoken/SPARQLBearerTokenAuthRepositoryFactory.java`
  adds `result.setWritable(httpConfig.isWritable());`. Trial RS-2 and Q-128 found
  that the Bearer repository sent its token but ignored `mph:writable`, so initial
  LDP assets were skipped. The fix also preserves an explicit read-only setting.
  Compilation showed that the one-line trial proposal needs one prerequisite:
  `405ac558f` changes `src/main/java/org/researchspace/repository/sparql/bearertoken/SPARQLBearerTokenAuthRepository.java`
  to extend the existing `CustomSPARQLRepository`, which owns `setWritable`, just as
  ResearchSpace's Basic-auth repository does. No new repository abstraction was added.
- `b33470fc0`: `src/main/resources/org/researchspace/security/sso/shiro-sso-oidc-default.ini`
  declares `io.buji.pac4j.bridge.Pac4jShiroBridge` and binds its `config` to `$config`.
  Lane R found that an OIDC profile with the right role still received REST 401 and
  SPARQL 403 because Shiro saw an anonymous subject (DMW commit `f6b634a5`). Its live
  override proved that the bridge admits the historian's SELECT under the pseudonymous
  user IRI while raw SPARQL updates remain 403. The fork now ships those two lines.

The fork adds focused Java regressions for the filter classes, OIDC parameter
resolution, custom-secret fallback, bridge initialization and Bearer writable settings
with both endpoint layouts.
The full DMW test gate is unnecessary for this report-only DMW change.

## Image and rebuild

Fork commit: `0b34eaf2a8cb9a654d1e44bfce12155e20a0c3ef`.
SHA tag: `ghcr.io/hisqu/rs-dmw-fork:0b34eaf2a8cb9a654d1e44bfce12155e20a0c3ef`.
Exact deployment pin:
`ghcr.io/hisqu/rs-dmw-fork@sha256:fddf86a9754805c1f2c886652a1f26998b813d1354891cb3a368ec8ac1ae2210`.

[Build 39610864684](https://github.com/HisQu/RS-DMW-fork/actions/runs/39610864684)
succeeded on 2026-10-21: five Java tests, zero failures/errors, production WAR, Docker
build and GHCR push. Its `image-pin` artifact records the digest; `regression-results`
contains the JUnit XML. Anonymous GHCR access returns 401. Arrange authenticated package
read access before deployment; the current `gh` login lacks `read:packages`.

`.github/workflows/dmw-image.yml` runs on pushes to `dmw/4.1.0` and manual dispatch.
It uses Java 11 and Node 20, runs the focused Java tests, runs upstream's Gradle `war`
task, copies the WAR, default Shiro config and migrations into the upstream Docker
context, and builds its unchanged `dist/docker/platform/Dockerfile`. The WAR includes
the upstream licence files. The workflow publishes only to GHCR with `packages: write`
and records the digest in its summary and `image-pin` artifact. No registry credential
is added to the repository.

Upstream's unused Gretty development bundle resolves a retired Blazegraph 2016 snapshot,
which fails before any WAR compilation. Build-only commit `979b7976e` excludes its
farm/product setup and bundle task wiring in the ephemeral runner workspace. `0b34eaf2a`
selects root `:test` and `:war`, avoiding the equally obsolete Blazegraph vocabulary
subproject. It retains the upstream production dependencies and WAR tasks;
no `build.gradle` change is committed.

Rebuild with `gh workflow run dmw-image.yml --repo HisQu/RS-DMW-fork --ref dmw/4.1.0`,
or push the next reviewed fix to that branch. Record the new run's commit and digest;
the digest, rather than the mutable SHA tag, is the deployment pin.

## Handoff to lane R

This lane did not edit `compose.researchspace.yml` or `tools/researchspace-config`.
Lane R owns deployment and verification with the complete companion stack.

- Replace the ResearchSpace image with the exact digest above after registry login.
- Remove the three filter class overrides from generated `shiro-sso-params.ini`.
  Remove the literal discovery URI, client ID and client secret overrides after passing
  `RS_SSO_OIDC_DISCOVERY_URI`, `RS_SSO_CLIENT_ID` and `RS_SSO_CLIENT_SECRET` into the
  ResearchSpace container. Supply the credential through the deployment secret mechanism.
  Remove the two `pac4jToShiroBridge` overrides too: the fourth fix ships them.
  Retain Hydra's `roleJsonPaths.value = \$.ext.roles` if that claim path is not supplied
  through the environment. The role definition and empty `[users]` remain necessary.
- Alternatively pass `RS_SSO_OIDC_ROLE_JSON_PATHS` as `\$.ext.roles`; Shiro needs the
  escaped dollar sign in a JSON path. Then that literal role-path override can go too.
- Change `stack/default.ttl` to repository type
  `researchspace:SPARQLBearerTokenAuthRepository`, query and update endpoint
  `http://qlever:7001/`, `mph:writable true`, and `mph:authenticationToken` supplied
  by deployment. Then remove the `qlever-token-proxy` service, its dependency and
  `stack/nginx.conf`. Keep the QLever gateway and its text-index rebuild logic.
- Keep all search/template rewrites and generated DMW pages/forms. They solve different
  problems. `prepare.py` currently accepts only `researchspace/platform-ci@sha256:...`;
  lane R must allow this fork's pinned image before switching compose. Its 22 resource
  hash checks still need to pass against the newly built WAR.

No end-to-end Hydra login, QLever startup or ResearchSpace editing claim follows from
the focused regressions. Lane R must repeat those acceptance checks on the new pin.
No local containers or build processes were started. The fork checkout and small CI
artifacts remain under `../.local/h35` for follow-up; no disposable build output remains.
