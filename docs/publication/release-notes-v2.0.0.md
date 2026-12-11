# DMW 2.0.0

DMW (Datamodel Workflow) treats the process behind LLM-assisted knowledge engineering as data.
A team's workflows of people, LLM agents and tools are versioned, reviewed and queryable like
the data models they produce. 2.0.0 is the first public release of the redesigned platform (v1's
last release was 1.1.4).

## What is in it

- **The DMW process ontology 2.0.0** (`https://w3id.org/hisqu/dmw/process`, prefix `dmwp`,
  CC BY 4.0): 237 terms (93 classes, 61 object properties, 18 datatype properties, 5 annotation
  properties, 60 named individuals; 3,287 triples) split into a 136-term reusable core module
  and a 101-term platform module. It models workflows, placed steps and reusable step
  definitions; the exact prompt, skill and tool versions each step pins; typed inputs and
  outputs; change sets, review decisions (`Approval`, `Merge`, `Acceptance`, `coversVersion`),
  check reports and releases. It imports PROV-O and P-Plan, includes 54 alignment axioms across
  14 vocabularies, and carries English and German labels, definitions and usage examples on
  every term. Shipped with 29 ontology-development SHACL shapes, 58 process SHACL shapes and
  33 SPARQL competency questions (24 design + 9 process).
- **The DMW terms vocabulary 1.1.0** (`https://w3id.org/hisqu/dmw/terms`, prefix `dmwt`,
  CC BY 4.0): 39 terms (460 triples) for the run, merge and release provenance graphs DMW emits.
- **The platform** (MIT): a server (Python, FastAPI, MongoDB), a web app (React, TypeScript)
  and a connector that runs agent turns on the user's own PC with the user's own logins.
  Every change to a data model or a process is a change set with a recorded review; a merge is
  refused when approvals are missing, the model becomes inconsistent or the change adds shape
  violations. Extraction results carry provenance derived deterministically from recorded facts
  as named graphs.
- **The DMW library** (CC BY 4.0): 27 workflows, 62 step definitions, 9 prompts, 15 tools and
  9 skills for bottom-up modelling and extraction, described in the ontology and pinned by projects.
- **Worked reuse & audit kits** (`docs/evaluation/reuse-example/` and
  `docs/evaluation/statement-audit/`): standalone Python/SPARQL evaluation scripts for reusing
  the process ontology without DMW (fictional Harbour Lab pipeline and third-party DeepHealth
  Workflow Run RO-Crate) and auditing accepted statements.
- **A fictional demonstration project** (Valdoria register, CC BY 4.0), so the platform can be
  tried locally without private research data.

## Getting started

See the README's "Try it out": Docker Compose, a few minutes on a fresh PC, no GPU. For
ontology-only reuse without Docker or MongoDB, see `docs/evaluation/reuse-example/README.md`.

## Licences

Code: MIT (`LICENSE`). The process ontology, DMW's own seed data and the documentation:
CC BY 4.0 (`LICENSE-CC-BY-4.0.txt`). Components carry their own licences.

## Cite

See `CITATION.cff`. Software DOI: `<minted by Zenodo at tag v2.0.0>`. Ontology release DOI: `<minted by Zenodo on upload of dmw-ontology-2.0.0.zip>`.
