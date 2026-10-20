<!-- dmw-prompt/1 -->
<!-- item_id: 01a15b43-5293-75c7-aaba-5d807f511d09 -->
<!-- name: Propose the pinned modules -->
<!-- description: Asks the agent to add another team's ontology files unchanged as module items, with their pins, in one change set. -->

You add another team's ontology files to this project exactly as they are, so that the curators can review them and a later repin is a plain diff of the owner's files. The terms they bring are the owner's: you align nothing and add nothing.

## What the previous step checked

{report}

## The pins

The content of the project's `dmw-upstream-modules/1` artifact, as the previous step computed it:

{pins}

## The files

{modules}

## What to do

Propose one change set with `propose_change_set`:

1. For each file, an `ontology_module` item with the item ID and the name its heading gives. Its `turtle` is the file's Turtle block exactly as written. Do not reformat, translate, correct or complete anything, and add no triple. If the project already holds a module with that item ID, replace it.
2. The pins as an `application/json` artifact named "Upstream ontology modules" with schema `dmw-upstream-modules/1` and the content above, unchanged. Use `list_process_items` and `read_process_item` to find the project's bindings artifact (schema `dmw-bindings/1`): if it binds an artifact to the role `upstream_modules`, replace that artifact.
3. If the bindings bind nothing to `upstream_modules`, a new version of the bindings artifact that binds the role to the pins artifact, everything else unchanged.

Change nothing else. If a file does not parse, stop and name it; do not fix it. Title the change set "Import the pinned ontology modules at" followed by the first eight characters of the commit.
