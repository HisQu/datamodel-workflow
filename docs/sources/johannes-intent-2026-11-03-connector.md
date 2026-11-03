# Johannes's statements on 2026-11-03: the connector stays agnostic of tools

**Source ID:** SRC-JOHANNES-2026-11-03-CONNECTOR. **Date:** 2026-11-03.
**Context:** the orchestrator's morning summary named three blockers to deploying batch 72. The first: the new
library tools (`rank-examples.py`, `expand-abbreviations.mjs`) use tool SDK functions added the night before
(`scope_of`, `derivedData`) that the published connector 0.1.5 lacks, because the SDK ships inside the connector.
Johannes wrote from his phone in the orchestrator's thread (DMW Opus). Times are Berlin time.
**Status:** Johannes's own words, recorded verbatim. Not edited, not interpreted.

## The connector needs to be agnostic of tooling (3 Nov, 09:02)

Quoting the orchestrator's line "The new tools need a newer connector than the one your users have. On the
published 0.1.5, "Select similar examples" fails before the agent starts. This one needs your decision; it's
below.":

> I don't get it, feels like wrong ownership. The connector needs to be agnostic for any tooling while mainly providing the llm support, the sandbox and so on should just work as if the model are running tools on your computer in the sandbox area

## Ship connector 0.1.6 now, build the change next (3 Nov, 09:03)

The orchestrator agreed it was an ownership problem: the tool SDK is bundled in the connector, and the connector
keeps a fixed list of content kinds. It proposed that the server send the tool, the SDK (versioned with the
server) and the inputs as opaque files, and the connector only provide the LLM routes, pairing and the sandbox.
It offered "A (recommended): deploy batch 72 around midday with connector 0.1.6 offered as it is, and build the
change as the next package" or "B: build the change first, then release one connector and deploy", and asked
"Which way?":

> Yes publish newest connector if necessary and
> Elaborate the other open points
