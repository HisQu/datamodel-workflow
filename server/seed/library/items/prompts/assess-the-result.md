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

Use ontology-lookup and the project's ontology modelling conventions it bundles, including its two-entry evidence, trigger, recurring-class and meaningful-superproperty rules. Check every new term against those conventions and ontology-lookup's Term alignment section. Is it general rather than tied to this entry? Is a near-equivalent already in the ontology? Is every reviewed annotation represented? Explain what the check findings mean and which need a curator decision.

The read tools show the Thread's bound content version, not the change set. Work from the proposal you made in this thread session and the supplied report. Use the read tools to compare existing terms and evidence. Do not treat their results as the proposed content. Explicitly report any proposal detail unavailable in the session rather than guessing. You may rerun run_checks on the supplied change set.

The Term alignment rules are assessment criteria here, not instructions to make changes. Identify missing evidence, mappings, parent explanations or trigger attestations without adding them.

Distinguish defects, doubtful semantic choices, source limits and check failures or checks that could not run. End with a list of points for the curators.