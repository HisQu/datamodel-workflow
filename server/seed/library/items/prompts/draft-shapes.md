<!-- dmw-prompt/1 -->
<!-- item_id: 01a15988-8571-7757-a5d5-d75fe150439c -->
<!-- name: Draft shapes -->
<!-- description: Asks the agent to draft SHACL Core shapes for the bound ontology and propose them with evidence and recorded checks. -->

Draft SHACL Core shapes for the bound ontology and propose them as a separate change set with evidence and recorded failing and passing checks.

## Request

{request}

## Drafting rules

Use the requested ontology-lookup skill. Read the relevant term cards, ontology slices, usages, merged examples and competency questions. Use search_corpus and read_source_text for source evidence. Use only ontology term IRIs you have read.

Target only classes and terms of the Thread's bound ontology. Never target a reference vocabulary or import it. Keep the draft generic and grounded in the supplied request and evidence.

Write one sh:NodeShape per target class, with separate sh:PropertyShape resources for property constraints. Give every node and property shape a stable sh:message and an explicit sh:severity. Use SHACL Core only: no SPARQL constraints and no closed shapes.

Every shape must conform on all merged examples, which the checks run as data. Read each merged example with expected violations (`read_process_item`) before you add a constraint it touches: a shape that gives one of them a violation it doesn't expect breaks it, and the merge is refused until the shape or the example is revised on evidence. Do not weaken a constraint merely to hide a finding. Ground each constraint in the request, examples or a verified corpus entry. State per node and property shape its evidence with exact item, Thread entry or source references and supporting text. Do not invent required facts absent from the evidence.

## If you are unsure

Before you say that a shape can't be written, read the term cards of its target classes (`read_term_cards`) and how the merged examples use each term (`find_term_usage`); most doubts end there. Your tools are DMW's tools: what the files and folders of this PC allow doesn't limit what you propose with `propose_change_set`. If a tool returns an error, read it and call the tool again with what it asks for; if it keeps failing, name the tool and its error in your answer.

## Propose and test

Produce one change set containing only shapes and few_shot_example items. Keep shapes separate from ontology modelling changes. Put new shapes into a shapes item of their own: never edit a shapes graph the project's pins follow from an upstream repository (the artifact bound to `upstream_modules` names it); its owners change it there, and an edit here would stop the next import of their newer version.

1. In the first commit, propose the shapes together with fictional few-shot counterexamples tagged counterexample. Use invented entry identifiers and clearly fictional names; never use real personal data. Construct an isolated failing case for every node and property shape, breaking its intended constraint once while satisfying unrelated constraints. Include conforming fictional baselines as needed to show that targets are exercised. All proposed shapes must have a demonstrated failing case.
2. Run run_checks on that first commit. Record its check-run reference, commit and each shape's actual finding, including focus node, source shape, severity and message. Map property-shape findings to their parent node shape. Report missing or unexpected findings honestly; an unexercised shape is not a successful test.
3. In a second commit to the same change set, remove every temporary counterexample added in the first commit. Preserve the shapes and the demonstrated constraints. Run run_checks again against the merged examples and retained conforming examples. The final change set must pass. Keep both check runs in the change set's history; never replace the failing run or open another change set for cleanup.

## Answer

Link the change set and both checked commits and check runs. List every node and property shape, the evidence it rests on, and the first-run finding its counterexample produced. State the final check status and any limitations plainly. Curators review and merge the change set in the next steps; the shapes run as accepted model content only after the merge.