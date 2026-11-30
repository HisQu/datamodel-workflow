<!-- dmw-skill/1 -->
<!-- item_id: 01a22cff-95df-7752-a465-42b6ad2cbc33 -->
<!-- name: rg-extraction-profile -->
<!-- description: When you extract an RG entry's instance data, follow Daniel Motz's extraction profile for RG, and give every entity its own mention on its own exact words. -->

# RG's extraction profile

Daniel Motz's extraction profile is printed in full after this part. It says what is
extracted from an RG entry, how the register is read, which words are quoted and what is
left out. It is the authority for this step. This part says only how to apply it in DMW.
Where this part and the profile disagree, follow the profile and name the difference in
your answer.

## Applying it in DMW

1. **Read the profile first,** then the one or two of Daniel's worked vitae closest to this
   entry (skill `rg-worked-vitae`). Write nothing before both.
2. **Use only terms your ontology slice has.** The profile fits fco 0.8.1 and rgo 0.11.0.
   The slice says what this project has bound. A rule whose term is not in the slice
   (offices, §3.2; nested acts, §6) is a gap. Name it in your answer, with its quote. Never
   invent the term, and never fall back to a bare `fco:State` or `fco:Event`.
3. **One mention per occurrence, as its own statement** (§5.1, §5.2). Every person,
   benefice, institution, place and diocese your claims use gets one statement for each
   place the text names it:
   - **its evidence:** the entity's own words only. Quote "Conradi Transfelt", not
     "Conradi Transfelt olim fam. Bonifatii IX.";
   - **its triples:** an `fco:ExplicitMention` with `fco:surfaceForm` (the same words) and
     `fco:refersToEntityAttestation` the entity's attestation. With the entity's first
     mention, also write that `fco:EntityAttestation`, with `fco:attestsEntity` the entity
     and `fco:hasCoherenceContext` the vita.
   - Short names, "d." and pronouns are further mentions of the same attestation (§2.8). A
     new person with the same first name is a new entity.
4. **A claim keeps its own statement.** The claim's evidence is the whole phrase that says
   it. Mentions do not replace claims, and claims do not replace mentions.
5. **DMW keeps the words' place.** A statement's evidence is its selector. So write no
   `oa:` targets or selectors and no offsets. Leave out `prov:wasGeneratedBy` and
   `fcx:hasStatus` too: the Run and the review record them.
