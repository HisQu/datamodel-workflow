# The modelling Workflow: Johannes's combined intent

**What this is.** Everything Johannes has said about DMW's knowledge-work Workflows, combined into one spec. It
covers how v1's workflow becomes v2, what to keep, cut, upgrade and add, and where. The actual Workflow is rebuilt
from it, together with him and through DMW itself ("We might need to do that together actually through the DMW so we
can test its capabilities", chat 2026-11-02 17:40 UTC).

**Sources.** His recorded words in `docs/sources/johannes-intent-*.md` and `docs/open-questions.md`. His own chat
messages in the DMW orchestrator thread and its forks, 18 Oct to 2 Nov 2026: 1,366 messages after relays and agent
reports were dropped, swept on 2 Nov. Recorded words are anchored `path:line`; chat words only as `chat <UTC time>`.

**How to read it.**
- Each item `WI-n.m` names one intent in a plain sentence, then gives his words, verbatim, typos included.
- Where he later changed his mind, the item says so, and the latest word wins.
- Section 14 holds the tensions and open points; section 15 points to the approved requirements.
- Nothing here is a design. The design proposal is built from this spec and checked against it.

Collected by DMW Grilling (the frontend companion), 2 Nov 2026.

## Contents

1. Purpose, and parity with v1
2. Workflows, Runs and steps: the model underneath
3. Modularity: one skeleton, sub-Workflows, no copies
4. Input preparation: segments, abbreviations, embeddings
5. Few-shot examples
6. Annotation
7. Modelling (the build-out)
8. Competency questions and checks
9. Extraction (the ABox) and the regest view
10. People in the Workflow: review, edit, merge
11. Prompts, inputs and context
12. Running a Workflow
13. Processes as data, and DMW building itself
14. Tensions and open points
15. Approved requirements

## 1 · Purpose, and parity with v1

**WI-1.1 · The process is the goal.** DMW creates the data model and runs the mass extraction, scalable and FAIR, so
research questions can be answered that couldn't be before.
> "Two things the DMW should do well: 1. Create the data model, 2. Run the mass extraction, but this all should be scalable and FAIR first and foremost … the process is the goal really, so that any extension is possible." — `docs/sources/johannes-intent-2026-10-19.md:21`
> "The overall workflow building is as much a result as the datamodellign itself." — `docs/sources/johannes-intent-2026-10-19.md:51`

**WI-1.2 · Bottom-up, with experts, on any similar corpus.** Experts work up from the data; competency questions come
out of that work, not top-down. The RG is one case study.
> "coming from a bottom-up approach -> giving other means than defining top-down CQs, but instead extracting them while working with the actual data itself and shaping the intent of the researchers over time into a consistent data model … the RG is a case study and exemplary." — `docs/sources/johannes-intent-2026-10-19.md:12`
> "Make sure it works agnostic to text data corpus, the geschäftsbericht case is only one example" — `docs/sources/johannes-intent-2026-10-20.md:251`

**WI-1.3 · No corset.** Users must never be locked into one Workflow.
> "we don't overdo the corsett type of thing where the users are locked into exactly one workflow, that would be too strict and we would loose to standard LLM Chat Apps immediatly." — `docs/sources/johannes-intent-2026-10-19.md:200`

**WI-1.4 · v2's Workflow is v1's, rebuilt with better modularity.** v2 carries over v1's intent, not its code: the
same Workflow, upgraded, with what clutters it cut.
> "carry over the intent make sure though we get overall better modularity and organization rather than carrying over the code. That way we integrate in the new framework and show off its capabilities" — `docs/sources/johannes-intent-2026-10-20.md:301`
> "we can ofc also exceed/improve the v1 process where necessary, cut down steps that are convoluting it … The least i d expect is the two step process with annotations and modelling the ontology part to work in the end" — `docs/sources/johannes-intent-2026-10-20.md:313`
> "this was to be the buildout of an equivalent Workflow to the v1 mostly with upgrades and some cut of redundancies no?" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1896`
> "The gaps need to be tho from a perspective of our new design spec too! We wanted to strip some obsolete stuff" — chat 2026-10-27 17:52 UTC

**WI-1.5 · The MVP's acceptance.** The whole v1 workflow modelled as processes, plus the SHACL and consistency layers,
with the processes themselves as data that can be talked about and changed.
> "modelling the whole dev workflow from the old v1 + the shacl and consistency layers would be a minimum acceptance criteria and being able to talk with your llm about it and make it itself data to be changeable would be kinda the acceptance criteria for the mvp" — `docs/sources/johannes-intent-2026-10-20.md:24`

**WI-1.6 · The output is a full ontology.**
> "the DMWs output needs to be a full fledged ontology after all, that was the target" — `docs/sources/johannes-intent-2026-10-20.md:522`

**WI-1.7 · v1 branches count as evidence.** The ideas in the datamodel-workflow branches are considered, not lost.
> "there is also good branches created on the current datamodel workflow repo we always should conider the updates to and their intent so that we don'T loose their plot" — chat 2026-10-19 16:25 UTC

**WI-1.8 · What stays behind.** Old accounts, threads and annotations are not carried over. INCEpTION is dropped.
> "Just the useraccounts, the threads and annotations and so on stay in the old datamodel workflow, we will not carry them over" — `docs/sources/johannes-intent-2026-10-26.md:1384`
> "we already agreed on scrapping adding Inception it was super inefficient and had a huge RAM profile" — chat 2026-10-27 17:32 UTC

**WI-1.9 · Few Workflows, well made.**
> "Feel free to give proposals for how to g et better workflows, but don'T spam workflows, we want to have a simple but effective structure here" — `docs/sources/johannes-intent-2026-10-26.md:1891`

## 2 · Workflows, Runs and steps: the model underneath

**WI-2.1 · A Workflow is a schema, a Run is its instance.** In German the Run is a "Durchlauf".
> "the workflows are schemas, the threads are instantiations of that schema" — `docs/sources/johannes-intent-2026-10-26.md:161`
> "a thread is still a workflow run. It is then though derived from other workflows if you swap and change steps in the middle." — `docs/sources/johannes-intent-2026-10-26.md:1905`
> "i like Durchlauf in german more" — `docs/sources/johannes-intent-2026-10-26.md:1935`

**WI-2.2 · Every step has typed inputs and outputs.** Each says what it requires, what its defaults are, and what
datatype it gives. Whether a Workflow fits depends on its first step's inputs.
> "Each step of a workflow would in my opinion have input and outputs clarified, what is required, what might be default if not set, and what is the datatypes for an output." — `docs/sources/johannes-intent-2026-10-27-frontend.md:239`
> "Workflows are only viable if their inputs fit the datatypes that we already have defined for the inputs" — same

**WI-2.3 · The types live in DMW's own ontology.** New datatypes can be defined, with cardinality. Workflows and steps
are data too. Industry vocabularies come first.
> "we can define new datatypes and anything that is a product can be a type or anything that can be an input can be a type and types can be singles or multiples of cardinality, i would like this encoded in the DMWs own ontology and vocabulary / Workflows or steps are also types of items they are data too" — `docs/sources/johannes-intent-2026-10-26.md:623`
> "we still need to use terms that are industry and ontological standards and align along that rather than making things up from scratch" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1245`
> "the thread view where it has input fields generated in it for a step relies on the ontology itself right." — `docs/sources/johannes-intent-2026-10-27-frontend.md:1238`

**WI-2.4 · Three step kinds, decided by their inputs and by LLM use.**
- A step with an open input that a person must fill is a person step.
- A step whose inputs all come from defaults, earlier steps or external data runs automatically.
- A step that uses an LLM is agentic, with its system prompt and settings configurable.
> "any step that takes an open Input, one that needs to be human defined, is a human step. Every Step that has all inputscovered, either by defaults … or by piped outputs from previous steps or external data, that is a tool step. / And then you can split the steps in agentic ones having LLMs as part of it and non agentic ones" — `docs/sources/johannes-intent-2026-10-26.md:1859`
> "i would expect tool steps, agent steps, and person steps / -> and better would be if they were also distinct slightly in color" — `docs/sources/johannes-intent-2026-10-27-frontend.md:685`

**WI-2.5 · One generic step, shaped by its prompt and selectors.** v1's NER and OPA nodes were the same underlying
step, shaped by the prompt and by values such as `{tags}` inserted through selectors.
> "the process of the NER and OPA nodes are both built on the same underlying process step that then gets shaped by the prompt and the tool calls in the prompt chosen by inserting, for example, {tags} via selectors, etc." — `docs/sources/johannes-intent-2026-10-19.md:24`

**WI-2.6 · Derived Workflows.** A Workflow can derive from a more general one, like a subclass. A changed Run can be
saved as a new, derived Workflow.
> "workflows can also be derived and subclasses kinda of other workflows that are more general" — chat 2026-10-28 17:22 UTC
> "in the end a thread could still be saved as a workflow, as it represents then a new workflow, that might combine or be derived of other workflows and steps." — `docs/sources/johannes-intent-2026-10-26.md:1905`

**WI-2.7 · A Workflow is "finished" when it runs without people.** Over time steps become tool steps, perhaps with
one last review. "Completed" is different: a Run whose steps were all done as their definitions ask.
> "Those that work well and are proven working without any human ivolvement i would count finished, so where all steps have been turned over time into tool steps and you run the whole thing with maybe one last review step at the end." — `docs/sources/johannes-intent-2026-10-26.md:1863`
> "with later progress in the data model development i would expect more and more inputs becoming fixed defaults, so that needs to be something the user can set." — `docs/sources/johannes-intent-2026-10-27-frontend.md:293`

## 3 · Modularity: one skeleton, sub-Workflows, no copies

**WI-3.1 · Annotation and modelling share one schema.** This was a requirement: it shows how modular sub-Workflows are
instantiated inside an overall Workflow.
> "The annotation step and the modellingstep were to be setup based on the same underlying schema, they worked fundamentally the same in v1. that was one of the requirements to see how modular subworkflows can be instatiated for an overall workflow, i would have hoped to see that here" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1902`

**WI-3.2 · Two Workflows that are partly the same: build-out and extraction.** The build-out models entries the expert
picks and suggests terms. Extraction batch-runs "the same kind of workflow" once the model is complete: no new terms,
ABox only. Storing one as derived from the other tests how derived Workflows are kept.
> "we have two workflows that we need to set up. which are partly the same, that is also a test of how we can efficiently store derived workflows overall … the first workflow and most prominent use case of the DMW is the build out of the Datamodel … And the second workflow is the step where the datamodel is complete and we strictly only extract terms and modeled data from petentenvitae by actually batch running the same kind of workflow that was run perviously for creating the model." — `docs/sources/johannes-intent-2026-10-21.md:96`
- Revises `docs/sources/johannes-intent-2026-10-20.md:98` ("just the split into the modelling mode and the extraction mode. The STRICT and SUGGEST are not far enough of a differentiator"). The split into two Workflows stands; STRICT and SUGGEST as modes are gone.

**WI-3.3 · Annotation-only is a reusable sub-Workflow of the full one.**
> "the annotation only workflow, does it still exist, in case someone wants to create anntoatiosn of the RG?" — chat 2026-11-02 14:24 UTC
> "Can we even make sure its a 'subworkflow' that can then be reused as part of the overall workflow, howing how to create nested steps and workflows work?" — `docs/sources/johannes-intent-2026-10-26.md:2384`

**WI-3.4 · Build on what exists. Reuse, don't copy.**
> "one thing we need to make sure is, that wehn building processes in the DMW itself, it euses and builds on stuff already there" — `docs/sources/johannes-intent-2026-10-20.md:317`
> "we need to make sure that does not mean redundant repeated work all over the palce but still modular reuseable functionality" — chat 2026-10-27 11:54 UTC

**WI-3.5 · Fold near-duplicates (accepted 30 Oct).**
- FW-1: the two extraction Workflows become one, with what to extract as its input.
- FW-2: "Check trigger coverage" becomes a check inside "Build the annotation guideline".
- FW-3: "Correct knowledge data" becomes the review loop at the end of extraction.
> "Yes!" — chat 2026-10-30 19:20 UTC (answering FW-1 to FW-3)

**WI-3.6 · The guideline is its own process.** It is built from the ontology and the label list, redoable, probably
without prompts. Looking things up in it is a skill.
> "the reference and condensation or request information from an artifact like the annotation guideline would be a skill, where the annotation guidline construction is its own process and documented and redoable probably even without prompts at all, kinda like it was done now from a label list and an ontology" — `docs/sources/johannes-intent-2026-10-20.md:14`
> "I would have hoped to see a step where the annotation guideline gets built out of the ontology and the label list" — `docs/sources/johannes-intent-2026-10-26.md:19`

## 4 · Input preparation: segments, abbreviations, embeddings

**WI-4.1 · The user decides the segmentation.** Corpus and documents are versioned, and references are version plus
ID. For the RG, head and subentries make up one petitioner's vita.
> "it can be hierachically split, like the RG for exampel has documents that are then split into head and subentries where its all one petentenvita … And we should let the user be the decider what kind of segmenting and referencing they need" — `docs/sources/johannes-intent-2026-10-19.md:218`

**WI-4.2 · Expanded abbreviations serve the embedding only.** The annotating LLM and the agents read the raw text. The
expansion is a tool step and an example of what a tool looks like.
> "in the v1 this was only done for the few shot example extraction, never for the actual annotation so i would like if we have that cleared because the expanded abbreviations were purely for helping the embedding model because they often had wrong grammar which could change meaning for interpretation" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1879`
> "the expanded abbreviations feed into annotate the entry when i would have expected them to feed into the findign of  the few shot examples" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1896`
> "the embedding script previously expanded abbreviations which would also be a process step we can mirror and have as an example of how a tool/process looks like" — `docs/sources/johannes-intent-2026-10-20.md:18`
- Revises `docs/sources/johannes-intent-2026-10-26.md:235`, where he accepted D29 ("bind the expanded text from 'Prepare the entry', as v1 did") on an agent's wrong claim about v1. v1's own code agrees with the later word: "Annotation workflows must use raw text, but embedding workflows may use abbreviation-resolved text" (`legacy/deps/Embedding/src/embedding/text_selection.py:10-11`).

**WI-4.3 · Reuse v1's embedding flow, and pre-embed the frozen corpus.**
> "I believe we should just use the embedding flow from before, we already have the embedding no need to redo it all, just make sure the transition is smooth" — `docs/sources/johannes-intent-2026-10-20.md:91`
> "The corpus is bascially mostly frozen so searching on that shoudl be cheap … we can precompute (or have precomputed) the whole vector database (faiss in our case)" — chat 2026-10-19 18:30 UTC
> "why do we not preembed the source store, i thought we agreed on that" — chat 2026-10-20 16:11 UTC

**WI-4.4 · Vector search as configurable process tooling, not hardcoded.**
> "i would probably have a more unified approach to have vector searches be something that can be coded up and the source reference be also flexibly choosebale from document to any combination of hierarchical subsets of documents" — `docs/sources/johannes-intent-2026-10-20.md:18`
> "its mainly how they get build that is interesting, where it needs to integrate with the new principles not hardcoded but built in from the process/workflow point of view" — chat 2026-10-20 06:39 UTC

## 5 · Few-shot examples

**WI-5.1 · Retrieved by embedding similarity, as in v1, as a tool step the user controls.** Never by keyword ranking.
> "Having the few shot example selection that we had in v1 also be a tool call where it also runs the vector embedding thing and we have control over it" — `docs/sources/johannes-intent-2026-10-20.md:18`
> "Few shot examples were never selected by keyword ranking as far as i know. Wasn't there an established process in the embeddign repo for this that we reused" — `docs/sources/johannes-intent-2026-10-21.md:92`

**WI-5.2 · The annotation step gets few-shot retrieval too, the same way the modelling step does** (WI-3.1).
> "Also where is the few shot example retrival for the annotation step." — `docs/sources/johannes-intent-2026-10-27-frontend.md:1902`

**WI-5.3 · Examples are versioned with the model.** A model change triggers a conflict check on them first. Older or
unrenewed examples are cut off, as in v1.
> "even the few shot examples if we have any might be also versioned with the ontology, cqs shapes and tbox togehter" — `docs/sources/johannes-intent-2026-10-19.md:222`
> "a conflict is something that does conflict with the datamodel first and foremost, that mostly applies for the fewshot examples" — `docs/sources/johannes-intent-2026-10-19.md:275`
> "also with the cut off deprecation way for older versions or not renewed examples like we had in v1" — `docs/sources/johannes-intent-2026-10-26.md:839`
> "Thats also the whole point for the pinned versions and updating to newer versions meaning either updating or dropping old examples" — chat 2026-10-20 10:08 UTC

**WI-5.4 · Starter examples, not a gold set.** They are audited with the historians and grow as the model grows.
Reviewed results become examples.
> "gold set is naive, it will always get more complicated the more the datamodel evolves … So we need to let OPUS have some stater examples set up i can then audit with the historians" — chat 2026-10-20 10:08 UTC

## 6 · Annotation

**WI-6.1 · Annotation is a core feature, run as a Workflow.**
> "annotations are a core feature however for any type of text corpus work so we should have the tooling build in to support those types of process steps!" — `docs/sources/johannes-intent-2026-10-19.md:259`

**WI-6.2 · Two kinds of annotation.** One shows what an entry contains. The other ties the source to the model, for
provenance, and comes with modelling and extraction. The second can't go without the modelling.
> "we ll have two types of annotations most likely, those to indicate whats in the regest and those thoroughly fone for provenence to actually map to the datamodel completely" — `docs/sources/johannes-intent-2026-10-20.md:40`
> "annotatiosn there were used two fold once for the annotation to imply what actually is contained and then once more for adding new classes and tying the data extraction that produces a full self contained Ontology snippet … there annotations were retrospective the tying to the soruce material through the Ontology. So that needs to be done right and is a different type of annotation but can' go without the actual modelling ,else we failed the whole workflow." — `docs/sources/johannes-intent-2026-10-26.md:214`

**WI-6.3 · Annotation sets are reviewed, versioned items, bound to the ontology version.** The label list moves with
the ontology.
> "As reviewed versioned items just like they were in v1 … But the version here should be bound to thenontology if they are created from labellist and ontology" — `docs/sources/johannes-intent-2026-10-20.md:40`
> "there needs to be ways to adjust it with the adjustment of the ontology itself" — `docs/sources/johannes-intent-2026-10-20.md:93`

**WI-6.4 · Robust annotation.** The LLM corrects itself, and annotated text must exist in the source.
> "we definitely need a robust setup where it does error out less, so we need to be able to let the llm correct … we definitely need to make sure that text actually exists that is annotated." — `docs/sources/johannes-intent-2026-10-20.md:95`

**WI-6.5 · v1's annotation view, with spans, on the document page.** Annotated entries can be found and filtered.
> "WTF what happened to our beautiful annotation view we had earlier in v1, why is that not used, with the spans and all" — `docs/sources/johannes-intent-2026-10-26.md:58`
> "Check how v1 did it for the Annotation view … we need some filtering for which data has which properties attached to it, so we can filter for only annotated regestas" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1450`
> "i start in the drawer and have no way of knowing how i navigate to already annoated / ontologized regests. v1 had this feature" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1374`

**WI-6.6 · Edit annotations as in v1, and give feedback to the same agent, keeping its cached context.**
> "how would i rerun the last step to get better annotations, or give the model feedback to fix things in my annotations and keep the cached context for it" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1540`

**WI-6.7 · The guideline is viewable beside the annotations,** without fragmenting the frontend.
> "that we cannotsee the annotation guideline anywhere, like have it linked and reviewable in a splitview of some sort" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1535`

**WI-6.8 · The seed holds no old recorded runs.**
> "Can we clear that out then, the seed should not have failed old runs in it" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1889`

## 7 · Modelling (the build-out)

**WI-7.1 · The build-out starts from entries the expert picks.** It finds what the model lacks, suggests terms and
consolidates the suggestions. Competency questions come from another Workflow.
> "say they picked a few regestas or petentenvitae or whatever and want to check what is missing for modelling them in the current data model, then they can use those as the starting point and model them with this workflow and suggest terms, and consolidate those suggestions, create CQs with another workflow and so on." — `docs/sources/johannes-intent-2026-10-21.md:96`

**WI-7.2 · The proposal is a self-contained ontology snippet: TBox plus the entry's ABox,** on top of the existing
model.
> "the LLM agent gives a proposal for modelling a certain document or documents to a self contained ontology snippet including TBox and extracted instances as ABox" — `docs/sources/johannes-intent-2026-10-26.md:1165`

**WI-7.3 · Build on Daniel's stack; the historians' taxonomy is reference only, through tools.** Projects extend in
their own namespaces.
> "we should strictly build on 0.5.0 and 0.7.7 version for now and work on top of that afterwards" — `docs/sources/johannes-intent-2026-10-21.md:250`
> "the **Historians' taxonomy** (v1 categories) are only a reference item for the RG workflows as a data that is frozen and can be accessed by the tools and skills … rather than overloading context with 150k tokens" — `docs/sources/johannes-intent-2026-10-21.md:61`
> "we self merge on top of it in our own namespace for that project right, we don'T just add to the same namespace" — chat 2026-10-27 18:17 UTC

**WI-7.4 · Haiu's job, done lighter and better: find the relevant ontology slice.** This is a library tool or skill,
with recall at least as good as Haiu's, plus a tool for nearby terms in the property graph. The modelling step is
"significantly better than what we had in v1".
> "Haiu was the component that with LightRag was used to retrieve context for the thread in the V1 based on a given Ontology and documents and annotations so that we get relevant classes and properties" — `docs/sources/johannes-intent-2026-10-26.md:800`
> "We need it to be at least sophisticated we canÄT got for a simple word search" — chat 2026-10-27 16:15 UTC
> "it would be beneficial to test the methodology or improve it so it becomes even better at recall than haiu … make it availalbe as a tool/skill in our library … We should also build a tool to get near by terms in the property graph … and create a modellign agent step that performs significantly better than what we had in v1." — `docs/sources/johannes-intent-2026-10-26.md:828`
> "the haiu replacement tool for the modelling step, was that tested and does that work and how is that represented in the workflow overview?" — chat 2026-10-29 11:17 UTC

**WI-7.5 · Modular ontologies.** One file per module, several namespaces, everything in one project. Design patterns
go in their own module or graph.
> "to make ontology modules rather than one monolith we need multiple ontology files being created and managed with multiple namespaces" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1051`
> "the multi module files and ontologies basically need to live in one project" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1261`
> "it might be useful to make them in their own namespace/own graph/own ontology module instead of adding them in the midst of the historians terms" — `docs/sources/johannes-intent-2026-10-26.md:1820`. Revised by `:1830`: "i thought patters all together go to one extra named graphor ontology not each their own?" (open, see 14.4)

**WI-7.6 · Reference vocabularies are for proposing new terms only,** and the step is not hardcoded.
> "Its only referenc for proposing new terms in cases where we actually propose new terms and if they are new we can ofc also make sure we don't fix some hardcoded behaviour that wasn't intended" — chat 2026-10-21 06:04 UTC
> "then do that and upgrade the workflow step that way ;)" — `docs/sources/johannes-intent-2026-10-20.md:486` (on reference vocabularies bound by role, candidates as a required input, mappings in the ontology, SHACL against the reference graph, the decision in review)

## 8 · Competency questions and checks

**WI-8.1 · Competency questions come from the users' intent, during modelling.** The modelling agent explains which
of its proposal's questions it answers. Unanswered ones stay open and are consolidated into the project's set.
> "The requirement was, that we model the CQs automatically from users intent … the CQs would be better added if they are unanswered with the modelling workflow to the LLM modelling process step … then needing to reason why that answers the CQ and if CQ isn'T answered by modelling suggestion alone it would leave it as open, and it just goes to the corpus for consolidation. And we could have a dataset of CQs that are always possible to consolidate and append to within the modelling process overall" — `docs/sources/johannes-intent-2026-10-26.md:1165`
> "we had ontology generation with Competency questions generated from the historians/experts intent and data that is being worked on in the threads. That was target" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1225`
> "Yes" — `docs/sources/johannes-intent-2026-10-26.md:2043` (the modelling step may add competency questions, shown as "not checked")

**WI-8.2 · Order: reasoning first, then SHACL, then the competency questions,** on the deductive closure of the
configured OWL profile.
> "i would also ask for running the reasoning first before shacl and CQs so its done on the OWL-DL 2 deductive hull (or what ever OWL dialect and complexity set was correctly configured for those toolings, where the user can configure it)" — chat 2026-10-27 23:42 UTC
> "i hope we do thevalidation pipeline in the end through reasoning and then shacl right?" — `docs/sources/johannes-intent-2026-10-26.md:938`

**WI-8.3 · Logical inconsistency blocks. SHACL is the main gate. A violation needs a revision** of the shapes or of
the modelling.
> "1. Yes block logical inconsistency" — `docs/sources/johannes-intent-2026-10-20.md:36`
> "the SHACL and RDF ruels are the semantic layer they keep us sane no? They are the main gate" — chat 2026-10-20 10:08 UTC
> "it needs to do a SHACL revision, either or a revision on the modelling itself, so that we can be sure it actually stays consistant" — chat 2026-10-29 13:47 UTC

**WI-8.4 · DMW ships the verification tooling** for reasoning, SHACL, and generating and validating competency
questions.
> "the DMW Should absolutely have the tooling for these verification steps … thats fundamental tooling for an ontology development tool, as well as the Competency Question generation and validation paths" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1219`

**WI-8.5 · Releases follow ODK and OBO practice.**
> "7. yes follow the ODK standards all the way" — chat 2026-10-28 21:56 UTC

## 9 · Extraction (the ABox) and the regest view

**WI-9.1 · Extraction batch-runs the same kind of Workflow,** with caching, several vitae at once, no new terms, ABox
only. ABox entries and the examples they become are stored and reviewable on their own.
> "we might be able to make efficient use of caching and have a bunch of vitae extracted together and modelled by multiple steps, no new suggested terms, and only the ABox extension … those abox entries and also then referenceable few shot examples actually get properly stored and reviewable on their own" — `docs/sources/johannes-intent-2026-10-21.md:96`

**WI-9.2 · Vet on a few Runs, then start the large Run with one call to an orchestrating agent.**
> "The Extraction runs will first be vetted on a view runs, and then we might actually use an agent orchestrator that the user can call with a single call to properly set up the overall runs … using jsut the right model for each job while compacting and condensing context wherever possible." — `docs/sources/johannes-intent-2026-10-19.md:51`

**WI-9.3 · Batching is configurable, and can be its own step,** splitting long vitae with the head appended.
> "for some it might even be best to split the vitae across middle or in three parts where each gets the head appended fo the extraction and some reference material of the runs before it, it could be its own workflow process step to assess that actuallyfor the batching." — `docs/sources/johannes-intent-2026-10-21.md:222`

**WI-9.4 · Extraction is not interpretation.** Stable IRIs per extracted entity, no entity matching for now.
> "The interpretative part should be split and is later on defined through rules and axioms and reasoning layers on top of the extracted data model … so stable iris for the same extracted entity, no need for jumping ahead as it explodes the scope to also do entity matching." — `docs/sources/johannes-intent-2026-10-20.md:560`

**WI-9.5 · The ABox is reviewed in a regest view inspired by Daniel's, on the documents page.** It is not Daniel's page
in a frame: annotations first, then fully modelled regests, with ontology links opening beside.
> "We said we will take daniels page as inspiration, nobody ever wanted daniels page in a frame, we said we want a regest view like that, and also annotations added just like in v1 baiscally to the documents page directly" — `docs/sources/johannes-intent-2026-10-26.md:1532`
> "the regest viewer then … that applies both to annotations first i guess and then also to fully aboxed regests" — `docs/sources/johannes-intent-2026-10-26.md:1044`
> "wire it so that the links that resolve to the ontology references can open the ontology besides it" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1057`
> "how can the ABox review be done based on the design proposed by Daniels Regest viewer before merging anything" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1435`

## 10 · People in the Workflow: review, edit, merge

**WI-10.1 · Review is a step of the Workflow, right after the output it reviews.** It is never a side page.
> "If the review is not part of a thread or workflow, that sounds like a big yikes to me. Review is simply a process step in my eyes we need to treat any actions that interact with the datamodel as process steps no?" — `docs/sources/johannes-intent-2026-10-25.md:179`
> "I thought we have the actual workflow steps represented, why is review not after the output comes in?" — `docs/sources/johannes-intent-2026-10-26.md:68`
> "D2: yes exactly that the person step is the review! (after all, we need to hold to the same standards as for v1)" — `docs/sources/johannes-intent-2026-10-26.md:83`

**WI-10.2 · Reviews loop and save, and merge is the modelling Workflow's last step.**
> "The review steps are jsut steps in a workflow and reviews are done with agent or by hand and can be saved after each review step and can loop until finally completed, merge is the final step for the modellign workflow to merge with the datamodel" — `docs/sources/johannes-intent-2026-10-26.md:1530`
> "i would expect the workflow to have that still in there so i can understand where the output goes! … Or even the review step being the last one" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1472`

**WI-10.3 · Review works like a pull request.** The reviewer sends back with comments, accepts, scraps, or makes small
fixes. Everything is recorded, and the merge is squashable. v1's merge choices all stay, packed better.
> "it is more like a reviewer on a git pull request giving feedback if thigns are not ready or merging it, or even scrapping it" — `docs/sources/johannes-intent-2026-10-19.md:72`
> "the curator works just like the one with PRs for github can send the changes back with comments or accept them or even make small fixes themselves, all ofc recorded with the provenence … those being squashable on the final commit" — `docs/sources/johannes-intent-2026-10-21.md:135`
> "we shoudl have at least the same amount of choices but better packed for the ui/ux view ofc" — `docs/sources/johannes-intent-2026-10-20.md:586`

**WI-10.4 · After any review, talk to the same agent.** A step feeds the reviewer's changes and a prompt back to the
same agent thread and asks for an updated output.
> "we need also workflow steps for talk with agent, liek a general fit for this in this case, that attaches to a previous agent and review step, and feeds back: - changes fro mthe manual review - and a prompt To the same agent thread and with that requests a new output for updating the reviewed item, that shoudl be somethign that can be done on any review step" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1558`

**WI-10.5 · Point at anything and ask, or edit it; edits are staged, then saved or discarded.**
> "i can like do the edits like i was doing with the v1 on annotations, and can also select a label, or any artifact produced really, and select that and ask about it, kinda like i drag a mouse over text in t3 and it adds that context to the chat box … and those manual edit steps need a deidacted save in the end or discard" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1477`
> "editing usually is a staged and then cicking save somewhere makes the actual change so that the intermediary cahnges are proposed" — chat 2026-10-28 22:24 UTC

**WI-10.6 · The ontology snippet is reviewed in the data model view, alone or merged.** This is the bottleneck, and
the Turtle can always be viewed and edited.
> "reusing the datamodel view but on the small data snippet, like we need to have some good udnerstanding what it means this ontology snipped and how it would look like if merged, there is no doubt about it that reviewing exactly that is kidna the bottleneck … and the ability to view and edit the turtle is always there too right" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1486`

**WI-10.7 · A review is needed only when a version changes.** Linked changes are reviewed together, and processes may
have different curators.
> "A Review is only then necessary if something is cahnged that warrants a version change of any kind. Andd different processes might have different curators" — `docs/sources/johannes-intent-2026-10-19.md:76`
> "if the changes all appear all together they are reviewed together" — `docs/sources/johannes-intent-2026-10-19.md:81`

**WI-10.8 · Reviews sit in Runs.** The Runs are the inbox, and nobody chats with people there.
> "Reviews sit in threads, and they are build in with their view right? I am not sure why they are a separate page." — `docs/sources/johannes-intent-2026-10-27-frontend.md:139`
> "we don't chat with people here, we have specific workflows for how to curate and review, tht is never by sending chat messages." — `docs/sources/johannes-intent-2026-10-27-frontend.md:947`

**WI-10.9 · The review shows the obvious first, and its size fits the change.**
> "the page overkill for this step. Review usually needs a good set up but here it hide the obvious" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1807`

**WI-10.10 · People see at a glance which steps are theirs and which are the agent's.** They can see where an entry
is in the Workflow and how many entries a collection holds.
> "how can a human distinguish what steps are their and what are the agents steps here directly from the designed view, no extra effort reading things … How can we make sure that we understand where a regest is in this step if its treated by the workflow, or how many regests are in there, when it works on a collection" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1435`

## 11 · Prompts, inputs and context

**WI-11.1 · Input cards are generated from the step's typed inputs and prefilled,** for example with the prewritten
prompt, which stays editable. Only the inputs the current step needs are shown.
> "there should be some way to generate the step input cards and have all the things prefilled that already have stuff, like a prewritten Prompt for example" — `docs/sources/johannes-intent-2026-10-27-frontend.md:642`
> "If it is the input step for the annotation label stuff i would expect that we get the necessarys requirements displayed and the directive prompt. Or have the prompt prefilled with the prompt schablone for that, we need to make sure thats editable as well." — `docs/sources/johannes-intent-2026-10-27-frontend.md:287`
> "we need to only add the inptus based on the inptus the current workflow step requires" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1506`

**WI-11.2 · Every filled input and the prompt are visible, expandable and changeable before the step runs,** and stay
visible afterwards, in the Run and in its graph.
> "i would expect in the instatiatedgraph to be able to see what things were exactly filledi n with inputs that i coudl expand, or in th thread view have those also listed and being reviewable. Same as reviwing them beofre the step goes so that it can be also changed if there is some prompt parts missleading etc. i am not seeing the prompts here also for the inputs?" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1884`
> "I for example don not know which annotation guideline was picked, i see no control for that" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1528`

**WI-11.3 · Context management is a selling point, judged in the graph.** The graph shows how tools reach resources.
> "if i see the proper workflow graph that shows how tools access resources with the properties for them, i can then judge if they are handled the correct way and we actually have efficient context management, which should be something for a priority for the DMW; its kidna one of the main selling points of it" — `docs/sources/johannes-intent-2026-10-21.md:71`

**WI-11.4 · The LLM is chosen per Run and carried through its agent steps, keeping the cache.** Each agent step can
carry its own instructions.
> "Per thread and then propagated through agent steps, andcontext handoff for the same thread, if thats not possible, then per step and inside the step and review process we need to make sure to hit cache!" — `docs/sources/johannes-intent-2026-10-26.md:1528`
> "I see no model input … the agent needs a model to be chosen from a dropdown" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1550`
> "Yes! go ahead!" — chat 2026-10-30 19:20 UTC (per-step agent instructions, VA-05)

**WI-11.5 · Tool steps with fixed parameters are distinct from tools handed to an agent.**
> "we might have thread steps that are simply only tool calls right, like fixed by the user symbolically full control, there we need the ability to have parametrization … So we need to make a differentiation between a prompt and a tool, and if the tool call we pass to an agent has fixed params by the user or is defined by the agent how to use" — `docs/sources/johannes-intent-2026-10-27-frontend.md:180`

**WI-11.6 · The agent gets context through tools and skills, not by dumping it.** `@` inserts documents, artifacts,
tools and memories.
> "the tooling for the models here is the main factor to getting that useful, rather than overloading context with 150k tokens" — `docs/sources/johannes-intent-2026-10-21.md:61`
> "i would have assumed that we had @ as a shortcut for documents artifacts and tools and memories" — chat 2026-10-27 23:51 UTC

## 12 · Running a Workflow

**WI-12.1 · Run one step at a time, like a Jupyter notebook,** or run up to a chosen step once everything before it
is set. Run buttons stay locked until a step's inputs are there.
> "i would expect only to run one step at the time like in a jupyter notebook and maybe one button to run the whole workflow or if all inputs are safe, and no further human steps or inputs are required and all defaults are selected, then run the workflow to this step as a button becomes avalable" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1510`
> "you would only unlock run buttons for later steps if you actually supplied all necessary input or had the review automated somehow" — `docs/sources/johannes-intent-2026-10-26.md:273`

**WI-12.2 · Focus is on the current step, which shows its own elements.** A review step shows the review; later steps
sit collapsed below.
> "I would assume we are placed with our focus AT the step that we currently are at … the thread view needs to have the necessary elements displayed for the current step. If its for example a review step it would show the review elements." — `docs/sources/johannes-intent-2026-10-27-frontend.md:287`

**WI-12.3 · Leave the Workflow at any step.** Switch to another Workflow that takes what the Run has produced so far,
and show which Workflows fit and what is missing.
> "you can at any step in your thread deviate from the selected workflow by choosing a different workflow with the respective input artefacts that we have at that step as outputs from the previous steps / Be able to make sure the threaad knows this context and shows which workflows are compatible, and which inputs are missing and which outputs are currently produced" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1734`

**WI-12.4 · Fork at any output. A rerun is a split in the road;** the Workflow stays the same.
> "One Chat-Thread that can be forked at any given output to be repeated with new versions of the data from that point on would be an instantiated workflow." — `docs/sources/johannes-intent-2026-10-19.md:26`
> "the run thread can be split up at any point to put new work in, if you rerun a point it is just like a split at that road and the workflow stays the same" — `docs/sources/johannes-intent-2026-10-26.md:161`

**WI-12.5 · Change a step in place, or swap it for one with the same inputs and outputs.** Doing so derives a new
Workflow, and it is clear whether the Workflow is being edited or split off.
> "we need to be able to edit the step there in place or change it out for another step with the same input/output or even just the same input from an expanded list, or create a new step with that input (we would tehrefore split off the workflow into a new workflow thats derived from the old one" — `docs/sources/johannes-intent-2026-10-27-frontend.md:430`
> "It needs to be clear what actually is the case here if we edit the workflow or we create a new one" — `docs/sources/johannes-intent-2026-10-27-frontend.md:436`

**WI-12.6 · The run graph sits beside the Run, live, and is clearly not the Workflow's graph.** It shows each step's
inputs and outputs, parallel tool steps and their progress, and can run steps itself.
> "a graphical workflow instance showing the inputs/outputs of each step to be checked in detail with its equivalent thread view side by side … view the workflow running in action, live so to speak … showing the parallel run tool steps and their progress in the workflow graph … And to have the ability to run a workflow instance from the graph view too" — `docs/sources/johannes-intent-2026-10-26.md:1871`
> "the run graph and the workflow schema graph need to be distinct in ways that makes it obvious in which you are" — `docs/sources/johannes-intent-2026-10-26.md:1960`
> "i would like to see the instantiated graph view, where do i find that? … I am not seeing any button for that anywhere?" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1870`

**WI-12.7 · Parallel steps run as sub-Runs,** shown the way T3 Code shows subagents, with a path from project to Run
to sub-Run.
> "the Threadview can represent those as subthreads/subagents style like in t3 code with the small top path to the thread from project to threadname to subthreads" — `docs/sources/johannes-intent-2026-10-26.md:1945`

**WI-12.8 · Starting from a document offers only the Workflows that take a document,** grouped, or a start inside
one of its earlier Runs.
> "only those workflows in this context are offered that are consuming a document as an input on their first step" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1719`
> "if we start from an existing document that has other workflow data attached, we need to decide if we want to start fresh or from one of its preexisting already ran workflows" — `docs/sources/johannes-intent-2026-10-27-frontend.md:263`

**WI-12.9 · Progress is shown by documents done,** and a failed step can be rerun, recovered, or improved and tried
again.
> "as we assume we have document based corpora we can measure the percentage of documents" — chat 2026-10-27 23:42 UTC
> "if a tool step or workflow step errors out, what the user can do is rerun it or use the results in some sort of error recovery step … or they can enhance workflow steps to not error out in the first palce and try again" — `docs/sources/johannes-intent-2026-10-27-frontend.md:239`

## 13 · Processes as data, and DMW building itself

**WI-13.1 · Workflows and Runs are versioned data.** Good prompts win and are kept.
> "Both Workflows and Threads need to be versioned and saved and be available for selection and continuation … have good prompts win and be saved and improved." — `docs/sources/johannes-intent-2026-10-19.md:26`

**WI-13.2 · DMW applies its own rules to itself.** Its ontology always moves with the software, and processes are
encoded in DMW, not decided in chat.
> "it should be not just here in chat, that needs to be modelled and enforced through the DMW itself not by us here decided but encodeable in the workflow" — `docs/sources/johannes-intent-2026-10-20.md:482`
> "Make sure the ontology model for the DMW is ALWAYS updated also with the rest of the DMW itself" — `docs/sources/johannes-intent-2026-10-26.md:1225`

**WI-13.3 · DMW's tooling is built as if through DMW, and later truly in it.**
> "make sure that the tooling build for the DMW is kidna build as if it was build through the DMW so that we can make sure its adequate" — chat 2026-10-28 02:00 UTC
> "I am unsure abt this list because idon'T see the workflow in the DMW itself that ran, which i would have expected if you actualyl used the DMW to set this up" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1201`

**WI-13.4 · Creating steps, prompts and tools are Workflows too,** each opening in a Run with a person or an agent
doing it.
> "we can have a step proposal workflow to create a step, we can edit a step already from within the workflow … Where edit step and create step open the thread view for their respective first step" — `docs/sources/johannes-intent-2026-10-27-frontend.md:386`
> "maybe we need to also be able to design prompts without an agent, with a manual step, so we can have a manual process artifact addition workflow as an alternative that also takes the same input and produces the same output type." — `docs/sources/johannes-intent-2026-10-27-frontend.md:318`

**WI-13.5 · Edit a Workflow as a graph.** Add nodes from the step library and connect them when their types match.
> "when i click edit workflow i want to have the native abiity to edit it by adding nodes, connecting them with arrows if their output and input types maatch, selecting those nodes from steps" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1594`

**WI-13.6 · Workflows are organised by origin and use.** What comes with DMW, what belongs to the project, what is
part of another Workflow; plus favourites.
> "we should make sure its clear which of these are workflows that are parts of other workflows, and which of these are part of the DMW base workflows and which are specific to the Project we are working in" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1496`

## 13a · Settled intent added after the discrepancy check (2 Nov, 20:05)

The check against his words (`carry-over/workflow-discrepancies-2026-11-02-C.md`) found these settled points missing
from or weakened in this spec. They are added here, with his words.

**WI-14.1 · Release and library publishing are Workflows,** reachable where they are used.
> "we will make release a thread step, i just decided. The release thing is a process in the workflows that makes the most sense, and is reachable from the datamodel page, the projects page and as the workflow itself from the workflows or thread pages" — `docs/sources/johannes-intent-2026-10-26.md:596`
> "Agree let's do it" — chat 2026-10-28 23:15 UTC (a library release Workflow that checks and opens a draft pull request, with one generalised publish step)

**WI-14.2 · Skills are made in DMW too:** only on request, easy to drop, possibly specific to one LLM. DMW ships a skill-making skill and a verification-creating skill.
> "We should be able to not onyl create workflows though but also skills" — chat 2026-10-19 18:03 UTC
> "Only on request so much i can tell … it also needs to be as easy to omit skills, and have skills for certain models" — chat 2026-10-19 18:37 UTC
> "a skill make skill and such and a verification creator skill are probably something basically anyone would need right?" — `docs/sources/johannes-intent-2026-10-21.md:19`

**WI-14.3 · Memories:** a Workflow adds a memory from any step, and a memory edit process reviews them. Memories are personal only.
> "I would treat this as one type of process workflow that adds a memory, and can be attached to any step, any thread anywhere … Then memories can be reviewed in a memory edit process" — `docs/sources/johannes-intent-2026-10-27-frontend.md:170`
> "sharing memories is jsut off the table now … memories are something for personal work only" — chat 2026-10-28 02:49 UTC (revises the earlier sharing proposal)

**WI-14.4 · Two edit paths with the same provenance:** edit and save on the page, which records its edit step in the background, or "Edit in a Run".
> "this bearbeiten should be two buttons, one for Bearbeiten ... (… clickign save in that exact button location saving the workflow, creating the necessary thigns that represent the bearbeiten workflow step itself in the backgroudn for provenence) and the button 'Bearbeiten im Thread'" — `docs/sources/johannes-intent-2026-10-27-frontend.md:1616`

**WI-14.5 · Run lifecycle:** rename, settle (archive), snooze with a wake badge, and a configurable auto-settle time. Running Runs can't be snoozed.
> "i would like to 'settle' (archive) threads … and snooze as well, where they wake up after some time again" — chat 2026-10-27 09:59 UTC
> "i would like to be able to rename my threads please!" — chat 2026-10-27 23:25 UTC
> "we need a configurable auto settle time in the user options." — chat 2026-10-27 23:42 UTC
> "Working threads are not snoozeable" — chat 2026-10-27 15:10 UTC

**WI-14.6 · The source graph** carries each vita's full text with its hierarchy, or links to a published source, at the level of the whole corpus.
> "I would have assumed the source graph will jsut carry the full text for each Petentenvita with their hierarchical subproperties and it all being referenced in the graph directly" — chat 2026-10-21 06:04 UTC
> "Ok but it is the whole corpus in one not each document linked individually, correct?" — chat 2026-10-21 17:27 UTC

**WI-14.7 · The DMW library is the shipped base:** projects inherit it by default, its basis is protected (admins only), and a project can move to a newer basis.
> "Can we make the DMW library a minimum shipped thing that comes with the DMW itself?" — chat 2026-10-27 12:40 UTC
> "We should have the DMW basis vocab be greyed out and only for admins accessible" — chat 2026-10-27 23:25 UTC
> "the inheritance should be somehow set up by default on the first setup, and marked also in the projects overview page, and it should be possible to migrate to a new udpated DMW basis" — chat 2026-10-27 23:42 UTC

**WI-14.8 · Annotation validation has one owner,** used both by the reprompting tooling and by the frontend.
> "we need one source of truth which in this case, i have to admit, hsould be used both by the tooling for the annotation pipelines review thing for reprompting if somethign was off, and the frontend code" — `docs/sources/johannes-intent-2026-10-26.md:243`

**WI-14.9 · The embedding is evaluated on real searches,** and its encoder is shipped only with permission.
> "have some example searches running, check scoring and actual output, then audit if the results warrant expected behaviour" — chat 2026-10-20 06:34 UTC
> "As long as hugging phase and the publishers are fine with me shipping their model then sure / We will have to check the eval on the embedding model test too" — chat 2026-10-31 11:26 UTC

**WI-14.10 · Results stay valid unless they are bad:** housekeeping retires, and only bad results are withdrawn.
> "if they sent up multiple jobs to work on thigns and merge a result while one other job is still running, woudl that deprecate it? The resutls coudl still be valid? / We need to only sort for bad apples" — chat 2026-10-20 12:57 UTC
> "Yes pleae do that!" — chat 2026-10-20 13:04 UTC (retire for housekeeping, withdraw for bad apples)

**WI-14.11 · A step's own instructions reach its agent as a separate block,** and stored agent text is in the language of whoever starts the Run.
> "Yes do that" — chat 2026-10-31 11:26 UTC (both recommendations)

**WI-14.12 · The example cut-off,** as accepted: "renewed" means last changed at a model version; the cut-off is named by version label; it is a project setting, with none by default; examples using retired terms drop out.
> "yes" — chat 2026-10-27 18:17 UTC (WI-5.3 in detail)

**WI-14.13 · Versions:** 1.0.0 at a project's first start, then small increments.
> "We should assign initial version on first project start at 1.0.0 for all things" — `docs/sources/johannes-intent-2026-10-27-frontend.md:293`
> "updates don't go major version right away so we can do small incremental upgrades" — chat 2026-10-28 01:22 UTC

**WI-14.14 · A missing input says which earlier step fills it,** and that step's own missing inputs show recursively.
> "make clear if these are runable and prosuce that and fill that for visibility with the onformation that it will be filled by a specific step … In case the step its depending on needs inputs we need to proxy that recursively" — chat 2026-10-27 08:42 UTC

## 14 · Tensions and open points

1. **Expanded text for the agent.** He accepted D29 on 26 Oct (`johannes-intent-2026-10-26.md:235`). He reversed it on 2 Nov with v1's evidence (WI-4.2). The later word stands; what remains open is only whether the slice step keeps an expanded reading.
2. **Modes vs Workflows.** On 20 Oct he wanted modes; on 21 Oct, two Workflows, the second derived from the first (WI-3.2). Still open: how much of the build-out the extraction reuses as a shared sub-Workflow, and what it pins.
3. **Where competency questions are made.** He wants them from the users' intent during modelling (WI-8.1). FR-MODEL-9 puts them in "another workflow". On 30 Oct he allowed the modelling step to add questions marked "not checked". Both routes exist, and how they meet is open.
4. **Design patterns: one module each, or one shared module.** He asked for research first (WI-7.5).
5. **Seed scope.** Which recorded runs and annotation sets leave the seed is waiting for his answer (WI-6.8).
6. **The slice step's inputs.** Today it reads the expanded reading and the examples. Whether that matches v1's Haiu inputs (documents, annotations, ontology) is for the v1 map to settle (WI-7.4).

## 15 · Approved requirements

These rows in [requirements.md](requirements.md) carry parts of this intent, as approved on 19 Oct and later:

- **Corpus:** FR-CORPUS-1 to 4.
- **Model:** FR-MODEL-1 to 9 (FR-MODEL-7 annotation tooling; FR-MODEL-9 the build-out).
- **Versions:** FR-VERSION-1 to 7, 11 and 12.
- **Workflows:** FR-WF-1 to 7 (FR-WF-1 one generic step; FR-WF-5 one runner, human actions as steps, a batch as the same Workflow; FR-WF-7 derived Workflows).
- **Runs:** FR-THREAD-1 to 9.
- **Connectors:** FR-CONN-6 and 7.
- **Data:** FR-DATA-1 to 8 (FR-DATA-8 extraction adds instance data only, with "Plan the batches").
- **Access and UI:** FR-ACCESS-3; FR-UI-1 to 4.
- **Non-functional:** NFR-1 to 5, 7 to 10, 16.
