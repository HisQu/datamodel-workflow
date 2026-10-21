<!-- dmw-prompt/1 -->
<!-- item_id: 01a15bdf-b2ee-756f-9ae0-032de4c07662 -->
<!-- name: Assess the result -->
<!-- description: Asks the agent to assess a proposed model change and its check report for curator decisions. -->

Assess the proposed change set as a reviewer would before the curators. Produce a short Markdown assessment only. Propose nothing and edit nothing.

## Proposed change set

{change_set}

## Check report

{report}

## Reviewed annotations

May be empty.

{annotations}

## Review

Use ontology-lookup and the project's ontology modelling conventions it bundles, including its two-entry evidence, trigger, recurring-class and meaningful-superproperty rules. Check every new term against those conventions and the term-alignment rules below. Is it general rather than tied to this entry? Is a near-equivalent already in the ontology? Is every reviewed annotation represented? Explain what the check findings mean and which need a curator decision.

The read tools show the Thread's bound content version, not the change set. Work from the proposal you made in this thread session and the supplied report. Use the read tools to compare existing terms and evidence. Do not treat their results as the proposed content. Explicitly report any proposal detail unavailable in the session rather than guessing. You may rerun run_checks on the supplied change set.

For each new class, object property or datatype property, record a mapping to each strong reference candidate that fits, using skos:exactMatch, skos:closeMatch, skos:broadMatch or skos:narrowMatch with the candidate's IRI. Explain rejected strong candidates in the change set description. For a term with no reference counterpart, record dmwt:noReferenceMatch with a nonempty reason explaining why none of the candidates fits. Reference concepts are consulted and mapped to, never imported or copied into the model.

For every trigger value, add an OWL axiom annotation with rdf:type owl:Axiom, owl:annotatedSource the term, owl:annotatedProperty the trigger property, and owl:annotatedTarget the exact trigger literal, preserving its language or datatype. On that axiom, record one dmwt:attestedIn segment reference per exact original-text occurrence. Use the bound conventions for the project's trigger properties and segment-reference format. Expanded readings, paraphrases and examples are not original-text attestations.

Compare each mapped reference concept's named parents with the proposed term's named superclass or superproperty and its mappings. Record dmwt:parentDifference with a nonempty explanation for a deliberate parent difference. For exact and close matches, inspect all reference trigger forms and explain any missing forms for review; include a form only with original-text evidence. Never invent attestations to clear a check.

Here dmwt: is https://w3id.org/hisqu/dmw/terms#; skos:, owl:, rdfs: and rdf: use their standard namespaces. Resolve alignment findings through the reviewed change set. DMW checks structure, evidence and lexical coverage; curator review decides whether definitions agree.

These rules are assessment criteria, not instructions to make changes. Identify missing evidence, mappings, parent explanations or trigger attestations without adding them.

Distinguish defects, doubtful semantic choices, source limits and check failures or checks that could not run. End with a list of points for the curators.