6. **Example** (RG V 01099, after Daniel's fixture `rgi_transfelt.ttl`). Name individuals
   as your output format says.
   - Statement, with evidence "Conradi Transfelt":
     ```turtle
     :transfelt a fco:Person ;
         rdfs:label "Konrad Transfelt"@de , "Konrad Transfelt"@en .
     :ea_transfelt a fco:EntityAttestation ;
         fco:attestsEntity :transfelt ;
         fco:hasCoherenceContext :vita_RG_V_01099 .
     :m_transfelt_1 a fco:ExplicitMention ;
         fco:surfaceForm "Conradi Transfelt" ;
         fco:refersToEntityAttestation :ea_transfelt .
     ```
   - Statement, with evidence "Bonifatii IX.": the same pattern for the pope, as a
     separate entity.
   - The familiarity "olim fam. Bonifatii IX." is its own claim statement, with that
     whole phrase as evidence (§2.10).
7. **Count before you submit.** List every entity your claims use. Each needs at least one
   mention statement on its own words. In your answer, write "N entities, N with mentions",
   and add any mention that is missing before you submit. Daniel's shapes for §5 fail a
   result without mentions.
8. **The research intent narrows what you look at, never this profile.** An intent like
   "only the benefices" still gets mentions for every entity those claims use.

---

<!-- The profile, unchanged: HisQu/Ontology-Development, branch core, commit 5fbe063
     (27 Nov 2026), file src/guide/extraction.md. Refreshed only from a new commit of
     that file, never edited here. -->

# Extraction profile for the Repertorium Germanicum

This profile says what is extracted from an RG entry, how it is read, which spans are
quoted, what is not extracted, and what may be *added* from outside the text. It is
written for people and for any extractor (a historian annotating by hand, the DMW, a
script); nothing in it depends on one tool. It complements the historians' annotation
guidelines (`~/ontodev-main/files/guidelines/rg_annotation_guidelines.md`), which define
the terms; this profile defines what becomes a claim.

**What goes where** *(decision, 2026-11-27)*: everything about extraction lives here: how
the RG writes something (cues, abbreviations, word order), which span to quote, what to
leave out. The ontology (FCO, RGO) says only what its terms mean and how a statement is
*interpreted* (e.g. that "olim" does not imply death, in `rgo:FamiliarState`); it does not
reconstruct the syntax of the RG.

**Where an extractor looks**, in this order:
1. this profile, for what to extract and how to read the register;
2. the definitions, examples and scope notes of the FCO/RGO terms, for what a term means;
3. the worked fixtures in `src/ontology/mockup/` (listed in `xd.toml`), for complete
   examples: RG III 01482, RG VI 02029, RG V 01099 / 05146 and RG III 00366
   (`rgi_transfelt.ttl`), RG II 07996;
4. the shapes in `src/shapes/extraction-shapes.ttl`, which check the rules marked
   *(checked)* below: `uv run --no-project --with pyshacl python src/shapes/run_shapes.py
   <data.ttl>`.

The profile is versioned with the ontology: this version fits **fco 0.8.1, rgo 0.11.0**.

Each rule names its origin (decision, CQ, or historians' ontology) so it can be revisited.
Open points that need a historian are tracked in `docs/caveats.md` and
`src/evaluation/open-questions.md`.

## 1. Three kinds of content

Everything we encode is one of three kinds. They must stay distinguishable in the data.

| Kind | What it is | How it is encoded |
|---|---|---|
| **Stated** | What the regest text says, read with the RG's abbreviation conventions | `fco:Factoid` from an extraction run (`rgo:content-extraction`) |
| **Inferred** | Concluded from other claims, without knowledge from outside the vita | `fco:Assertion` (not a factoid), interpretation type `rgo:claim-inference`, premises via `prov:wasDerivedFrom` |
| **Added** | Domain knowledge the text does not contain | Never a factoid. Must be visibly marked as added, not deduced from the text |

**Rule 1.1: Do not assume.** If the text does not say it, it is not a factoid, even when
every historian would agree it is true. *(Decision, 2026-10-14)*

**Rule 1.2: Additions must look like additions.** Where we enrich the data with domain
knowledge, it must be obvious that the content was *added* using knowledge that is not in
the text, in the way that "the text does not talk of the pope" (the grantor of a grace is
known from the volume and pontificate, not from the regest). *(Decision, 2026-10-14)*
*Open:* the current criteria vocabulary has `rgo:prosopographical-inference` (external
prosopographical knowledge) but no criterion for general domain knowledge (e.g. canon law,
curial administration). Whether to add one is undecided.

**Rule 1.3: Inferences are not factoids.** Conclusions drawn from several claims are
`fco:Assertion` nodes, e.g. "the annate of /2 was paid for the benefice of /1" (RG III 01482).
CQ D.9 asks exactly for these: a provision does not state that the provisee held the office
from that date; any such holding is inferred. *(RG III 01482; CQ D.9 comment)*

**Rule 1.4: Possible worlds are not inferences.** An *inference* is warranted by its
premises: it holds unless something defeats it. Some statements are instead true only in a
**possible world**: a world in which certain **conditions** hold. The conditions are
*assumed*, not claimed; the statement stands or falls with them. Inferences and statements
in a possible world must be distinguishable in the data, and the conditions of a world
must be explicit. Example: that Johannes Zadelman actually held the treasurership of
St Gangolf (RG III 01482) is not an inference. It is true in a world in which, for
instance, the 1414 annate was paid for the treasurership and his title was enforced; the
regesta give him only a title, and the annate does not name the benefice.
*(Decision, 2026-10-14; "scenario" was rejected as the term.)*
*Open:* how possible worlds and their conditions are encoded; not to be implemented now
(idea and sketch in `docs/idea.md`, "Possible worlds"). Until then, RG III 01482 keeps
encoding the holding as an inference.

## 2. General rules

**Rule 2.1: S-register provisions are granted.** "de prov." with an S Fundstelle is a
granted grace, not a mere request: extract a `rgo:ProvisionEvent`. *(Decision)*

**Rule 2.2: No grantor on the act.** Do not add the pope as participant of a grant. The
grantor follows from the volume/pontificate (see Rule 1.2). *(Decision)*

**Rule 2.3: Attributes after coordinated names.** In a head like
"*A et B presb. X dioc. …*", the RG does not tell whether a trailing attribute (order,
diocese, office title) belongs to both persons or only to the last one. Usually it applies to
both, but this is a reading, not a fact. Extract **one factoid per person**, so that each can
be rejected on its own, and ask a historian. *(Annotation of RG VI 02029)*

**Rule 2.4: Diocese after an order or "cler.".** "*presb. Spiren. dioc.*" states the order
together with a diocese. According to the historians' ontology (editorial note on
*Priester*), this is the diocese of incardination, not necessarily the person's residence or
place of office. It is **not** the birthplace either (Nico on CQ B.6: without "natus" or
similar, origin is not birth). Extract the diocese as stated, attached to the order claim;
do not turn it into a birthplace, residence, or "origin" claim. *(Historians' ontology; CQ B.6)*

**Rule 2.5: Benefice values.** The value in brackets after a benefice ("*(8 m. arg.)*") is
the stated estimated annual income. Extract it per attestation as amount + currency, exactly
as stated. Do not convert currencies and do not resolve an unspecific abbreviation ("fl.",
"m.") to a specific kind of coin or mark. Different regests may name different values for
the same benefice; CQ C.10 asks for all of them. *(Historians' ontology: Pfründenschätzwert;
CQ C.10, C.5)*

**Rule 2.5b: Joint values ("insimul").** "*(insimul 6 m. arg.)*" after a list of
benefices is one value for all of them together. Extract one `rgo:JointBeneficeValueState`
with `rgo:jointlyValuedBenefice` for each benefice the value covers and `rgo:estimatedValue`
as stated (Rule 2.5). Do not give any single benefice this value and do not divide it.
The value covers the benefices of the list it closes; in a non-obstance clause that is the
clause's list (Rule 4.4). *(checked: at least two benefices)* *(RG V 01099; user,
2026-11-27)*

**Rule 2.5a: Labels a historian understands.** Every label we write (of an entity, event,
state, activity, or vocabulary term) must be precise and comprehensible to a historian
without the IRI or the TTL. Use the qualification the text gives and the name the field
uses: "*8 m. arg.*" is "8 Mark Silber", not "8 Mark"; the currency "*fl.*" is "Floriner
Gulden", not "Gulden". Do not make a label more precise than the text (Rule 2.5): an
unqualified "*m.*" stays "Mark". Do not repeat the class in the label ("Pfarrkirche … als
Pfründe"); the type says what it is. Write every label in German and English; the viewer
marks a label that exists only in another language. *(Decision, 2026-10-24)*

**Rule 2.6: Litigation.** For "*qui litig. sup. ea contra N.*":
- Extract a lawsuit over the benefice with both named parties.
- Use the general role "party to the suit" (plaintiff *or* defendant). Assign the specific
  role plaintiff or defendant only when the text states it. In RG VI 02029 it does not:
  "*contra*" gives the direction of the regest's sentence, not who opened the case. The
  historians' ontology avoids the distinction for exactly this reason.
- Both levels must be expressible: CQ C.15 ("who takes part, in which role") is answered
  with the specific role where the text gives it, and with the general role otherwise.
  This is not a contradiction with the historians' ontology, but a need for one more level
  of abstraction (a general party role above plaintiff and defendant).
- Do not infer an outcome. "litig." may resolve to *litigavit* or *litigat*: the text does
  not say whether the suit is still pending or how it ended.
*(Historians' ontology: Gerichtsprozess; CQ C.15; decision, 2026-10-14)*

**Rule 2.7: Resignations.** "*vac. … p. res. N.*" states that the benefice is vacant
through N.'s resignation. It does **not** state what N. gave up: a holding, a title, or
only a disputed claim. Until the open question in `docs/caveats.md` ("What does a
resignation give up?") is settled, do not assert which of N.'s benefice relations the
resignation ends. *(Decision, 2026-10-14)*

**Rule 2.8: Coreference.** Short repeated names ("*Johannis*", "*Henrici*" after a full
name in the head), "*d.*" (dictus), and pronouns ("*ea*") are coreferent mentions of the
earlier mention; they do not introduce new persons or benefices. A **new** person with the
same first name (e.g. "*Johannis Fabri*") is not coreferent. *(Annotation of RG VI 02029)*

**Rule 2.9: Source-associated dates are not content dates.** A regest ends with one or
more register entries, each written as a date followed by its Fundstelle:
"*25. mart. 37 S 344 239vs, 5. apr. 1437 S 333 271v*" (RG V 01099) names two entries, each
with its own date. Store each date once, on the Fundstelle it belongs to
(`rgo:CurialUnitOfTransmission`, linked from the regest with `rgo:hasLocationInArchive`),
so that the pairing is kept. Only a date without a Fundstelle goes on the regest.
*(checked, as a warning; decision, 2026-11-27)* The date is a date record:
`fcx:dateRecord` to a `time:GeneralDateTimeDescription` with `fcx:originalExpression`,
`fcx:dateRole` (`rgo:terminal-date`; `rgo:expedition-date` for "exped.") and
`time:hasTRS fcx:julianCalendar`. `fcx:statedDate` is only for Gregorian-compatible
values, so not for the RG. Store no Gregorian conversion.
Factoids retrieve it through `fco:hasSource`; do not copy it onto factoids, events,
or states. It provides temporal orientation for source reading, not a historical
guarantee: charters can be predated and dates conflated during regest compilation.
Do not automatically infer contemporaneity, temporal proximity, durations,
start/end bounds, or initiating/terminating events from it.

For "Henricus de Bocholdia et uxor Maria, L 128 14.10.1431", extract the marriage
claim and the source-associated date only. Do not add a wedding or a claim that
the marriage held on, began before, or ended after that date.

Explicit temporal wording or an established documentary convention may license
content dating on the factoid (`fcx:contentDate` only for an unambiguous target
and relationship). For a convention-based reading, document the convention,
the evidence for its applicability, and the responsible interpretation activity.
A terminal date alone does not activate such a convention automatically.
Possible predating concerns historical credibility; it does not erase temporal
meaning conveyed by wording, formulae, or layout. Distinguish an event occurring on a date from
a state holding on a date; do not resolve ambiguous wording without documenting
the reading. A bound must identify what it constrains. Further researcher
interpretations require their own assertion, premises, and provenance and are
not generated by extraction. Neither an explicit date nor a validated reading
certifies historical truth. A date with month precision means at some time in
that month, not throughout it; an explicit throughout-interval claim needs a
structured qualification. Preserve the original expression and calendar. Use
EDTF for Gregorian-compatible values; non-Gregorian dates require a structured
description, not EDTF with an overriding calendar triple. Do not add `~` merely
because historical credibility is uncertain. See the
[worked profile](../../docs/examples/temporal-review/README.md).
*(Decision, 2026-10-23; CQ Manager E.3, #63, #90, #97; see
[framework and CQ audit](../../docs/claims-and-temporal-interpretation.md).)*

**Rule 2.10: "olim".** "*olim fam. Bonifatii IX.*" states a familiarity some time before
the regest. Extract the familiarity (`rgo:FamiliarState`) and keep "olim" in the quoted
span; do not extract the person's death, an end date or a vacancy from "olim" alone.
*(Historian, 2026-11-26; RG V 01099)*

**Rule 2.11: Churches, places and dioceses.** A church or other institution is named by its
patron saint and its place as written, "*s. Benedicti Erfford.*"; its kind ("*par. eccl.*",
"*colleg. eccl.*") is its class, not part of its label (Rule 2.5a). The institution is
`rgo:locatedIn` the place ("*Erfford.*") and belongs to the diocese (`rgo:inDiocese`
"*Magunt. dioc.*"). Only where the text names a place without an institution does the
place carry the diocese; where it names neither, the benefice does
(`rgo:inDiocese`). A diocese that closes a list ("*… Erfforden., … Sultzen. Magunt.
dioc.*") belongs to every item of the list. *(User, 2026-11-27; RG II 07996, RG V 01099)*

**Rule 2.12: Altars.** "*vicar. ad alt. s. Juliane in colleg. eccl. b. Marie Erfforden.*"
names three things: the benefice (the vicarage), the altar foundation it is attached to
(`rgo:Altar`, with its patrocinium) and the institution the altar lies in
(`rgo:withinInstitution`). An altar in the historians' sense (Altar_Institution) is the
endowed foundation, not the piece of furniture. *(RG V 01099, RG II 07996; historians'
ontology, Altar_Institution)*

## 3. Office titles and the curial office

**Rule 3.1:** In RG VI 02029, "*litt. ap. abbrev.*" (abbreviator of apostolic letters) is
in the text: extract the title as stated, for the person(s) it belongs to (Rule 2.3). That
this title is a **curial office**, or that its holder worked at the papal chancery, is not
explicitly in the regest. It is domain knowledge. If we add it, it must be marked as added
(Rule 1.2), not extracted. *(Decision, 2026-10-14)*

**Rule 3.2: Office and benefice are two things.** "*rect. par. eccl. s. Benedicti*"
names an office (`rgo:EcclesiasticalOffice`, here `rgo:parishRector`) carried by a
benefice (`rgo:hasOffice`); the benefice is attached to its institution. The person holds
the benefice (`fco:inRole` the benefice in an `rgo:BeneficeHoldingState`). A see is a
benefice too: "*aep. Magunt.*" is an archbishopric (`rgo:hasOffice rgo:archbishop`,
`rgo:inDiocese`) held by Johannes. An office the text names without any benefice is the
role of the participation itself, in an `fco:State`.
Which office words map to which office, and the open readings (Pleban, the kinds of vicar),
are in `src/evaluation/open-questions.md` (OQ-7 to OQ-9). *(rgo 0.9.0; RG II 07996)*

## 4. Participations and roles

**Rule 4.1: Every person in a claim is attached by a participation.** A factoid
links to an event/state description whose participants are expressed through
`fco:hasParticipation`. This makes the described roles and their source backing
traceable. It does not quote or scope RDF triples: reifying a relationship as a
state with participations is different from reifying the propositions about it.
Changing the factoid's status to rejected neither removes those triples nor
retracts their entailments. Applications must explicitly filter rejected readings
and their dependent views; independent evidence must remain available. Formal
truth-neutral assertion scope for the production store remains an unmet
acceptance criterion. The executable example demonstrates a limited reified
profile, not a migration or proof for the existing store.
*(Decision clarified after review, 2026-10-23.)*

**Rule 4.2: The participation states the capacity.** The role on a participation says in
what capacity the person is part of the claim. In a state between several persons, the
state carries what the relation is and the participations carry the positions in it, as in
a marriage: the state carries `rgo:maritalStatus rgo:married`, the participations carry
husband and wife. A participation without a role is a gap in the vocabulary, not a sign
that the role is superfluous; it is not fixed by loosening the role requirement of
`fco:Participation`. *(Decision, 2026-10-14)*

**Rule 4.3: In a one-person status state, the status is the role.** For an order,
the clerical status, or the marital status of a single person, the status is stated once,
as the role of the participation: "presb." gives `fco:inRole rgo:priest` on the
participation of an `rgo:OrdinationState`; "cler." gives `fco:inRole rgo:cleric`; "non
coniugatus" gives `fco:inRole rgo:unmarried`. It is not repeated as a value on the state,
so the two cannot drift apart. A named diocese stays on the state (`rgo:incardinatedIn`).
*(Decision, 2026-10-23; replaces the value properties `rgo:holyOrder` and
`rgo:ecclesiasticalStatus` and the proposed `rgo:statusHolder`.)*

**Rule 4.4: Clauses are read as a whole.** A clause that governs several objects (e.g. a
non-obstance clause, "*n. o. A, B, C*") gets one reading: an annotation whose body is the
clause and whose target spans the whole clause, from its cue ("*n. o.*") to the end of its
last object. The factoids for the objects target only their own words and are
`prov:wasDerivedFrom` the reading, because the clause is what makes the objects read as
they do. The reading is reviewed on its own; rejecting it calls its sub-claims into
question. *(RG III 01482/1, commit 7057be1)*

## 5. Entities: mentions, attestations, evidence sets

**Rule 5.1: One mention per occurrence, and the span is the name.** Every occurrence of an
entity in the text is an `fco:ExplicitMention` with the exact words (`fco:surfaceForm`, a
quote and position selector on the fragment). The span is the name or the naming phrase of
that entity only: in "*Conradi Transfelt olim fam. Bonifatii IX.*" the mentions are
"*Conradi Transfelt*" and "*Bonifatii IX.*"; the relation between them is the claim's
evidence, not a mention. A benefice or institution phrase may contain the mentions of its
parts ("*vicar. ad alt. s. Juliani in eccl. b. Marie*" contains the altar and the church).
Every entity that takes part in a claim has at least one mention. *(checked: every
participating actor is attested; every attestation has a mention; a person's span holds no
other person)* *(DMW run on RG V 01099, 2026-11-26)*

**Rule 5.2: 1. Konsolidierungsschritt: one attestation per entity and vita.** The mentions of
one entity within one petitioner vita are bundled in one `fco:EntityAttestation`
(`fco:refersToEntityAttestation`), with the vita as its coherence context
(`fco:hasCoherenceContext`). Short names, "*d.*" and pronouns are mentions of the same
attestation (Rule 2.8). *(checked)* *(FCO 0.8.1, scope note of fco:EntityAttestation)*

**Rule 5.3: 2. Konsolidierungsschritt: evidence sets across vitae.** Attestations of the same
entity from **different** vitae are bundled in one `fco:EntityEvidenceSet`
(`fco:hasEvidenceAttestation`). Two attestations of one vita in an evidence set mean that
step 1 was missed. *(checked, as a warning)* *(FCO 0.8.1, scope note of
fco:EntityEvidenceSet)*

**Rule 5.4: Identification is not extraction.** Linking an evidence set to a canonical or
external entity (`fco:EntityIdentificationAssertion`, `fco:identifiedWith`) is a later,
attributed step, never part of extracting one entry.

## 6. Nested acts: mandate, confirmation, conferral, exchange, collation

*(Decision, 2026-11-27, rgo 0.11.0; worked example: the fixture of RG II 07996, tests
TF-mandate-confirms, TF-delegated-power, TF-exchange-*, TF-collation-vacancy,
TF-nonobstance-scope.)* One regest can name several acts inside each other. Extract the
outermost act as the claim and the inner acts as its content; do not flatten them into
side-by-side claims.

**Rule 6.1: "m." before a grant is a mandate.** "*m. conf. …*" gives an
`rgo:MandateEvent` (the claim: one factoid, target from "*m.*" to the end of the last
non-obstance) with the petitioner in the role `rgo:petitioner`, and the ordered act as
`rgo:mandatedAct`. The ordered act gets no factoid of its own: that it was carried out is
not in the text. An executor is attached only when named.

**Rule 6.2: "conf." is a confirmation of what follows.** "*conf. prov. …*" gives an
`rgo:ConfirmationEvent` that `rgo:confirms` the following act (here the provision).

**Rule 6.3: "prov. fact. a X" names the conferrer.** "*prov. fact. a Lodovico …*" gives a
conferral with X in the role `rgo:conferrer`. If X is not the pope (a provost, a
bishop, a chapter), the act is an `rgo:BeneficeConferralEvent`, never an
`rgo:ProvisionEvent` (which is papal and disjoint from `rgo:CollationEvent`). Grantee and
benefice are attached only when the text names them (open: OQ-11, OQ-12).

**Rule 6.4: "hab. pot. a Y" is delegated authority.** "*hab. pot. a Johanne aep.
Magunt.*" (habens potestatem) after a person X gives an `rgo:DelegatedAuthorityState`
with X as `rgo:delegate` and Y as `rgo:delegator`; the act X performs acknowledges it
(`fco:acknowledges`). Y is *not* a participant of X's act. Y's title ("*aep. Magunt.*")
is a holding of its own (rule 3.2).

**Rule 6.5: "perm. causa inter A et B de …" is an exchange as the reason.** It gives an
`rgo:BeneficeExchangeEvent` with A and B in the role `rgo:exchangeParty` and each benefice
after "*de*" (and "*et de*") as `rgo:exchangedBenefice`; the act it qualifies (here the
confirmation) links to it with `rgo:onAccountOf`. "*ipsum*" is the petitioner. Do not
infer who gave which benefice: only where the text ties a benefice to a party (e.g. a
parenthesis "*(Conrado coll. …)*") does the exchange acknowledge that party's title. For
the other benefices assert no holding, title or participation of either party.

**Rule 6.6: "X coll." is a collation to X.** "*Conrado coll. post o. Conradi Ossenfurt*"
gives an `rgo:CollationEvent` (its own factoid: the text states it) with X in the role of
the benefice, `fco:initiates` X's `rgo:BeneficeTitleState`, and `fco:acknowledges` the
`rgo:VacancyEvent` ("*post o.*" = `rgo:vacancy-by-death`, the deceased in the role of the
benefice). No collator is invented.

**Rule 6.7: A non-obstance after nested acts belongs to the outermost act.** The
"*n. o. …*" at the end of a mandate is `rgo:hasLegalClause` of the mandate, not of the
confirmation, the conferral or the exchange (owner's reading of RG II 07996).

## 7. Case notes

### RG VI 02029

> Henricus Sc(h)ulteti (Scultetus) et Johannes Pfluger presb. Spiren. dioc. litt. ap.
> abbrev.: de prov. Johannis sup. par. eccl. in Womszheim Spiren. dioc. (8 m. arg. ) vac.
> p. o. Johannis Fabri ac p. res. Henrici , qui litig. sup. ea contra Friderichum Honneken
> presb. Spiren. dioc. 12. oct. 1454 S 475 38rs.

| Text | Extract? | Note |
|---|---|---|
| Henricus, Johannes in the head | yes | joint petitioners; one attestation each |
| presb. Spiren. dioc. | yes, per person | order + diocese (Rules 2.3, 2.4); person by participation, role still open (Rule 4.2) |
| litt. ap. abbrev. | yes, the title, per person | "curial office" only as an addition (Rule 3.1) |
| de prov. Johannis | yes | provision to Johannes only; Henricus is a petitioner but not the grantee |
| par. eccl. in Womszheim Spiren. dioc. | yes | benefice, institution, place, diocese |
| (8 m. arg.) | yes | value of the parish church, as stated (Rule 2.5) |
| vac. p. o. Johannis Fabri | yes | vacancy by death; Fabri is a new person |
| ac p. res. Henrici | yes | vacancy by resignation; not what it ends (Rule 2.7) |
| qui litig. sup. ea contra Friderichum Honneken | yes | lawsuit; both as "party to the suit", not plaintiff/defendant; no outcome (Rule 2.6) |
| Honneken presb. Spiren. dioc. | yes | order + diocese for Honneken |
| that Henricus won or held the church | **no** | not stated |
| that Johannes obtained possession | **no** | at most an inference (Rule 1.3) |
| the pope as grantor | **no** | Rule 2.2 |

### RG V 01099, regest 1

> de vicar. ad alt. s. Juliane in colleg. eccl. b. Marie Erfforden. Magunt. dioc. (4 m. arg.)
> vac. p.o. Conradi Transfelt olim fam. Bonifatii [IX.]; n.o. par. eccl. s. Andree
> Erfforden., vicar. in par. eccl. s. Egidii Erfforden. et can. et preb. eccl. s. Petri
> Sultzen. Magunt. dioc. (insimul 6 m. arg.) 25. mart. 37 S 344 239vs, 5. apr. 1437 S 333 271v.

| Text | Extract? | Note |
|---|---|---|
| vicar. ad alt. s. Juliane in colleg. eccl. b. Marie Erfforden. | yes | vicarage, attached to the altar; the altar lies in the Kollegiatstift (Rule 2.12) |
| Magunt. dioc. | yes | the diocese of every institution before it (Rule 2.11) |
| (4 m. arg.) | yes | value of the vicarage (Rule 2.5) |
| Conradi Transfelt, Bonifatii [IX.] | yes, two mentions | each person its own span (Rule 5.1) |
| olim fam. | yes | familiarity, "olim" kept; no death (Rule 2.10) |
| n.o. par. eccl. …, vicar. …, can. et preb. … | yes | one clause reading, three benefices (Rule 4.4) |
| (insimul 6 m. arg.) | yes | one joint value for the three (Rule 2.5b) |
| 25. mart. 37 S 344 239vs | yes | the date on its Fundstelle (Rule 2.9) |
| 5. apr. 1437 S 333 271v | yes | the date on its Fundstelle (Rule 2.9) |
| that Transfelt is dead | **no** | "vac. p.o." states the vacancy by death; "olim" adds nothing (Rule 2.10) |
