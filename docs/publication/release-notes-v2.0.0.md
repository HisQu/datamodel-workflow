# DMW 2.0.0 (draft release notes)

The text of the GitHub release that Zenodo archives (PB-5). Draft: the commit, the date and
the DOIs are filled in at the release.

DMW (Datamodel Workflow) treats the process behind LLM-assisted knowledge engineering as data.
A team's workflows of people, LLM agents and tools are versioned, reviewed and queryable like
the data models they produce. 2.0.0 is the first release of the redesigned platform (v1's last
release was 1.1.4).

## What is in it

- **The DMW process ontology 2.0.0** (`https://w3id.org/hisqu/dmw/process`, prefix `dmwp`,
  CC BY 4.0): workflows, placed steps and reusable step definitions; the exact prompt, skill and
  tool versions a version pins; typed inputs and outputs; change sets, checks and releases. It
  builds on PROV-O and P-Plan and has a core module and a platform module. Every term has a
  label, a definition and an example in English and German.
- **The DMW terms 1.1.0** (`https://w3id.org/hisqu/dmw/terms`, prefix `dmwt`): the terms of
  the provenance and release graphs DMW writes.
- **The platform** (MIT): a server (Python, FastAPI, MongoDB), a web app (React, TypeScript)
  and a connector that runs agent turns on the user's own PC with the user's own logins.
  Every change to a data model or a process is a change set with a recorded review; a merge is
  refused when approvals are missing, the model becomes inconsistent or the change adds shape
  violations.
  Extraction results carry provenance from recorded facts as named graphs.
- **The DMW library**: workflows, step definitions, tools and skills for bottom-up modelling,
  described in the ontology and pinned by projects.
- **A fictional demonstration project**, so the platform can be tried without real data.

## Getting started

See the README's "Try it out": Docker Compose, a few minutes on a fresh PC, no GPU.

## Licences

Code: MIT (`LICENSE`). The process ontology, DMW's own seed data and the documentation:
CC BY 4.0 (`LICENSE-CC-BY-4.0.txt`). Components carry their own licences.

## Cite

See `CITATION.cff`. Software DOI: `<minted by Zenodo>`. Ontology release DOI: `<if reserved>`.
