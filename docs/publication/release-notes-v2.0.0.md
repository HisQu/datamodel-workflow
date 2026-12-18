# DMW 2.0.0

Datamodel Workflow (DMW) supports the development of domain ontologies and their
use in extracting statements from source documents. Researchers can revise the
instructions, examples, tools and review steps that guide this work. The platform
records which versions a run used and when a curator adopted a revision or accepted
a result.

## Try the software

- [Start a local instance](https://github.com/HisQu/datamodel-workflow#try-it-out)
  with Docker Compose and explore the fictional Valdoria project. The software
  includes the server, web application and connector. See the installation instructions
  for the accounts and connector needed for LLM-assisted work.
- Inspect the versioned [workflow library](../../server/seed/library/) and its step
  definitions, prompts, tools and skills.
- Explore the [reuse example](../evaluation/reuse-example/) without installing DMW.
  The [statement audit kit](../evaluation/statement-audit/) includes SPARQL queries
  and recorded answers for three test extractions. A script recorded acceptance on
  a test installation. These records are separate from the production case study.

## Use the published vocabularies

The [DMW process ontology 2.0.0](https://w3id.org/hisqu/dmw/process/2.0.0) describes
workflows, step definitions, versioned items and review decisions. The
[DMW terms vocabulary 1.1.0](https://w3id.org/hisqu/dmw/terms/1.1.0) supplies terms
for the provenance graphs. The software tree includes a later development copy of
the process ontology. Use the versioned links above for the published releases.

## Licence and citation

The code is under [MIT](../../LICENSE). The DMW vocabularies, workflow library,
fictional project and documentation are under [CC BY 4.0](../../LICENSE-CC-BY-4.0.txt).
Repertorium Germanicum texts are included with permission of the German Historical
Institute in Rome and retain their own terms. Third-party components retain their licences.

Cite [the software](../../CITATION.cff) and the specific vocabulary releases used.
