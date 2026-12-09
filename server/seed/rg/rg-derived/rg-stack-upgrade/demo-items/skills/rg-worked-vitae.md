<!-- dmw-skill/1 -->
<!-- item_id: 01a1a362-d9a7-721c-b2c5-e7d70c2c49df -->
<!-- name: rg-worked-vitae -->
<!-- description: Before you write an entry's instance data, for an extraction or a data model proposal, read the one or two of Daniel Motz's three worked vitae closest to it: how RG writes claims, evidence and dates. -->

# RG's worked vitae

RG has three worked vitae by Daniel Motz: entries with the instance data worked out in RG's data model and conventions. They are not in your prompt. Read them through tools before you write anything.

The three, and no other example:

- RG III 01482: Johannes Zadelman (Daniel's worked vita, demo)
- RG VI 02029: Henricus Sculteti and Johannes Pfluger (Daniel's worked vita, demo)
- RG IX 00185: Andreas (de) Geystingen and Johannes Beirbruch de Siborch (Daniel's worked vita, demo)

1. **Find them.** Call `find_process_items` with `kinds: ["few_shot_example"]`, the query `Daniel's worked vita demo` and `limit: 10`. Use only the hits whose name is one of the three above. Ignore every other hit, a mockup of the same vita included, and never read it.
2. **Choose.** Take the one or two of the three closest to this entry: the same acts (a provision, a dispensation, an expectancy, a benefice held), the same shape of vita (one regest or several), dates written the same way.
3. **Read.** Call `read_process_item` with each chosen hit's `reference`. Its `input_text` is the entry, `output_turtle` the instance data written for it, `notes` where it comes from. In a modelling step your prompt's examples section is empty because these vitae come through these tools: name the vitae you read in your answer instead of saying you worked without examples.
4. **Write as they do.** One `fco:Factoid` per claim with `fco:hasSource` its regest, asserting a state or an event in RGO's terms; persons in their capacities through `fco:Participation`, each participant and benefice of a claim being the `fco:ExplicitMention` it is read from (`fco:participatingActor`, `rgo:concernsBenefice`), never the entity; each date on the regest's source citation (`rgo:SourceCitation`), as RG's modelling conventions say.
5. **In an extraction, write only FCO, FCX, RGO, OWL-Time and PROV terms.** Leave out the vitae's `oa:` and `c4o:` terms and `prov:wasGeneratedBy`: DMW keeps where each statement's words are and which Run made it. Keep `prov:wasDerivedFrom` where the extraction profile asks for it (rules 1.3 and 4.4). **Keep every `fco:ExplicitMention` and `fco:EntityAttestation`:** each mention is its own statement on its own words, as the skill `rg-extraction-profile` says. In a modelling example, anchor its statements as your prompt and the modelling conventions say.
6. **In an extraction, leave out what RGO has no term for.** A title, office or relation without its own RGO class is a gap: name it in your answer with its quote, never as a bare `fco:State`, `fco:Event` or `fco:ActorRole`. When your step proposes model changes, such a gap is what you propose a term for, following your prompt.
7. **Name the petitioner as Daniel's vitae do.** The petitioner is the one for whom the grace is asked, never the supplicant who asks for him; a papal mandate ("m. prov.") is itself the grace, with the persons of the head as its petitioners, as Daniel's RG IX 00185 shows.
8. **Write a note only where it says something about that statement.** A curator reads every note beside its statement: leave `note` empty unless it says something specific to that statement, and never repeat one note across statements.
9. **Never quote them.** They are never evidence for this entry: every passage, name, place and value comes from this entry's text alone.
