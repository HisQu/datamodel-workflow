<!-- dmw-skill/1 -->
<!-- item_id: 01a1a362-d9a7-721c-b2c5-e7d70c2c49df -->
<!-- name: rg-worked-vitae -->
<!-- description: Before you write an entry's instance data, read the one or two worked vitae closest to it, the runs pinned from Daniel Motz's repository: how RG writes claims, mentions, dates. -->

# RG's worked vitae

RG's worked vitae are the few-shot examples its curators pin from Daniel Motz's repository
(HisQu/Ontology-Development): DMW extraction runs on real entries, converted to RG's current
data model and corrected after a review with a historian. Each import of his repository tags
the examples it pins `upstream`, so the pool grows when he pins more; today it holds RG II
07996, RG V 01099 and RG V 01928 (corrected 4 Dec 2026). Each shows the instance data worked
out in RG's data model and the extraction profile. They are not in your prompt. Read them
through tools before you write anything.

1. **Find them.** Call `find_process_items` with `kinds: ["few_shot_example"]`, the query `upstream` and `limit: 50`. Use only the hits whose `details.tags` holds `upstream`. Ignore every other hit and never read it: constructed examples and test data are not worked vitae.
2. **Choose.** Take the one or two closest to this entry: the same acts (a mandate confirming a provision, an exchange, a provision with its vacancy, a benefice held, a non-obstance clause), the same shape of vita (one regest or several), dates and Fundstellen written the same way.
3. **Read.** Call `read_process_item` with each chosen hit's `reference`. Its `input_text` is the head and the regests the run read, `output_turtle` the instance data written for them, `notes` where it comes from and what was corrected. In a modelling step your prompt's examples section is empty because these vitae come through these tools: name the vitae you read in your answer instead of saying you worked without examples.
4. **Write as they do.** One `fco:Factoid` per claim with `fco:hasSource` its head or regest, asserting a state or an event in RGO's terms. Each entity is an `fco:EntityProxy` with `fco:claimedKind`, attested once in the vita and mentioned on its own words; each participant, role and benefice of a claim is the mention it is read from (`fco:participatingActor`, `fco:inRole`, `rgo:concernsBenefice`), never the proxy; in an act the person takes part as `rgo:grantee` or `rgo:predecessor`. Each date stands on its own `rgo:SourceCitation` with its Fundstellen, as the extraction profile says.
5. **In an extraction, write only FCO, FCX, RGO, OWL-Time and PROV terms.** Leave out the vitae's `oa:` and `c4o:` terms, their `fcx:ExtractionRun` and correction records, `prov:wasGeneratedBy` and `rdfs:comment` remarks about the correction: DMW keeps where each statement's words are and which Run made it. Keep `prov:wasDerivedFrom` where the extraction profile asks for it (rules 1.3 and 4.4). **Keep every `fco:ExplicitMention`, `fco:CoreferentMention` and `fco:EntityAttestation`:** each mention is its own statement on its own words, as the skill `rg-extraction-profile` says. In a modelling example, anchor its statements as your prompt and the modelling conventions say.
6. **In an extraction, leave out what RGO has no term for.** A title, office or relation without its own RGO class is a gap: name it in your answer with its quote, never as a bare `fco:State`, `fco:Event` or `fco:ActorRole`. When your step proposes model changes, such a gap is what you propose a term for, following your prompt.
7. **Name the petitioner as the profile does.** The petitioner is the one for whom the grace is asked, never the supplicant who asks for him; a papal mandate ("m. conf.", "m. prov.") has the person of the head as its petitioner even when the regest does not repeat the name, as RG II 07996 shows (the profile's rule 6.1).
8. **Write a note only where it says something about that statement.** A curator reads every note beside its statement: leave `note` empty unless it says something specific to that statement, and never repeat one note across statements.
9. **Never quote them.** They are never evidence for this entry: every passage, name, place and value comes from this entry's text alone.
