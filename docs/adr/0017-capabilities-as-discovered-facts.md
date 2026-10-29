# ADR-0017: Model capabilities are discovered facts with sources; overrides are versioned data

- Status: accepted 2026-10-20, with a condition (see [Acceptance](#acceptance-2026-10-20))
- Superseded in part 2026-10-29 by FR-CONN-6 as amended (J-04, [his words](../sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening), `:1424`;
  D17): an unknown capability warns and runs; only a known shortfall blocks. The Decision's
  "unknown counts as missing until someone asserts it" stays as history; the rule now lives in
  [capabilities.md CAP-3](../components/capabilities.md#cap-3--resolution-and-matching-happen-in-one-place-on-the-server).
- Date: 2026-10-20
- Deciders: Johannes
- Requirements: FR-CONN-6, NFR-12, NFR-13, NFR-14; Q-25, Q-45 (superseded 2026-10-20).
  Detail: [capabilities.md](../components/capabilities.md).

## Context

The M3 build matches steps against a shipped `model-capabilities.toml`. Johannes:
"Hardcoding anything on such an app is rediculously stupid when we have such a fast pace of
things at the frontier changing. Our app needs to scale with the providers for the next 5
years". GTA tagged every capability with its source (live, static, unknown); T3 Code takes
model lists from providers that report them and keeps health checks free of sessions.
Stored step requirements and recorded matches depend on the capability vocabulary, so its
shape is hard to change.

## Options

1. **A shipped manifest,** updated with releases (as built).
2. **A remote manifest** fetched from a maintained source (T3 Code's approach for Claude).
3. **Facts with sources:** what agents and provider APIs report, what explicit probes and
   real runs show, and what people assert as host or project overrides; an open, configured
   vocabulary of capability keys.

## Decision

Option 3. The connector discovers by API shape, never by provider name. The server resolves
each key in the order project override, host override, reported, probed, observed, and
keeps the source; unknown counts as missing until someone asserts it. Steps state
requirements as a list over the vocabulary. Project overrides are `capability_overrides`
items, reviewed like any item.

## Consequences

- A new provider with a known API shape needs configuration only; a new shape needs one
  small discovery adapter; a new capability needs a vocabulary entry, no code.
- Every match shows where its facts came from, and a Thread records the overrides it used.
- Without reports or overrides, a new model is unusable for steps with requirements until
  probed or asserted. This is deliberate: unknown is not suitable.
- The shipped manifest file is removed.

## Acceptance (2026-10-20)

Accepted by Johannes
([verbatim](../sources/johannes-intent-2026-10-20.md#on-reusing-working-components-probing-and-adr-0017-same-day-verbatim)),
on this condition: "we need to ofc be mindful and cache things that won't change over
time, and not rediscover the same capabilities over and over". Built for MVP 2 as
described in [capabilities.md, As built](../components/capabilities.md#as-built). Probing
is automatic, cached and saved, with no manual button (Q-93). Discovery for API-key routes
moves into the GTA component (ADR-0020).
