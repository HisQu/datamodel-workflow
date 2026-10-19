# R2 · Learning reusable procedural knowledge from agent and team experience: methods, evaluation, governance

Status: handed to Johannes to run (2026-10-20). Results go to `docs/research/` with their sources added to `papers.toml`.

```text
Research task: What does the research literature show about language-model systems that derive reusable procedural knowledge (skills, workflows, instructions, prompts) from past interactions? How is such learning evaluated and governed, particularly in collaborative and scientific settings?

Background (neutral): Some systems turn records of past work into reusable instructions or programs that later runs can use. They may use human feedback, model self-reflection or optimisation against a metric. The aim is to map the methods, their evaluation designs and their known limitations as of late 2026, without presupposing that the approach works.

Questions:
1. Method families: Which families of methods exist? Examples are skill or code libraries learned through exploration, insight extraction from trajectories, workflow induction, prompt and program optimisation against metrics, textual-gradient methods, reflective prompt evolution, and memory systems. For each, name the representative works with full citations.
2. Evaluation designs: How do these works evaluate improvement? Cover data splits (training, validation, held-out test), repeated runs and variance reporting, baselines and ablations, transfer to new tasks or models, and whether the scorer is independent of the generating model. Which designs are considered methodologically sound, and which are criticised?
3. Failure modes: What failure modes are reported? Examples are overfitting to development data, judge bias in LLM-as-judge setups, self-feedback drift, negative transfer and environment drift. Include benchmark studies that compare methods, such as skill-learning benchmarks.
4. Model-version sensitivity: What evidence exists on how well instructions or prompts carry over between model versions or families? How do newer models change the usefulness of instructions written for older ones?
5. Human-in-the-loop governance: How do human review, approval and provenance work when learned procedures are adopted? Consider collaborative knowledge engineering and ontology engineering, research software, and scientific workflow systems with provenance standards (e.g. PROV-O, RO-Crate, Workflow Run RO-Crate).
6. Privacy and consent: What requirements apply when records of people's work are used to derive reusable knowledge, in research and in EU/GDPR contexts?
7. Reporting standards: How should claims that "the system improved its own process" be reported in a scientific paper? Look for published guidance or reporting checklists for LLM-based evaluation.

Method and output:
- Write the whole report in English.
- Prefer peer-reviewed papers (venues such as NeurIPS, ICML, ICLR, ACL, EMNLP, AAAI, ISWC, ESWC, K-CAP, EKAW). Include preprints, but label them as preprints.
- For every source give: authors, title, venue, year, DOI or arXiv ID, URL and access date. Number sources [P1], [P2], …
- Attach a source number to every factual claim, and say whether the claim is the paper's own measured result, its interpretation, or your inference.
- Report contradicting findings and null results explicitly. Do not assume a direction of effect.
- Deliver: a structured review by question, a table of methods (mechanism, evaluation design, data split, variance reported yes/no, independent scorer yes/no, reported limitations), a list of methodological recommendations with the source behind each, and the full bibliography, also as BibTeX.
```
