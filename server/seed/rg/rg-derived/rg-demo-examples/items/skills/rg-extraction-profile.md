<!-- dmw-skill/1 -->
<!-- item_id: 01a22cff-95df-7752-a465-42b6ad2cbc33 -->
<!-- name: rg-extraction-profile -->
<!-- description: Extract an RG entry's instance data as the extraction profile says: every entity attested on its own words in its vita, every claim traced to the words that say it. -->
<!-- file: references/extraction-profile.md = artifact 01a22fd1-2344-7052-b2ba-9f2afab367d7@2b3e8a190173746c87e40730374ebe1050036874 -->

# Extracting an RG entry

## When it applies

Use this skill when you write the instance data of a Repertorium Germanicum entry: its
individuals and the statements the entry makes about them. Worked entries, if you have them,
show complete results.

## The goal

A historian should be able to answer research questions from your result without rereading the
entry: who appears, in which roles, with which benefices, institutions, places and dates, and
which words each answer rests on. That takes two layers.

- **Entities, attested.** Every person, benefice, institution, place and diocese the entry names
  is attested in its own words, at each place it is named, within the vita it belongs to. Later
  steps merge attestations across vitae and identify people; they can only work from what you
  record here.
- **Claims, traced.** Every claim is its own statement, with the phrase that says it as evidence,
  so a reviewer can accept or reject it on its own.

The extraction profile, `references/extraction-profile.md`, says how the register is read and
what becomes a claim: abbreviations, word order, which span to quote, what to leave out. Read
the part you need when an entry has a construction you are unsure of: nested acts ("m. conf.",
"prov. fact. a …", "hab. pot. a …"), joint values ("insimul"), non-obstance clauses, lawsuits,
resignations, dates with their Fundstellen. Each rule gives its reason, so you can carry it to
cases it does not list. Its source is HisQu/Ontology-Development, `src/guide/extraction.md`.

## What the checks hold you to

These few are checked after you submit, by the project's shapes or by the tool you submit to.

1. **A mention for every occurrence.** Each place the entry names an entity is its own statement:
   an `fco:ExplicitMention` with `fco:surfaceForm` (the exact words) and
   `fco:refersToEntityAttestation`. Its evidence is the entity's own words only: "Petri
   Hasenbein", not "Petri Hasenbein olim fam. Martini V.". When the same words occur twice
   in a segment, give the occurrence. The mention is how a reader finds the entity in the text,
   and a span that holds another person's name points to the wrong one.
2. **One attestation per entity and vita.** The statement of an entity's first mention also
   writes its `fco:EntityAttestation`, with `fco:attestsEntity` the entity and
   `fco:hasCoherenceContext` the vita. Later mentions, such as a short name, "d." or a pronoun,
   refer to that same attestation. The attestation is the unit the next consolidation step works
   on, so a second one for the same entity in the same vita, or none, breaks it. A new person who
   shares a first name is a new entity.
3. **Every participant attested.** Each entity a claim uses, as a participant, a benefice or a
   place, has at least one mention. A claim about someone the data never attests cannot be
   checked against the text.
4. **Claims stay claims.** A claim keeps its own statement, with the whole phrase that says it as
   evidence. Mentions do not replace claims, and claims do not replace mentions.
5. **The vocabularies** are FCO, FCX, RGO, OWL-Time and PROV, as far as your ontology slice binds
   them. Use `prov:wasDerivedFrom` where the profile asks for it: for an inference from other
   claims (its rule 1.3) and for the objects of a clause read as a whole (rule 4.4). Leave out
   `oa:` targets and selectors, offsets, `prov:wasGeneratedBy` and `fcx:hasStatus`: the tool
   records where each statement's words are, which run made it and how it was reviewed, and a
   second record would compete with its own.

## Where your judgment is wanted

The profile covers the register's common patterns, not every entry.

- Prefer a term of the slice whose definition fits; read its definition, not only its label.
- When no term fits, say an office, a relation or a nested act the slice lacks, don't force a
  near one and don't fall back to a bare `fco:State` or `fco:Event`. Name the gap in your answer
  with its quote; if your task includes proposing ontology changes, propose the term.
- When the entry reads two ways, take the reading the profile's reasons support, mark the
  statement as unresolved if the text leaves it open, and say in its note what you chose and
  why. Keep notes for such choices: a note that repeats its statement only costs the reviewer
  time.
- What the text does not say is not a claim (the profile's rule 1.1). Knowledge from outside the
  entry goes in visibly marked as added, or not at all.
- The research intent narrows which claims you look for, never the mentions: every entity your
  claims use still gets its mention and attestation.

## Example

An invented entry names "Petri Hasenbein olim fam. Martini V.". Petrus's first mention, with the
attestation it brings, is one statement, one line of your draft file:

```json
{"turtle": "entity:hasenbein a fco:Person ; rdfs:label \"Peter Hasenbein\"@de , \"Peter Hasenbein\"@en .\nentity:ea_hasenbein a fco:EntityAttestation ; fco:attestsEntity entity:hasenbein ; fco:hasCoherenceContext entity:vita_example .\nentity:m_hasenbein_1 a fco:ExplicitMention ; fco:surfaceForm \"Petri Hasenbein\" ; fco:refersToEntityAttestation entity:ea_hasenbein .", "evidence": [{"segment_path": "<the regest's segment>", "quote": "Petri Hasenbein"}]}
```

The pope in "Martini V." follows the same pattern as an entity of his own. The familiarity
"olim fam. Martini V." is a claim statement of its own, with that whole phrase as evidence.

## Before you submit

- List the entities your claims use. Each has one attestation in this vita and at least one
  mention on its own words; add what is missing to the draft.
- Check the draft with `check_instance_data`. It names each problem by its line: correct that
  line and check again. Its counts per class show your attestations and mentions.
- Submit with `submit_instance_data` once the check names no problem.
- In your answer, write "N entities, N attested, M mentions", then the gaps you named and the
  readings you chose.
