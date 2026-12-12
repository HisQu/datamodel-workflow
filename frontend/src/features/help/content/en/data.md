# Extracted data and data releases

Extraction process schemas turn documents into information that fits the data model. A document
shows on its text what was added: annotations as marked passages and, beside each
section, the statements accepted on it. A term in the **Data model** shows its
uses **In the data**, each result with its state.

## Accept extracted data {#accept}

Merging a change to the data model, corpus or process schema updates the project.
The results of an extraction remain proposals until a curator accepts them.
Look for the acceptance step under **Waiting for you**.

Choose **Open its review** to compare the statements with their marked passages.
In the step, choose **Accept into the knowledge data** or **Reject** and give a reason.

## Provenance {#provenance}

Open **Provenance** on a result to follow the link to its Run. If the extraction
instructions changed, check **Prompt** and **Versions read**. Two Runs of the
same process schema can use different versions of a project's corpus description.
Open the version shown to check the wording used at the time.

Compare **Requested LLM** with **Reported LLM**. If the connector supplied no
LLM name, the request alone cannot tell you which LLM ran. Acceptance applies
to the whole result. Check the passage before relying on an individual statement.

## Publish and download {#export}

**New data release…** on the Data model page starts the Run "Release the knowledge data". Its
steps come in this order:

1. **What:** the content version whose data model the data release is checked against, and
   the accepted results. Only the content versions that changed the data model, its ontology
   modules or shapes, are offered. Each result shows its document, its size, who made it and who accepted it.
2. **Describe:** a title, a licence (an SPDX identifier such as CC-BY-4.0) and a
   description. The first data release starts the series; later ones carry on the
   details of the last one.
3. **Where:** whether it is also published in ResearchSpace, where the project allows it.
4. **Review:** a person who may make data releases checks the whole request and confirms it.

A data release holds the statements of the chosen results with their provenance, the data
model's modules at that content version, and the full text of every document the results come from.
Release only texts that may be published. In ResearchSpace it appears in the project's graphs
and pages, with search.

Releasing needs "Make and publish data releases" in the project. Whoever lacks it is told so
before the Run starts; the project's Access page shows who has it and who can give it.

DMW checks the data release and freezes it. Every data release can be downloaded with the
provenance of each statement, as N-Quads or TriG, the same bytes every time. Where
ResearchSpace is set up, **Open in ResearchSpace** opens the published data
there in a new tab.
