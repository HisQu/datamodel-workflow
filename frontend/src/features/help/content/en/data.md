# Extracted data and data releases

Extraction process schemas turn documents into information that fits the data model. A document
shows on its text what was added: annotations as marked passages and, beside each
section, the statements accepted on it. A term in the **Data model** shows its
uses **In the data**, each result with its state.

## Accept extracted data {#accept}

Changes to the data model, the corpus or process schemas that are worked out in a Run
are only merged into the project after a curator
has confirmed the change.

Confirmed results wait as proposals. Accepting them is a step in a Run,
like a review: it waits under **Waiting for you** for a curator.

**Open its review** opens it wherever the result appears. Each statement shows the exact
passage of text it rests on. In the step, a curator chooses **Accept into the knowledge data** or **Reject**, with a reason.

## Provenance {#provenance}

A result's **Provenance** says where it comes from: the step and its version, the
Run entry, the LLM, and who looked through it in review and decided on it.

## Publish and download {#export}

**New data release…** on the Data model page freezes accepted results in three
steps:

1. **What:** the accepted results, and the content version whose data model they are
   checked against.
2. **Where:** whether they are also published in ResearchSpace, where the project allows it.
3. **Metadata:** a title, a licence (an SPDX identifier such as CC-BY-4.0) and a
   description. The first data release starts the series; later ones carry on the
   details of the last one.

Check the selection and metadata before creating the data release. In ResearchSpace
it appears in the project's graphs and pages, with search.

DMW checks the data release and freezes it. Every data release can be downloaded with the
provenance of each statement, as N-Quads or TriG, the same bytes every time. Where
ResearchSpace is set up, **Open in ResearchSpace** opens the published data
there in a new tab.
