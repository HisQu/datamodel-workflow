# Extracted data and data releases

Extraction process schemas turn documents into data that fits the data model. A document shows
what was added to it on its text: annotations as labelled marks, and beside each part the
statements accepted on it. A term on the **Data model** shows its uses **In the data**, each
result with its state.

## Accept extracted data {#accept}

Confirmed results wait as proposals. Accepting them is a step in a Run, like a review: it
waits under **Waiting for you** for a curator. **Open its review** opens it from wherever the
result shows.

Each statement shows the exact span of text it rests on. In the step, a curator accepts the
result into the knowledge data or rejects it with a reason.

## Provenance {#provenance}

A result's **Provenance** says where it came from: the step and its version, the Run entry,
the LLM, and who reviewed and decided it. DMW records this when it happens; the agent never writes
it.

## Publish and download {#export}

**New data release…** on the Data model page freezes accepted results in three steps:

1. **What:** the accepted results, and the content version whose data model the data release is checked against.
2. **Where:** whether it is also published to ResearchSpace, where the project allows it.
3. **Metadata:** a title, a licence (an SPDX identifier such as CC-BY-4.0) and a description.
   The first data release starts the series; later ones take them from the last data release.

Review the selection and metadata before creating the data release. In ResearchSpace, the
data release appears in the project’s graphs and pages, with search.

DMW checks and freezes the data release. Every data release can be downloaded with each statement's
provenance, as N-Quads or TriG, the same bytes every time. Where ResearchSpace is set up,
**Open in ResearchSpace** opens the published data there in a new tab.
