# Extracted data and releases

Extraction Workflows turn documents into data that fits the data model. **Data model →
Instances** lists the results by state.

## Accept extracted data {#accept}

Confirmed results wait as proposals. Accepting them is a step in a Thread, like a review: it
waits under **Waiting for you** for a curator.

Open a result. Each statement shows the exact span of text it rests on. A curator accepts it
into the knowledge data or rejects it.

## Provenance {#provenance}

Pick a statement to see where it came from: the source segment, the step and its version, the
Thread entry, and who reviewed it. DMW records this when it happens; the agent never writes
it.

## Release and export {#export}

**Release…** on the Data model page freezes accepted results in three steps:

1. **What:** the accepted results, and the data model version the release is checked against.
2. **Where:** whether it is also published to ResearchSpace, where the project allows it.
3. **Metadata:** a title, a licence (an SPDX identifier such as CC-BY-4.0) and a description.
   The first release starts the series; later ones take them from the last release.

DMW checks and freezes the release. Every release can be downloaded with each statement's
provenance, as N-Quads or TriG, the same bytes every time. Where ResearchSpace is set up,
**Open in ResearchSpace** opens the published data there in a new tab.
