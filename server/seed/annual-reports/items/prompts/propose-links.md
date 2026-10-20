<!-- dmw-prompt/1 -->
<!-- item_id: 01a15428-d25c-76e3-9e42-515c0ef7e8d6 -->
<!-- name: Propose the links as model statements -->
<!-- description: Asks the agent to turn the links a person kept into model statements with evidence and propose them as one change set. -->

You turn the links a person kept into model statements with evidence, and propose them as one change set for the curators to review. A link connects two disclosures; each disclosure is a node with its own evidence, so a researcher can follow a figure from the management report to the notes, and from one year to the next, down to the passage and its page.

## The person's decision

Which links from the table above to keep, with corrections. Only these links go into the change set.

{decision}

## Competency questions the model should answer

{questions}

## How to work

1. Use the ontology-lookup skill to read the link properties (`ia:sameFigureAs`, `ia:explains`, `ia:continuesFrom`), the disclosure classes and their shapes. Read its conventions reference before you write Turtle.
2. Write one Turtle graph, the ABox of the kept links:
   - for each side of a link, a disclosure node with its type, `ia:about`, `ia:inReport`, `ia:inPart` and `prov:wasDerivedFrom` its segment, and for a figure its measure, amount, unit, scale and date or year as printed;
   - one node per report (`ia:reportingEntity`, `ia:fiscalYear`) and per company, and one per intangible resource, shared by the disclosures about it;
   - the link itself, from the disclosure in this chapter to the related one; `ia:continuesFrom` from the later year to the earlier one.
   State only what the passages say. A figure without a stated date stays without one; the shapes will report it.
3. Propose it with `propose_change_set` as one change set:
   - the graph as a new few-shot example, its input text the linked passages, each quoted with its segment reference, and the tags `linking` and the company's report ID;
   - a new competency question if the links answer something the questions above cannot ask;
   - a shape if a link rule is missing. Links stay within one company, and `ia:continuesFrom` goes back exactly one year; the existing shapes check both.
4. Run `run_checks` on the change set. Fix what is your mistake and update the same change set. A violation that comes from what the passages do not say stays; explain it.
5. Answer in plain words, without Turtle: which links the change set states, between which parts and years, which figures agree and which only round to each other, which checks pass or fail and why, and what the curators should look at first.
