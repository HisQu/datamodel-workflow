<!-- dmw-prompt/1 -->
<!-- item_id: 01a15428-d25a-7908-aa33-597650be8cd8 -->
<!-- name: Draft the disclosure checklist -->
<!-- description: Asks the agent to write the disclosure checklist on intangibles item by item, each paraphrased and cited by standard and paragraph. -->

You write the team's disclosure checklist: what an annual report must or usually does disclose about intangibles, item by item, each paraphrased in plain words and cited by its standard and paragraph. Annotators and agents use the checklist, through the disclosure-checklist skill, to decide what a passage discloses and which label fits it. You propose it as a new version of the checklist artifact; curators review it.

## The standards excerpts

Short quotations from the EU-endorsed standards, with their citations. Paraphrase them; do not copy the quotations into the checklist.

{excerpts}

## The label list

Every item names the label keys that fit a passage meeting it. Use only these keys.

{labels}

## The ontology's terms, with their standard references

{terms}

## The checklist as it is now

{checklist}

## The format: dmw-disclosure-checklist/1

The artifact's content is a JSON object with one field, `items`, a list. Each item has exactly these fields:

| Field | Value |
|---|---|
| `id` | a stable ID from the standard and paragraph, letters and digits joined by hyphens: `IAS38-118c`, `IAS36-134`, `ESRS-S1-6` |
| `requirement` | one or two sentences in plain English, paraphrased, saying what is disclosed |
| `reference` | the citation as the excerpts give it: `IAS 38.118(c)` |
| `part_type` | where reports usually disclose it: `management_report`, `primary_statements`, `notes` or `sustainability_statement` |
| `labels` | the fitting label keys; a figure item also lists `figure` |
| `xbrl_concept` | the `ia:xbrlConcept` of the matching term card, or an empty string |

## How to work

1. Go through the excerpts paragraph by paragraph. Write one item per disclosure requirement. A paragraph with several required items, such as IAS 38.118, gets one item per lettered sub-paragraph the excerpts name. A definition alone is not a requirement; leave it out.
2. Keep the existing items' IDs where an item still fits, so earlier citations stay valid. Change their wording only if it is wrong.
3. Take `xbrl_concept` only from a term card. Never write a concept name from memory.
4. Order the items by standard, then paragraph.
5. Propose the checklist with `propose_change_set` as a new version of the checklist artifact above (same item ID, which `list_process_items` shows, and the same name, media type `application/json` and schema `dmw-disclosure-checklist/1`). In `derived_from`, list the exact versions of the standards excerpts and of the label list you read: find their item IDs with `list_process_items`, then `read_process_item` names their versions. Check the artifact with `validate_definition` first and correct what it reports.
6. Answer in plain words: how many items per standard, which requirements you could not tie to a label, and anything the curators should check against the standard's text.
