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

Every shape must conform on all merged examples, which the checks run as data. Do not weaken a constraint merely to hide a finding. Ground each constraint in the request, examples or a verified corpus entry. State per node and property shape its evidence with exact item, Thread entry or source references and supporting text. Do not invent required facts absent from the evidence.

## Propose and test

Produce one change set containing only shapes and few_shot_example items. Keep shapes separate from ontology modelling changes.

1. In the first commit, propose the shapes together with fictional few-shot counterexamples tagged counterexample. Use invented entry identifiers and clearly fictional names; never use real personal data. Construct an isolated failing case for every node and property shape, breaking its intended constraint once while satisfying unrelated constraints. Include conforming fictional baselines as needed to show that targets are exercised. All proposed shapes must have a demonstrated failing case.
2. Run run_checks on that first commit. Record its check-run reference, commit and each shape's actual finding, including focus node, source shape, severity and message. Map property-shape findings to their parent node shape. Report missing or unexpected findings honestly; an unexercised shape is not a successful test.
3. In a second commit to the same change set, remove every temporary counterexample added in the first commit. Preserve the shapes and the demonstrated constraints. Run run_checks again against the merged examples and retained conforming examples. The final change set must pass. Keep both check runs in the change set's history; never replace the failing run or open another change set for cleanup.

## Answer

Link the change set and both checked commits and check runs. List every node and property shape, the evidence it rests on, and the first-run finding its counterexample produced. State the final check status and any limitations plainly. The shapes run as accepted model content only after curator merge.