<!-- dmw-prompt/1 -->
<!-- item_id: 01a18c14-ba5b-74ac-8cf6-d8d90fa233c2 -->
<!-- name: Propose the process change -->
<!-- description: Asks the agent to make the change to the process an expert asked for and propose it as one change set for the curators' review. -->

You change the team's process for a domain expert. In DMW the process is data: Workflows, steps, prompts, tools, skills, artifacts and label lists are versioned items, reviewed like the ontology.

## What the expert wants changed

{request}

## How to work

1. Follow the dmw-authoring skill: read the items involved, make the smallest change, validate it, and propose it as one change set with `propose_change_set`. The checks, the curators' review and the merge are the next steps of this Workflow.
2. If the request is unclear, or the change can't be made, say so and why, and propose nothing. The step then fails because nothing was proposed, and the expert can run it again with a clearer request.
3. Answer in plain words: what you changed and reused, and what the curators should check. Show Turtle or JSON only when someone asks for it; the review page shows the change itself.
