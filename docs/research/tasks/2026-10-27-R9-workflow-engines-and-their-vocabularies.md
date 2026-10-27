# R9: How workflow tools model steps, data, people and versions, and which vocabularies they publish

Status: handed to Johannes to run, 2026-10-27. Follows R7 and R8 (process vocabularies, adoption), which
covered the semantic-web vocabularies well but not the workflow tools themselves.

```text
Research task: How do widely used workflow and pipeline tools model workflows, steps, typed inputs and outputs, human tasks, review and versioning, and which of them publish or map to a machine-readable vocabulary or ontology?

Background (neutral): Many tools run multi-step workflows: scientific workflow systems, data pipelines, business process engines, automation tools and agent frameworks. Each has an internal model of workflows, steps, data passed between steps, people in the loop and versions, and some publish that model as a schema, vocabulary or ontology, or map their run records to provenance standards. A project designing its own process vocabulary wants to know what these tools share, where they differ, and what it could reuse or align with.

Questions:
1. For each tool or standard in scope, what is its model of: workflow, step or task (and kinds of step), sub-workflow, inputs and outputs (typing, cardinality or "many" values, optional values, defaults), and the data passed between steps? Quote the official terms.
2. How does each model people in the loop: human tasks, approvals and reviews, assignments, waiting for input, and who may do what?
3. How does each version workflows and steps, pin the versions a run used, and record a run (provenance, run records, logs)? Which map their run records to PROV-O, ProvONE, wfprov, CWLProv, Workflow Run Crate or similar?
4. Which publish their model as a machine-readable schema, vocabulary or ontology (JSON Schema, RDF/OWL, SHACL, schema.org or Bioschemas profiles, EDAM annotations), and under what persistent identifiers and licences?
5. Which terms recur across tools with the same meaning, and which recurring terms mean different things in different tools (for example "task", "job", "activity", "step", "run", "artifact")?
6. How do newer AI-agent workflow frameworks model agent steps, tool calls, human approval and memory, and do any publish a vocabulary?
7. What evidence exists on which models domain experts (not software engineers) find easiest to understand?

Scope: scientific workflow systems (Galaxy, CWL, Nextflow, Snakemake, WDL, KNIME, Taverna, Pegasus); workflow packaging and description (RO-Crate with Workflow RO-Crate and Workflow Run Crate, Bioschemas ComputationalWorkflow, WorkflowHub, EDAM); data and orchestration pipelines (Apache Airflow, Prefect, Dagster, Argo Workflows, GitHub Actions); business process and automation (BPMN 2.0, Camunda, Temporal, n8n); AI-agent frameworks (LangGraph, CrewAI, AutoGen, the Model Context Protocol and Agent Client Protocol where relevant). Add others of comparable weight.

Method and output:
- Write the whole report in English.
- Use primary sources (official documentation, specifications, repositories, peer-reviewed papers). Mark secondary sources as such.
- For every source give: authors or organisation, title, venue or site, date, DOI or URL, access date. Number sources [S1]/[P1], ….
- Attach a source number to every factual claim and say what kind of evidence it is.
- Report contradicting evidence, null results and unknowns explicitly. Do not fill gaps with assumptions.
- Deliver: a comparison table (tool × workflow, step kinds, typed ports and cardinality, human tasks and review, versioning and pinning, run provenance, published vocabulary and identifiers, licence), a table of recurring terms and their meanings across tools, a short narrative per question, open problems, and the full bibliography, also as BibTeX.
```
