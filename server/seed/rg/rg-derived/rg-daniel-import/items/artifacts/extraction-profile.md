<!-- dmw-artifact/1 -->
<!-- item_id: 01a22fd1-2344-7052-b2ba-9f2afab367d7 -->
<!-- name: Extraction profile for the Repertorium Germanicum -->
<!-- description: The extraction profile for the RG, HisQu/Ontology-Development `src/guide/extraction.md`, unchanged, pinned by commit: what an extraction takes from an entry, and how. -->
<!-- media_type: text/markdown -->
<!-- schema: markdown -->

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
reconstruct the syntax of the RG. The register forms (abbreviations and formulas) and the
term each one names are in the lexicon `src/guide/rg-lexicon.tsv` (Rule 2.18); the ontology
keeps only unabbreviated Latin, German and English labels.

**Where an extractor looks**, in this order:
1. this profile and its lexicon (`src/guide/rg-lexicon.tsv`), for what to extract and how
   to read the register;
2. the definitions, examples and scope notes of the FCO/RGO terms, for what a term means;
3. the worked fixtures in `src/ontology/mockup/`. Complete vitae: RG III 01482 and
   RG VI 02029 (the DMW shows both to its extractor as worked vitae). Partial, for the
   rules they cover: RG II 07996 (offices, Rule 3.2; nested acts, section 6; the date
   and the Fundstelle as one source citation, Rule 2.9), RG IV 00045 (an implicit mention, "*uxor*", Rule 5.1), RG IX
   01338/4 (a lawsuit with plaintiff and defendant, Rule 4.8) and
   `rgi_transfelt.ttl` (RG V 01099 / 05146, RG III 00366: patrocinia, name variants,
   familiars, expectancy, degrees, institution kinds, joint values, altars, dioceses,
   source citations, and of RG V 01099/1 the provision, value and non-obstance clause
   with its reading, Rule 4.4; not its vacancy; its strings are excerpts from the
   Transfelt working paper, not the DHI print, see its header) and
   `rgi_marital.ttl` (RG IX 05258, RG I 02811/5: marital status, Rules 4.2 and 4.3).
   `rgi_instances.ttl` holds the shared reference data (module versions, agents, the RG as a
   bibliographic object, periods of authority) and short real examples (RG IV 02985, RG IX
   00006, RG III 00258, RG VI 03184, RG VI 04733); `rgi_constructed.ttl` holds three
   constructed illustrations on real texts (RG IX 00109: competing readings, adjudication,
   identification; RG IV 06680: an identity split; RG II 00065: a mention given to another
   entity, Rule 5.10), whose runs, reviews and identifications
   are invented: they show the model, they are not extraction results;
   `rgi_RG_IX_00185.ttl` is the worked example of a papal mandate to provide ("*m. prov.*",
   Rules 6.1 and 6.8);
   `rgi_crossvita.ttl` holds the identifications across vitae (the benefice S3-010, its
   altar, its church and Conrad Dransfelt/Transfelt; Rule 5.3);
4. the shapes in `src/shapes/extraction-shapes.ttl`, which check the rules marked
   *(checked)* below: `uv run --no-project --with pyshacl python src/shapes/run_shapes.py
   <data.ttl>`.

The profile is versioned with the ontology: this version fits **fco 0.12.1, fcx 0.6.0, rgo 0.17.1**.
An encoding names the version it followed as `src/guide/extraction.md@<commit>` (Rule 8.1).

**Fixtures follow this profile.** Every fixture encodes what it encodes by the current
profile and model (RG IX 00185, once a provisional `rgx:` profile, was re-encoded by P-28). A change of a rule or a term
migrates all fixtures in the same change, as the date records (fcx 0.2.0) and the order
roles (Rule 4.3) did; a fixture may leave things out, never encode them the old way. The
only exemption is named where it is decided: the treasurership holding of RG III 01482
stays an inference until Rule 1.4 is implemented. When a migration changes RG III 01482
or RG VI 02029, `docs/dmw-feedback.md` asks the DMW to re-pin its copies.
*(Decision, project practice since 2026-10-08; R-8 of the audit of 2026-11-30)*

Each rule names its origin (decision, CQ, or historians' ontology) so it can be revisited.
Open points that need a historian are tracked in `docs/caveats.md` and
`src/evaluation/open-questions.md`.

## 1. Three kinds of content

Everything we encode is one of three kinds. They must stay distinguishable in the data.

| Kind | What it is | How it is encoded |
|---|---|---|
| **Stated** | What the regest text says, read with the RG's abbreviation conventions | `fco:Factoid` from an extraction run (`fcx:content-extraction`) |
| **Inferred** | Concluded from other claims, without knowledge from outside the vita | `fco:Assertion` (not a factoid) from an inference act (not an extraction run), interpretation type `fcx:claim-inference`, premises via `prov:wasDerivedFrom` |
| **Added** | Domain knowledge the text does not contain | Never a factoid. Must be visibly marked as added, not deduced from the text |

**Rule 1.1: Do not assume.** If the text does not say it, it is not a factoid, even when
every historian would agree it is true. *(Decision, 2026-10-14)*

**Rule 1.2: Additions must look like additions.** Where we enrich the data with domain
knowledge, it must be obvious that the content was *added* using knowledge that is not in
the text, in the way that "the text does not talk of the pope" (the grantor of a grace is
known from the volume section, not from the regest; Rule 2.2). *(Decision, 2026-10-14)*
*Open:* the current criteria vocabulary has `fcx:prosopographical-inference` (external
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

**Rule 1.5: Entailments are generated, not written.** Whoever writes the data (a
historian, the DMW, a script, a hand-written fixture) states the most specific class of
each node and the primitive links: `fco:hasSource` on every mention, attestation and
factoid, the structure of the vita, and the content of each claim. Never write what the
ontology derives from these:
- a class that follows from another stated class (`fco:Mention` beside
  `fco:ExplicitMention`, `rgo:BeneficeConferralEvent` beside `rgo:ProvisionEvent`,
  `prov:Entity` beside `fco:Factoid`);
- `fco:hasCoherenceContext` (it follows from `fco:hasSource`, Rule 5.2);
- `prov:wasDerivedFrom` to the fragment that `fco:hasSource` already names;
- `rgo:hasSpouse` (it follows from a validated marriage);
- `rgo:hasLocationInArchive` on a regest (it follows from its source citations, Rule 2.9);
- `fco:usesEntityEvidenceSet`, except to name the successor after an identity split (it
  follows from the claim's content, Rule 5.7);
- `fcx:hasStatus` (it follows from the adjudications, Rule 2.17).

The closure build generates all of them: `src/tools/closure.py` applies OWL 2 RL to the
modules and the data, plus the rules in `src/rules/`, and writes what follows, and only
that, to the **derived graph** (`build/closure/derived.trig`, graph
`<https://hisqu.de/rgi/graph/derived>`; per input file `<file>.derived.ttl`). Derived
triples are never put into the files or the graph of the recorded data: what a source, a
run or a reviewer said and what merely follows from it stay apart, and the derived graph
can be deleted and generated again at any time. Everything that does not reason loads the
recorded data and the derived graph: a plain triple store, the viewer, an export. A store
whose default graph is the union of its graphs answers the same queries as before.
*(Decision of the ontology owner, 2026-12-04.)* Links that the ontology does not derive (`fco:evidencesEntity`,
`prov:wasDerivedFrom` between fragments) are still written; `fco:hasAssertion` was
removed (fco 0.11.0) and is not written at all. When a rule in `src/rules/` comes to derive
one of them,
it joins the list above. These entailments are not the inferences of Rule 1.3: an
inference is a claim with premises (`fco:Assertion`); an entailment says nothing the
data do not already say. *(checked: test NEG-restated-entailment on the fixtures)*
*(Decision, 2026-12-01: audit finding Q-01; design log 2026-11-27, "fixtures that assert
less")*

## 2. General rules

**Rule 2.1: S-register provisions are granted.** "de prov." with an S Fundstelle is a
granted grace, not a mere request: extract a `rgo:ProvisionEvent` (a `rgo:GraceEvent`) with the provided
person as `rgo:grantee`, if its object is a benefice (Rule 3.3). *(Decision)*
The RG often leaves out "prov.": a bare "*de* <benefice> … *vac. p. …*" with an S
Fundstelle is the same supplication ("*de vicar. ad alt. s. Juliane … vac. p.o. Conradi
Transfelt*", RG V 01099/1). In RG IV and V it is about as frequent as "*de (nova) prov.*"
(S items with the short form: RG IV 4,543, RG V 1,621; items with "*de (nova) prov.*":
1,762 and 1,702; count over the DHI XML, 2026-12-03, audit plan P-48).
The grantee's participation (`rgo:grantee`, Rule 4.5) in the provision that concerns the
benefice (`rgo:concernsBenefice`) is the title the provision gives (ius ad rem). Do not add an `rgo:BeneficeTitleState` or `fco:initiates` for it
unless another act in the entry refers to that title (as the exchange does in Rule 6.5)
or a claim asserts the title on its own; then the conferral `fco:initiates` it. The same
holds for every conferral (Rule 6.6). *(checked)*
*(Decision, 2026-10-23, `docs/claims-and-temporal-interpretation.md`, "Event-state
relations and redundancy"; applied to the fixtures 2026-11-30)*

**Rule 2.2: No grantor on the act; it follows from the volume section.** Do not add the
pope as participant of a grant. The grantor is the authority of the section of the RG
volume the vita stands in: `rgo:coversPeriod` on the volume where it has one authority
(RG I, IV–X), on the section (`rgo:VolumeSection`) in RG II and III. Link every vita of
RG II and III to its section (`frbr:partOf`) by its number (`rgo:vitaNumber` within
`rgo:firstVitaNumber`–`rgo:lastVitaNumber`), never by a date. Query:
`?vita frbr:partOf* ?u . ?u rgo:coversPeriod ?authority`.
In RG III the section of John XXIII also holds letters dated under
Alexander V and expedited under John XXIII (RG III 00258/1, 7 Feb. 1410); from 30 May 1415
to 10 Nov. 1417 the Council of Constance is the authority (`rgi:Authority_Council_of_Constance`,
an `rgo:AuthorityPeriod` but no `rgo:Pontificate`). No grace is granted during a vacancy
(*Ne Romani*). Cameral records (genre: IE, annates, obligations) list payments, not graces,
and get no grantor. A date outside the authority's period (`rgo:periodStart`,
`rgo:periodEnd`) is flagged by a check query (test P42-date-outside-authority), not
corrected. Where the text names a conceding pope ("*a fel. rec. Alexandro V. conc.*"), the
earlier concession is extracted as a subordinate grant with that pope as a stated
participant (Rule 1.1: the text names him). The lord of a familiarity the regest registers
without naming him ("*fit fam.*", RG III 00366/1) is found the same way: the `rgo:FamiliarState`
has only the familiar's participation, no `rgo:familiaHead` (OQ-1, settled from the sources
2026-12-04: all nine "*fit fam(iliaris)*" of RG I–X stand in papal registers, five with
"*pape*"; test TF-familiar-of-reigning-pope). *(Decision; refined by P-42, 2026-12-03: historians'
answer Q1; evidence: in RG III 2167 of 2177 dated vitae have all dates in their own
section's period, and the ten others are expedited earlier grants or council items)*

**Rule 2.3: Attributes after coordinated names.** In a head like
"*A et B presb. X dioc. …*", the RG does not tell whether a trailing attribute (order,
diocese, office title) belongs to both persons or only to the last one. Usually it applies to
both, but this is a reading, not a fact. Extract **one factoid per person**, so that each can
be rejected on its own, and ask a historian. *(Annotation of RG VI 02029)*

**Rule 2.4: Diocese after an order or "cler.".** "*presb. Spiren. dioc.*" states the order
together with a diocese. According to the historians' ontology (editorial note on
*Priester*), this is the diocese of incardination, not necessarily the person's residence or
place of office. It is **not** the birthplace either (a historian on CQ B.6: without "natus" or
similar, origin is not birth). Extract the diocese as stated, attached to the order claim;
do not turn it into a birthplace, residence, or "origin" claim. *(Historians' ontology; CQ B.6)*

**Rule 2.5: Benefice values.** The value in brackets after a benefice ("*(8 m. arg.)*") is
the stated estimated annual income. Extract it per attestation as amount + currency, exactly
as stated. Do not convert currencies and do not resolve an unspecific abbreviation ("fl.",
"m.") to a specific kind of coin or mark. Different regests may name different values for
the same benefice; CQ C.10 asks for all of them. *(Historians' ontology: Pfründenschätzwert;
CQ C.10, C.5)*
- **One value, two expressions.** In "*(20 m. arg., = 150 fl. Renen.)*" the first figure is the
  value (`rgo:estimatedValue`); a figure after "=", "*seu*", "*sive*", "*equivalentes*" or
  "*pro val.*" is the same value in another money, attached to the first amount with
  `rgo:equivalentAmount`, in the same factoid. The equivalence is the register's, not the RG
  editors' (their additions stand in square brackets; the Camera's Taxae entries convert
  1 m. arg. = 5 fl. where the supplication for the same benefice gives the marks alone). A
  query thus counts the value once (CQ C.5). The same holds for payments ("*solv. … 63 fl.
  adc. pro val. 84 fl. renen.*") and owed sums.
- **One sum, several denominations.** "*17 fl. et 34 bon.*", "*422 fl. adc. 11 sol. 1 den.*" is
  one sum: one `rgo:MonetaryAmount` with one `rgo:hasAmountPart` per figure, each part with
  one number and one currency; the sum itself has neither, and parts are not nested (checked
  by the shapes). bol./bon. never exceed 75 in the RG: they are the remainder after whole
  florins, not a second payment.
- **Not one value.** Figures joined by "*vel*" ("*(4 vel 5 m. arg.)*") or "*olim … nunc …*"
  are two values: two `rgo:BeneficeValueState`s, each with its own factoid. An exchange rate
  ("*20 patardi pro quolibet fl.*") is not an amount.
- **Denominations.** Use the currency the text names: "*fl.*" `rgo:florin`, "*fl. adc.*"
  `rgo:florinOfCamera`, "*fl. renen.*" `rgo:rhenishFlorin`, "*fl. Ung.*" `rgo:hungarianFlorin`,
  "*duc.*" `rgo:ducat`, "*duc. adc.*" `rgo:ducatOfCamera`, "*m.*" `rgo:mark`, "*m. arg.*"
  `rgo:markSilver`, "*m. a. p.*" `rgo:markSilverPure`, "*l. T. p.*" `rgo:libraTuronensiumParvorum`,
  "*sol.*" `rgo:solidus`, "*den.*" `rgo:denarius`, "*bol.*" and "*bon.*" `rgo:bolendinus`,
  "*karl.*" `rgo:carlenus`, "*gr.*" `rgo:grossus`. A denomination not in this list
  ("*libr. grossorum monete Flandrie*", "*m. monete Lubic.*") becomes a new `rgo:Currency`
  individual; never map it to a near one.
*(RG I–X: 62 value equivalences with "=", none in square brackets; 382 sums "N fl. M bol./bon."
with M ≤ 75; plan P-33, 2026-12-03)*

**Rule 2.5b: Joint values ("insimul").** "*(insimul 6 m. arg.)*" after a list of
benefices is one value for all of them together. Extract one `rgo:JointBeneficeValueState`
with `rgo:jointlyValuedBenefice` for each benefice the value covers and `rgo:estimatedValue`
as stated (Rule 2.5). Do not give any single benefice this value and do not divide it.
The value covers the benefices of the list it closes; in a non-obstance clause that is the
clause's list (Rule 4.4). *(checked: at least two benefices)* *(RG V 01099; user,
2026-11-27)*

**Rule 2.5c: Annate amounts.** The sum paid ("*solv. … pro annata 30 fl.*") is
`rgo:paidAmount` of the `rgo:AnnatePaymentEvent`. The sum the obligor undertakes to pay is
`rgo:obligedAmount` of the `rgo:AnnateObligationEvent`: the annate ("*oblig. sup. annat. 15
fl. adc.*"), a composition ("*composuit ad 200 fl. adc.*") or a residue ("*residuum videlicet
7 fl. et 36 bon. promisit solv.*"); a promise to pay a residue is an obligation of its own.
Never put `rgo:paidAmount` on an obligation: an obligation is not a payment, and the data
become inconsistent. The bracketed figure after the benefice ("*(30 l. Tur. p.)*") stays the
benefice's value (Rule 2.5), not the owed sum: the annate is half the first year's income, so
the two differ ("*15 fl. adc. … (30 l. Tur. p.)*"). In "*sup. annat. pens. ann. 200 fl.*" the
figure is the pension's annual amount, not an owed sum; RGO has no pension term yet. *(RG VIII
02328/1, RG VIII 02652/14, RG IX 03986/2; Diener 1971, p. 348; plan P-33, 2026-12-03)*

**Rule 2.5a: Labels a historian understands.** Every label we write (of an entity, event,
state, activity, or vocabulary term) must be precise and comprehensible to a historian
without the IRI or the TTL. Use the qualification the text gives and the name the field
uses: "*8 m. arg.*" is "8 Mark Silber", not "8 Mark"; the currency "*fl.*" is "Floriner
Gulden", not "Gulden". Do not make a label more precise than the text (Rule 2.5): an
unqualified "*m.*" stays "Mark". Do not repeat the class in the label ("Pfarrkirche … als
Pfründe"); the type says what it is. Write each of these labels in German and English:
the labels of entities (source-near proxies and canonical entities), events, states,
activities (runs, adjudications), source texts (vita, head, register, print), and
vocabulary terms; the viewer marks a label that exists only in another language. A siglum
or a name that reads the same in both languages ("RG III 01482/1", "Reg. Lat. 174, fol.
277v", a person's name, a volume title) needs only one label. The labels of the records
about the text (mentions, attestations, evidence sets, and assertions: factoids,
inferences, identifications) may stay in English: the viewer shows these records by type
and IRI, not by label. *(checked: warning for a label in one language only)* *(Decision,
2026-10-24; scope stated 2026-12-04)*

**Rule 2.5d: Patronage in the brackets.** "*(3 m. arg., de iure patron. laic.)*" says two
things about the benefice: its value (Rule 2.5) and that it is of lay patronage. Extract the
second as an `rgo:LayPatronageState` with `rgo:rightOver` the benefice, quoting
"*de iure patron. laic.*". The patron is not named: add no participation and no patron.
Where a patron is named ("*patronus eccl. b. Marie*"), he takes part in an
`rgo:PatronageState` with `fco:inRole rgo:patron`. "*iur. present.*" is an
`rgo:PresentationRightState`. Acts on the right ("*de reserv.*", "*de transl.*",
"*c. derog. iur. patron.*") are not modelled yet: do not extract them as a state.
"*patr.*" can also be the patriarch. *(rgo 0.13.0; RG V 01928)*

**Rule 2.6: Litigation.** For "*qui litig. sup. ea contra N.*":
- Extract a lawsuit over the benefice with both named parties. A lawsuit is a state
  (`rgo:LitigationState`, since rgo 0.15.0), not an event: it lasts months or years, and the
  RG names it as a standing condition, in "*n. o. lite sup. …*" next to the holdings. The
  claim reaches it with `fco:assertsState`. One state per lawsuit with all its parties, never
  one per party.
- Use the general role "party to the suit" (plaintiff *or* defendant). Assign the specific
  role plaintiff or defendant only when the text states it. In RG VI 02029 it does not:
  "*contra*" gives the direction of the regest's sentence, not who opened the case. The
  historians' ontology avoids the distinction for exactly this reason.
- The text states it with "*actor*" (plaintiff) and "*reus*" (defendant). The RG carries
  these words over from the supplication (Bearbeitungshinweise, p. 47f., quoted in the
  historians' ontology under *provisio si neutri*: "*actor, reus, possessor werden …
  gebracht*"); in the RG Online data they occur in 558 of the 12,645 subentries with
  "*litig.*", 555 of them in volumes VIII-X. "*actor litig. in palat. ap. contra quond.
  Johannem Gernoldi reum*" (RG IX 01338/4) makes the petitioner Fridericus Rubel
  `rgo:plaintiff` and Johannes Gernoldi `rgo:defendant`. A participation never carries
  the general role in addition to a specific one (Rule 4.8).
- Both levels must be expressible: CQ C.18 ("who takes part, in which role"; until 2026-10
  part of C.15) is answered
  with the specific role where the text gives it, and with the general role otherwise.
  This is not a contradiction with the historians' ontology, but a need for one more level
  of abstraction (a general party role above plaintiff and defendant).
- Do not infer an outcome. "litig." may resolve to *litigavit* or *litigat*: the text does
  not say whether the suit is still pending or how it ended.
- Extract the lawsuit only, never a second state of one party's standing in it
  (the former `rgo:BeneficeLitigationState` was removed). Who litigates over which benefice is read
  from the lawsuit: its parties and `rgo:hasLitigationSubject`. What a party cedes
  ("*cessit iuri*", "*cess. iuris*", "*res.*") or another is surrogated into ("*surrog. ad
  ius*") is that party's right in or to the benefice (the papal chancery rules: "*in iure vel
  ad ius … in beneficio*"), that is a holding or a title; Rule 2.7 decides whether it is
  asserted.
- Some wording does say whether a suit is pending: "*lis pendet*", "*lite pendente*",
  "*adhuc litigat*", "*litigat*" written out, and the grants "*prov. si neutri*",
  "*si nulli*" and "*surrog. ad ius*", which are made only while a suit is pending;
  "*olim litig.*" and "*litigavit*" written out say it is over.
  The state node does not say that the suit is pending at the date of the regest. Where
  the text names the act that began or ended it, that act may be linked to the state with
  `fco:initiates` or `fco:terminates`; otherwise the wording stays in the source text. No
  CQ asks for pendency yet, and single procedural acts (citation, sentence) have no term.
*(Historians' ontology: Gerichtsprozess, Provision si neutri, surrogatio ad ius; CQ C.15;
decision, 2026-10-14; plan P-30, 2026-12-03)*

**Rule 2.7: Vacancy grounds name a person, not his relation.** "*vac. … p. res. N.*"
states that the benefice is vacant through N.'s resignation. It does **not** state what
N. gave up: a holding or a title, perhaps only a disputed one (a party gives up its
right, not a standing in the suit: Rule 2.6). Until the open question in
`docs/caveats.md` ("What does a resignation give up?") is settled, do not assert which
of N.'s benefice relations the resignation ends. *(Decision, 2026-10-14)*
The same holds for "*vac. p. o. N.*" (death): it states that the benefice is vacant
through N.'s death, not that N. possessed it. The RG writes the formula also for a
deceased provisee, expectant or litigant who never had possession, and marks either case
only where its source does: "*vac. p.o. Johannis Gochman … cui de eisdem prov. fuit
possessione n. habita*" (RG IX 02329), "*vac. p.o. Bartoldi Ruckershusen (qui eam n.
possidebat)*" (RG V 02902) against "*vac. p. o. Nicolai ultimi possessoris*"
(RG VII 00357). Extract the `rgo:VacancyEvent` with its reason, N. in the role `rgo:predecessor` and the
benefice as `rgo:concernsBenefice` (Rule 4.5); assert no holding or title of N. and no `fco:terminates`. Only where the text
states N.'s possession ("*ultimi possessoris*", "*qui obiit in possessione*") extract that
holding as a claim of its own, which the vacancy may then terminate.
*(checked)* *(RG Online corpus, 2026-11-30; plan P-29)*

**Rule 2.7a: Expected vacancies ("vacat.").** "*vacat.*" (with a full stop) is *vacaturus*:
the benefice will become vacant and is still held when the entry is made (historians'
ontology, benefice status "zukünftig vakant"). "*vac.*" is *vacans*: it has become vacant.
- After a named benefice with a reason ("*de par. eccl. … vacat. p. res. Johannis
  Mensonis*", RG IV 00019): extract an `rgo:VacancyEvent` with its reason
  (`rgo:hasVacancyReason`), the person as `rgo:predecessor` and the benefice
  (`rgo:concernsBenefice`), as for "*vac.*", but
  link it from the act with `rgo:anticipates`, not `fco:acknowledges`, and give it **no**
  factoid of its own: the source does not say that the benefice fell vacant. Assert no
  holding of the named person (Rule 2.7; "*qui eam n. possidet*", RG V 00345).
- Without a reason, in an expectancy or reservation ("*benef. vacat.*", "*dign. vacat.*",
  "*primo vacat.*", "*quovis modo vacat.*"): no vacancy node. It names a benefice that is not
  yet determined; extract the expectancy (`rgo:BeneficeExpectancyState`).
- "*vacat*" without a full stop is rare (17 times in RG I–X). As the finite verb of a clause
  ("*referentes quod … vacat p. resign.*", RG X 07980; "*vacavit et vacat*", RG X 00828) it
  means "is vacant": read it as "*vac.*". Directly after the benefice of a grant ("*de
  capella … vacat p. res. Petri*", RG IV 08854) it cannot be told from a missing full stop:
  encode it as "*vacat.*", which claims less.
A query for vacancies that occurred goes through `fco:acknowledges` or `fco:assertsEvent`; it
must not return expected ones. *(Plan P-32, 2026-11-30; corpus RG I–X: 55,964 "vac." and
4,862 "vacat.", of which only 6 "vacat. p. o.")*

**Rule 2.8: Coreference.** A mention whose referent is fixed only through an earlier
mention in the same vita is an `fco:CoreferentMention` with `fco:hasAntecedent` to that
mention: short repeated names and designations that do not identify the entity by
themselves ("*Johannis*", "*Henrici*" after a full name in the head; "*Conrado*" after
"*Conradum Dransfelt*"; "*thesaur.*" or "*eccl. b. Marie*" after the full phrase),
"*d.*" (dictus), *idem*, *prefatus*, and pronouns, relative pronouns included ("*ea*",
"*qui*", "*cui*"). They do not introduce new persons or benefices. A **new** person with the
same first name (e.g. "*Johannis Fabri*") is not coreferent, and a full repetition that
identifies the entity by itself ("*Spiren. dioc.*" again) is an explicit mention.
*(checked: a pronoun or "d."-form is never an explicit mention; a coreferent mention
without antecedent is a warning, a worklist item (CQ-M3))* *(Annotation of RG VI 02029;
tie-break between the modes, audit 2026-11-30)*

**Rule 2.9: Source-associated dates are not content dates.** A regest ends with one or
more source citations (*Quellenbelege*), each written as a date followed by the
Fundstelle(n) it applies to: "*25. mart. 37 S 344 239vs, 5. apr. 1437 S 333 271v*"
(RG V 01099) has two citations, each with its own date. Mint one `rgo:SourceCitation`
per date as printed (a date followed by several Fundstellen is one citation; "s. d." or a
Fundstelle without a date is a citation without a date record), link it from the regest
with `rgo:hasSourceCitation`, and from it to each of its Fundstellen with
`rgo:hasLocationInArchive`. Do not write `rgo:hasLocationInArchive` on the regest itself:
it follows from the citations by a property chain and belongs to the derived graph (Rule 1.5).
Store each date once, on the citation, so that the pairing is kept. Never put a date on the
Fundstelle (`rgo:CurialUnitOfTransmission`): it is the cited folio of a register volume,
shared by every regest that cites it, and one folio holds entries with different dates.
Mint the Fundstelle once per series (resolved per RG volume), volume and folio as printed,
and link the folio to its volume and the volume to its series with `frbr:partOf`;
the volume carries `rgo:registerVolume`, the folio `rgo:folio`, both as printed (Rule 2.16).
Where the regest prints two days for several Fundstellen without saying which belongs to
which ("*21 (26) iul. 1414 IE II 84, 215*"), keep both date records on the one citation; do
not guess a pairing. An expedition date ("*(exped. 10. ian. 67)*") applies only to the
letter's register entry, the Fundstelle printed after it (in RG I-X 5222 of 5392 dated
"exped." stand directly before it, 5035 of them L). When the date before it also covers an
S Fundstelle ("*11. aug. 1466 S 599 13vss, (exped. 10. ian. 67) L 646 186rs*", RG IX 02427;
2504 cases), give the expedition date a citation of its own with only the L Fundstelle.
"*exped.*" inside the act ("*de gratis exped.*", "*litt. desup. n. exped.*", "*de prorog.
exped. litt.*", RG V 05146) is no expedition date: the date after it is the terminal date.
*(checked: es:ExpeditionDateOwnFundstelle, NEG-exped-date-group; P-40 2026-11-30)*
A claim taken from the vita head has no citation of its own: its claim date is the set of
its vita's citation dates (`rgo:hasVitaHead`/`rgo:hasRegest`/`rgo:hasSourceCitation`; first
and last for sorting), never a content date (P40-head-claim-date). The historians' reading
of the terminal date (`hat_Datum`: date of the central act of the register entry, terminus
ante quem for subordinate events) is a documentary convention: apply it only in an explicit
interpretation that names it and takes the date as premise (see `rgo:terminal-date`).
*(checked, as a warning; decision 2026-11-27, refined by R-7 2026-11-30)* The date is a date record:
`fcx:dateRecord` to a `time:GeneralDateTimeDescription` with `fcx:originalExpression`,
`fcx:dateRole` (`rgo:terminal-date`; `rgo:expedition-date` for "exped.") and
`time:hasTRS fcx:julianCalendar`. The flat `fcx:statedDate` was removed (fcx 0.5.0)
*(checked)*. Store no Gregorian conversion. Year, month and day are
`time:generalYear`/`generalMonth`/`generalDay` literals, which SPARQL does not compare as
numbers: a plain `FILTER(?y >= 1400 && ?y <= 1470)` raises no error and returns no rows, a
lower bound alone returns every row. Compare after the cast `xsd:integer(STR(?y))`, and
`xsd:integer(REPLACE(STR(?m), "-", ""))` for month and day *(tested: CQ-F1, RG-F.14)*.
Factoids retrieve it through `fco:hasSource/rgo:hasSourceCitation/fcx:dateRecord`; do not
copy it onto factoids, events, or states. It provides temporal orientation for source reading, not a historical
guarantee: charters can be predated and dates conflated during regest compilation.
Do not automatically infer contemporaneity, temporal proximity, durations,
start/end bounds, or initiating/terminating events from it.

For "Henricus de Bocholdia et uxor Maria, L 128 14.10.1431", extract the marriage
claim and the source-associated date only. Do not add a wedding or a claim that
the marriage held on, began before, or ended after that date.

Explicit temporal wording or an established documentary convention may license
content dating on the factoid (`fcx:contentDate` only for an unambiguous target
and relationship and a Gregorian-compatible date, so never in the RG *(checked)*; for a
Julian date with an unambiguous target and relationship, `fcx:contentDateRecord` to a
`time:GeneralDateTimeDescription`, as for the date of a cited grant, "*s.d. 25. apr. 24*"
(RG V 05146), in Rule 6.9). For a convention-based reading, document the convention,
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

**Rule 2.9a: The editors' question mark.** Where the regest marks a word of a claim as
uncertain or conjectural, set `fcx:sourceMarkedUncertain true` on that claim and keep the
mark in the quoted span: "*n. o. can. et mai. preb. [Osnaburg. ?]*" (RG IV 02985/1). The
RG writes the mark as "*X?*", "*(X?)*", "*[X ?]*", "*[?]*" or "*[dioc.?]*". Set it only as
true; a claim without it is not marked. A mark in a date ("*s. d. [febr. 48?]*") belongs
to the source date, not to a claim: keep it in `fcx:originalExpression` (Rule 2.9). Angle
brackets (`< >`) are not a mark of uncertainty: they give the wording of another
transmission of the act ("*(4 <8> m. arg.)*" in RG IX 02147/1, which cites two
supplication entries). Set the flag only on assertions (factoids, attestations), never on
mentions or clause readings.
*(CQ-E1; corpus count 2026-11-30: `?` in about 2,800 places in RG I–X, `< >` in 3,893
regests of RG IV–IX, 99.7 % of them with two or more Fundstellen, against 41.9 % of the
others)*

**Rule 2.10: "olim".** "*olim fam. Bonifatii IX.*" states a familiarity some time before
the regest. Extract the familiarity (`rgo:FamiliarState`) and keep "olim" in the quoted
span; do not extract the person's death, an end date or a vacancy from "olim" alone.
*(Historian, 2026-11-26; RG V 01099)*

**Rule 2.11: Churches, places and dioceses.** A church or other institution is named by its
patron saint and its place as written, "*s. Benedicti Erfford.*"; its kind ("*par. eccl.*",
"*colleg. eccl.*") is the kind its proxy claims (`fco:claimedKind rgo:ParishChurch`, Rule 5.5),
not part of its label (Rule 2.5a). One proxy claims one kind: the kinds are disjoint (Rules
2.13 and 2.14). The institution is
`rgo:locatedIn` the place ("*Erfford.*") and belongs to the diocese (`rgo:inDiocese`
"*Magunt. dioc.*"); the place does not carry it. Only where the text names a place without
an institution ("*primissarius in Kuinspach Spiren. dioc.*") does the place carry the
diocese; where it names neither ("*benef. Leod. dioc.*"), the benefice does
(`rgo:inDiocese`). A see is a benefice that carries its diocese itself ("*aep. Magunt.*",
Rule 3.2). An altar or chapel inside a church (Rule 2.12) gets no diocese of its own; it
reaches the church's through `rgo:withinInstitution`. A diocese that closes a list
("*… s. Andree Erfforden., … s. Petri Sultzen. Magunt. dioc.*") belongs to every item of
the list that is named by a place; an item named by its see alone ("*eccl. Lubic.*",
"*eccl. Magdeburg.*") is that see's cathedral and does not take it ("*eccl. Lubic. et eccl.
b. Marie Hamburgen. Bremen. dioc.*": only the Hamburg church; RG V 05146, RG III 01482).
Several dioceses closing a list ("*Osnaburg., Paderburn. et Colon. dioc.*", RG IV 00218)
are matched to the place-named items in order, as a reading (Rule 2.3). The diocese says
where the institution lies, not who has jurisdiction over it: the RG names exempt houses
with their diocese too (exemption is its own statement). The benefices of a diocese are
`?b (rgo:inDiocese | rgo:attachedToInstitution/rgo:withinInstitution*/rgo:inDiocese) ?d`
(tests RG-C.1, NEG-diocese-on-place, NEG-diocese-on-benefice). Do not derive a church's
diocese from its place's, nor a place's from its churches' (Braunschweig lay in two
dioceses). *(User, 2026-11-27; RG II 07996, RG V 01099; precedence, list and see cases:
audit of 2026-11-30, P-16)*
The patron or title in the name ("*b. Marie*", "*s. Crucis*") is the institution's
patrocinium: a proxy of its own (`fco:claimedKind rgo:Patrocinium`, the span the DHI marks
`<patrozinium>`), linked from the institution by `rgo:hasPatrocinium`. A church the RG
names by two patrons ("*capel. nunc. s. Gungolphi al. b. Marie*", RG III 01482) gets both;
a double title ("*ss. Petri et Pauli*") is one. On identification, every patrocinium proxy
with the same patron or title is identified with one canonical patrocinium, whatever its
spelling and whatever the church ("*b. Marie*" in Erfurt, Wismar and Magdeburg is one;
"*b. Marie Magdalene*" and "*ss. Petri et Pauli*" are others). A shared patrocinium, even
at one place, is no evidence that two institutions are one. *(P-13, 2026-12-02;
historians' hat_Patrozinium; RG V 01099, RG III 01482)*

**Rule 2.12: Altars.** "*vicar. ad alt. s. Juliane in colleg. eccl. b. Marie Erfforden.*"
names three things: the benefice (the vicarage), the altar foundation it is attached to
(`rgo:Altar`, with its patrocinium) and the institution the altar lies in
(`rgo:withinInstitution`). An altar in the historians' sense (Altar_Institution) is the
endowed foundation, not the piece of furniture. *(RG V 01099, RG II 07996; historians'
ontology, Altar_Institution)*

**Rule 2.13: A parish church and a chapter in one name.** "*rectorie colleg. et par. eccl.
s. Petri Middelburgen.*" (RG IV 05256) names two institutions at one church: the parish
church (`rgo:ParishChurch`) and the chapter (`rgo:CollegiateChurch`, the Stift). Make two
proxies from the one span, each with its own entity attestation and its own mention of
that span, one claiming `rgo:ParishChurch`, the other `rgo:CollegiateChurch`. Give both the patrocinium, place and diocese of the span, and link them with
`rgo:atSameChurchAs`. Never let one proxy claim both kinds: the check TF-claimed-kinds-disjoint rejects it. When
the proxies are identified, carry the link over to the canonical parish and Stift; a
shared patrocinium and place alone is no evidence (Cologne has four parish churches *b.
Marie* beside the Stift *b. Marie ad gradus*). The
same holds for every way the RG writes it: "*par. et colleg. eccl.*", "*colleg. et par.
eccl.*", "*colleg. ac par. eccl.*", "*eccl. par. et colleg.*", "*eccl. colleg. et par.*",
"*par. eccl. et colleg.*", "*par. eccl. colleg.*", "*par. colleg. eccl.*" and "*que par. et
colleg. eccl. exist.*" (about 110 times in RG II–X). A benefice named "*in*" such a church
goes to the institution it belongs to: the cure ("*rectoria*", "*pleban.*", "*cura*",
"*pastor*", "*perp. vicar.*" of the parish) to the parish church; canonry, prebend and
dignities ("*decan.*", "*prepos.*") to the chapter; an altar lies in both
(`rgo:withinInstitution` to each). Record no incorporation or union of the parish with
the chapter unless the text says so ("*incorp.*", "*annexa*", "*c. can. et preb.
annexis*"); the RG shows every arrangement, from a separate plebania (RG V 03517,
Middelburg) to a cure joined with a canonry (RG VII 02731, Neuss) or incorporated into the
chapter (RG X, Isen). Where two churches are listed ("*colleg. eccl. par. eccl. s. Georgii*",
"*cathedr. et colleg. eccl. ac par. eccl.*") this is not the rule: each is its own
institution. *(Historians, 2026-11-26: a Stift and a parish church of one patrocinium at
one place are two institutions; RG IV 05256, RG V 03517, RG VII 00181, RG X Gerresheim)*

**Rule 2.14: Cathedral chapters.** A church named only by the adjective of a see, without a
patrocinium ("*can. et maiore preb. eccl. Magdeburg.*", "*vic. in eccl. Bremen.*"), or by
that adjective alone ("*can. Nuemburg.*"), is the cathedral: its proxy claims
`rgo:CathedralChapter` (Domstift). So is "*cathedr. eccl.*". A cathedral chapter of canons
regular ("*eccl. Razeburg. o. Prem.*", "*eccl. Salzeburg. o. s. Aug.*") is a cathedral
chapter too, not a monastery; "*mon.*" alone makes a monastery. *(Historians' ontology,
Domstift, editorial note: "Wenn eine Kirche nur mit Kathedralorten benannt ist (eccl.
Nuemburg. oder nur Nuemburg.), dann handelt es sich um eine Pfründe an der Domkirche";
RG III 01482)*

**Rule 2.15: RG numbers are data.** Record the vita's number (`rgo:vitaNumber`: the number
RG Online and volumes V–X give, RG IX 00109 → 109), each regest's place in its vita in print
order (`rgo:regestOrdinal`: 1, 2, …; RG IX 00006/3 → 3) and each RG volume's number
(`rgo:volumeNumber`). Store integers, not citation strings: "RG IX 00109/1" and the
historians' hat_RG-ID ("10900109_1") are built from them. The regest ids of the DHI's XML
edition ("10900006-1") are a different count (RG IX: one id per vita; RG III 01482: one id
for two regesta): never copy them as ordinals. Record the print location
(`rgo:printLocation`, "Sp. 255") only where a value exists (RG III: the enriched XML); never
write "unbekannt". *(checked: NEG-rg-numbers; P-42, 2026-12-03, historians' answer Q3)*

**Rule 2.16: A Fundstelle's series is resolved per RG volume, and the Fundstelle decides
what a regest records.** Resolve the siglum by the table of abbreviations of the RG volume:
"A" is an Avignon register in RG I and an annate register from RG IV on; "IE II" in RG III is
a Florentine volume of Introitus et Exitus.
Link the volume to the series node of that siglum; the series node carries its genre
(`rgo:sourceGenre`: `rgo:letter-registers` for L, V and A in RG I; `rgo:supplication-registers`
for S; `rgo:cameral-records` for IE, obligations and the like; `rgo:annate-registers` for A
from RG IV on).
Whether a regest records a supplication is read from its Fundstellen, one by one, not
from "supplic." in the text: RG IX 00006/1 "*S 599 32vs, L 639 199vs*" records a
supplication and a letter; RG IX 00006/3 "*supplic. Friderico R.I. … L 654 71r*" records
only a letter (the emperor is the intercessor). *(checked: NEG-fundstelle-minted-once;
P-42, 2026-12-03, historians' answer Q2)*

**Rule 2.17: The status is derived from the adjudications, never written.** No content node
(factoid, inferred assertion, mention, attestation, evidence set, identification) records
`fcx:hasStatus`, not even `fcx:candidate`. An extractor writes the node and its run (section 8),
a reviewer writes an `fcx:Adjudication` (Rule 8.5), and nothing is overwritten. The closure
build derives one status per node into the derived graph (`src/rules/assertion-status.rq`,
Rule 1.5):

- A **decision** is an adjudication about a node. It accepts the node (`fcx:accepts`: the node
  is a correct reading of its source) or refuses it (`fcx:adjudicates` without `fcx:accepts`:
  it is not). It is made by each agent the adjudication names (`prov:wasAssociatedWith`), at
  its end time (`prov:endedAtTime`).
- An agent's **latest decision** about a node is the one after which the same agent made no
  further decision about it. A later decision of the same agent reverses or repeats the
  earlier one, which stays on record. Agents are told apart by IRI: a model acting on behalf
  of a person (`prov:actedOnBehalfOf`) is an agent of its own.
- A decision is **set aside** when a later adjudication that names an agent and a time and
  decides the same node itself names it with `fcx:setsAside`. The link names adjudications,
  but it counts only for the nodes the setting-aside adjudication decides: a review batch
  named by the settlement of one reading still counts for its other readings. A set-aside
  decision stays on record and no longer counts, not even as its agent's latest. The
  **counting decisions** are the agents' latest decisions that are not set aside.
- The status is `fcx:superseded` if the node names a successor (`fcx:supersededBy`), whatever
  the decisions. Otherwise it is `fcx:candidate` if no adjudication decided the node,
  `fcx:validated` if every counting decision accepts it, `fcx:rejected` if every counting
  decision refuses it, and `fcx:contested` if some accept and some refuse it, that is, when
  two or more agents disagree.
- A contested node stays contested until a later adjudication **resolves** it: a new decision
  of one of the disagreeing agents, or a joint adjudication of all of them, after which the
  counting decisions agree; or a **settlement**, an adjudication of any agent that sets the
  disagreeing decisions aside, so that its own verdict stands. A further agent's decision
  that sets nothing aside adds one more counting decision and overrules no one. Whoever later
  decides the other way without setting the settlement aside makes the node contested again;
  a counter-settlement that sets the settlement aside lets its own verdict stand, and does not
  bring back the decisions the settlement set aside. Two decisions of one agent with the same
  time that disagree leave the node contested.
- Anybody may settle: there is no editor role and no privilege for the authors of a reading.
  The record shows who settled and when (`fcx:setsAside` on an adjudication with its agent
  and time); whether to trust a settlement is the reader's choice, not something the
  ontology decides. An agent that changes its own mind needs no `fcx:setsAside`: its later
  decision replaces the earlier one anyway.

A decision is about the reading, not about history: an adjudication records that an agent
decided that a reading is, or is not, a correct reading of the source. It does not record that
the agent believes the content historically true; that belief belongs to a later layer of
historical assessment (for example CRMinf), outside this profile. *(checked: es:StatusIsDerived
reports a recorded status, es:OneCurrentStatus a node without exactly one of the five values
after the derivation; tests STATUS-candidate, STATUS-validated, STATUS-rejected,
STATUS-superseded, STATUS-contested, STATUS-resolved, STATUS-reversal, STATUS-settled,
STATUS-recontested, STATUS-settled-by, NEG-set-aside-other-node, NEG-derived-status-stale)*
*(Owner decision 2026-12-05, fcx 0.6.0; fcx:hasStatus and fcx:setsAside scope notes.
Until fcx 0.5.1 extractors wrote `fcx:candidate` and a review replaced it. One status per node,
decision 2026-12-03, I-52, holds for the derived value. Who may settle: owner decision
2026-12-05; no filtering by trust in fcx 0.6.0.)*

**Rule 2.18: Register forms are read with the lexicon.** `src/guide/rg-lexicon.tsv` lists
the abbreviations and formulas of the register with the term each one names, one row per
form and sense: `asserted_as` says what to extract where that is not the term itself,
`context` when the form means something else, `rg_index` the readings the RG abbreviation
index (`RG_data/meta/RGAbkVerz.xls`) gives a one-word form, `sources` where the form is
attested. Read a form with more than one reading by its position; where the context does
not decide, do not resolve it (Rule 2.5). "*vicar.*" is the benefice (*vicaria*),
extracted as an `rgo:Benefice` with `rgo:hasOffice rgo:vicar` (`rgo:Vicarage` is
inferred); its holder is "*vic.*". `trigger_on` names the terms a lookup by the form
should offer: `src/guide/rg_lexicon.py` writes them as `skos:altLabel` into
`src/guide/rg-lexicon.ttl`, the annotation-only module the DMW binds as its trigger forms,
and `--check` fails if that file is stale or a module carries a register form. New forms
go into the lexicon, not into the ontology. *(Decision 2026-11-27, carried out in rgo
0.14.0; RG abbreviation index; historians' `stringInRG`)*

## 3. Office titles and the curial office

**Rule 3.1:** In RG VI 02029, "*litt. ap. abbrev.*" (abbreviator of apostolic letters) is
in the text: extract the title as stated, for the person(s) it belongs to (Rule 2.3). That
this title is a **curial office**, or that its holder worked at the papal chancery, is not
explicitly in the regest. It is domain knowledge. If we add it, it must be marked as added
(Rule 1.2), not extracted. *(Decision, 2026-10-14)*

**Rule 3.2: Office and benefice are two things.** "*rect. par. eccl. s. Benedicti*"
names an office (`rgo:EcclesiasticalOffice`, here `rgo:parishRector`) carried by a
benefice (`rgo:hasOffice`); the benefice is attached to its institution. The person holds
the benefice (`fco:inRole` the mention of the benefice, Rule 5.10, in an `rgo:BeneficeHoldingState`). A see is a
benefice too: "*aep. Magunt.*" is an archbishopric (`rgo:hasOffice rgo:archbishop`,
`rgo:inDiocese`) held by Johannes; a query for bishops reaches it as Rule 4.8 says. An office the text names without any benefice
(*"vic. gen."*, *"litt. ap. abbrev."*, *"dux Saxonie"*) is the role of the participation
itself, in an `rgo:OfficeHoldingState`, never with a benefice in that role. The class says
nothing about the kind of office, so it does not make a title curial (Rule 3.1); a title of
nobility without a territory (*"dux"* alone) is a social standing, not an office. *(P-24,
audit plan 2026-12-03; historians: hat_Amt, Herzog)*
A parish church named as the benefice itself ("*de prov. … sup. par. eccl. in Womszheim*",
"*n.o. par. eccl. s. Andree*") is the parish benefice: its office is `rgo:parishRector`, so it
is an `rgo:ParishBenefice`. This is how the RG writes it, so it is a stated reading, not an
addition (Rule 1.2): in RG 1–10 the previous holder of such a benefice is "*ultimi rect.*"
42 times and never "*pleb.*" or "*vic.*", and a perpetual vicarage is written out
("*perp. vic. par. eccl.*", 585 times). The rare incorporated church whose benefice is in
fact a perpetual vicarage is a known exception (`docs/caveats.md`). "*pleb.*" and
"*plebania*" are read as `rgo:parishRector` until OQ-8 is answered; "*perp. vic(ar). par.
eccl.*" is `rgo:vicar` (OQ-9).
"*thesaur.*" of a cathedral or collegiate church is `rgo:custos` (the historians'
Thesaurar); so is "*custos*"/"*custod.*" there, since the RG writes "*thesaur. seu custod.*"
for one office. The custos of a monastery and the papal "*thesaur. pape*" are not this
office. An office never makes a benefice a dignity by itself: `rgo:Dignity` is given only
where the text calls the benefice one ("*dign. principalis*", RG V 05754/3).
Which office words map to which office is in the lexicon (Rule 2.18); the open readings
(Pleban, the kinds of vicar) are in `src/evaluation/open-questions.md` (OQ-7 to OQ-9). *(rgo 0.9.0; RG II 07996;
P-18, 2026-12-02: corpus evidence in open-questions.md, "Settled from the sources")*

**Rule 3.3: "prov. de off. X" is a provision only if X is a benefice.** The RG writes
"*prov.*" and "*de prov.*" also for papal grants of offices without a benefice. "*prov. de
off. X*" is an `rgo:ProvisionEvent` only if X is the office of a benefice: an office at a
named church, as a rule with a value and a vacancy ("*prov. de off. camerariatus eccl. s.
Servatii Traiect. Leod. dioc. (4 m. arg.) vac. p.o. …*", RG V 06891; "*de nova prov. de off.
celerarie in eccl. s. Florentii … (4 m. arg.)*", RG VIII 03911). These are not provisions
and not any other `rgo:BeneficeConferralEvent`: curial offices ("*off. script.*",
"*scriptorie*", "*registrature*", "*registratoris supplic.*", "*cursoris*", "*not. palat.*"
or "*cam. ap.*", "*servientis armorum*", "*acolit.*", "*subdiacon. pape*",
"*prothonotariatus*", "*vicecamerariatus*"; e.g. "*de prov. de off. cursoris*", RG IX
05176), the notarial office ("*de prov. de off. tab.*", RG IX 00929; RG I, III, V and
VIII write "*tab. off.*"), a coadjutorship ("*prov. de off. coadiutoris*", RG X 07407; in
RG X 00425 the value is that of the old rector's parish church), an inquisitorship (RG IX
01366) and the administration of a see ("*prov. de admin. eccl. Prag.*", RG V 01462). RGO
has no event type for them yet (curial offices are out of scope, RG-D.1): they are a known
gap, not a reason to stretch the provision. The object decides, not the word: the
administration of a monastery or an obedience is a benefice ("*prov. de admin. mon. s.
Petri Rosacen.*", RG V 01851; "*prov. de admin. sive obed. Hornhusen in eccl. Halberstad.
(10 marc.)*", RG VII 02558). *(Corpus scan of RG I–X, 2026-11-30: at least 54 such grants
among about 23,150 provisions that name an object, 12 of them "de prov." in the S
register; historians' ontology: Pfruendenvergabe, Registeramt, Kuriennotar ("officium
tabellionatus"), Administrator, Kommendatar; design log 2026-11-26 on RG-D.1; plan P-31)*

**Rule 3.5: Office words added in rgo 0.12.0.** The table gives the wording the historians
recorded for each office (their `stringInRG`) and the value to use. Take the most specific
value the text supports ("*perp. vicar.*" is `rgo:perpetualVicar`, not `rgo:vicar`); a query
for the general office finds the specific ones through `skos:broader`.

| RG wording (historians' list) | Office | Value |
|---|---|---|
| abb.; abbas; abbat. | Abt | `rgo:abbot` |
| admin.; administrator | Administrator | `rgo:administrator` |
| altarista; rect. alt. | Altarist | `rgo:altarist` |
| archidiac.; archidiacon.; archidiaconalis; archidiaconatus; archidiaconn.; archidiaconus | Archidiakon | `rgo:archdeacon` |
| el. | Bischofselekt | `rgo:bishopElect` |
| sigillifer curie Meten. | Bischöflicher Siegelbewahrer | `rgo:episcopalSealKeeper` |
| ordinarius | Diözesanbischof | `rgo:diocesanBishop` |
| cap. hon. | Ehrenkaplan | `rgo:honoraryChaplain` |
| premissarius; primissarius | Frühmesser | `rgo:earlyMassPriest` |
| guard.; guardianus | Guardian | `rgo:guardian` |
| mag. gen. | Hochmeister | `rgo:grandMaster` |
| can.; canonissa | Kanonissin | `rgo:canoness` |
| cant.; cantor; cantor. | Kantor | `rgo:cantor` |
| card.; cardinalis | Kardinal | `rgo:cardinal` |
| ep. card. | Kardinalbischof | `rgo:cardinalBishop` |
| diac. card. | Kardinaldiakon | `rgo:cardinalDeacon` |
| presb. card. | Kardinalpriester | `rgo:cardinalPriest` |
| cellerarius | Kellner | `rgo:cellarer` |
| mag. fabrice | Kirchenfabrikvorsteher | `rgo:fabricMaster` |
| commendator | Komtur | `rgo:commander` |
| custos | Kustos | `rgo:custos` |
| camerarius | Kämmerer | `rgo:chamberlain` |
| lect.; lector | Lektor (Ordensstudium) | `rgo:orderLector` |
| succentor; succentor. | Nachsänger | `rgo:succentor` |
| ap.; ap. sed.; papa; pontifex | Papst | `rgo:pope` |
| patr.; patriarcha | Patriarch | `rgo:patriarch` |
| prior | Prior | `rgo:prior` |
| priorissa | Priorin | `rgo:prioress` |
| precept.; preceptor | Präzeptor | `rgo:preceptor` |
| can. reg. | Regularkanoniker | `rgo:regularCanon` |
| scol.; scolast.; scolastr. | Scholaster | `rgo:scholaster` |
| senior | Senior | `rgo:seniorCanon` |
| perp. cap. | Ständiger Kaplan | `rgo:perpetualChaplain` |
| perp. vicar. | Ständiger Vikar | `rgo:perpetualVicar` |
| suffrag.; suffraganeus | Suffraganbischof | `rgo:suffraganBishop` |
| can. sec. | Säkularkanoniker | `rgo:secularCanon` |
| vicedominus | Vizedominus | `rgo:vicedominus` |
| (none recorded) | Weihbischof | `rgo:auxiliaryBishop` |
| abba.; abbam.; abbat.; abbatissa | Äbtissin | `rgo:abbess` |

Several of these abbreviations also stand for something else. Decide by the context and,
if it stays unclear, extract nothing for the office (Rule 1.2):

- "*abbat.*" usually is the abbey, "*mon.*" usually the monastery, not the abbot or a monk.
- "*custos*" is the custos of a chapter or monastery (`rgo:custos`), or a secular guard (not modelled).
- "*camerarius*" is the chamberlain of a chapter (`rgo:chamberlain`), the papal chamberlain or a secular one (neither modelled).
- "*lect.*" is the order's lector (`rgo:orderLector`), the minor order (`rgo:lector`) or a reading (*lectio*).
- "*scol.*" mostly is a scholar or pupil, rarely the scholaster.
- "*patr.*" is the patriarch, or the patron or patronage.
- "*can.*" before a woman's name or a chapter of women is the canoness (`rgo:canoness`).
- "*el.*" before a diocese is the bishop-elect.
- "*commendator*" (`rgo:commander`) is not "*commendatarius*", who holds a benefice in commendam (not modelled, OQ-16).
- "*archidiaconatus*" can be the district; the value is the office.

**Rule 3.4: Monk and nun are statuses, not offices.** "*monach. prof. mon. s. Laurentii*" is
an `rgo:EcclesiasticalStatusState` with `fco:inRole rgo:monk`; the monastery is a further
participant of that state. "*cler.*" for the same person is a second status state: a monk
can be a cleric or a lay brother, and the text says which only where it names both.
Do not add `rgo:religious` or "secular cleric" where the text does not say so. *(rgo 0.12.0; OQ-15)*

## 4. Participations and roles

**Rule 4.1: Every person in a claim is attached by a participation.** A factoid
links to an event/state description whose participants are expressed through
`fco:hasParticipation`. This makes the described roles and their source backing
traceable. It does not quote or scope RDF triples: reifying a relationship as a
state with participations is different from reifying the propositions about it.
When a review rejects the factoid (its derived status becomes rejected), neither those
triples nor their entailments go away. Applications must explicitly filter rejected readings
and their dependent views; independent evidence must remain available. Formal
truth-neutral assertion scope for the production store remains an unmet
acceptance criterion. The executable example demonstrates a limited reified
profile, not a migration or proof for the existing store.
*(Decision clarified after review, 2026-10-23.)*

**Rule 4.2: The participation states the capacity.** The role on a participation says in
what capacity the person is part of the claim. In a state between several persons, the
state carries what the relation is and the participations carry the positions in it, as in
a marriage: the class of the state
(`rgo:Marriage`) says what the relation is, and no value on the state repeats it
(as in Rule 4.3); the participations carry
`rgo:husband` and `rgo:wife`. A spouse the text does not name may be left without a
participation: "*Anna ux.*" read as the wife of an unnamed man gives a marriage with
Anna's participation only. A participation without a role is a gap in the vocabulary, not
a sign that the role is superfluous; it is not fixed by loosening the role requirement of
`fco:Participation`. *(Decision, 2026-10-14; the value `rgo:maritalStatus` retired by audit P-25, 2026-12-03)*

*Marriage and marital status.* "*N. et M. ux.*" and "*N. et M. coniuges*" state a marriage
(`rgo:Marriage`); "*cler. coniug.*" alone states the status of one person (Rule 4.3,
`fco:inRole rgo:married`); a head such as "*Petrus de Reyda cler. coniug. Colon. dioc. et
Eva ux.*" (RG IX 05258) gives both. A marriage that is only the subject of a grace, one
still to be contracted ("*lic. contrahendi matrim.*") or one whose nullity is sought
("*decl. nullitatis d. matrim.*"), is not an `rgo:Marriage`. `rgo:hasSpouse` is never written:
it is derived from validated marriages.
*(Audit P-25, 2026-12-03: in the RG corpus "coniug." names a couple 127 times and one person 39
times; RG IX 05258, RG II 04667; historians' :verheiratet "coniugatus", "coniug.")*

**Rule 4.2a: The capacities in a payment.** "*solv. p. m. Johannis et soc. de Medicis pro
annata 30 fl.*" gives an `rgo:AnnatePaymentEvent`. Whoever is named after "*p. m.*" (*per
manus*) takes part as `rgo:paymentAgent`, each person or company with its own
participation. The person for whom the payment is made takes part as `rgo:payer`; in a
vita whose regest names no one else this is the vita's subject (historians: the payer is
"meist der Petent"). The amount and currency are kept as written (Rules 2.5, 2.5a). An
obligation made through someone ("*oblig. p. m.*") is not a payment and gets no
`rgo:paymentAgent`. *(RG III 01482/2; historians' hat_Zahler and hat_Zahlungsbeauftragten,
stringInRG "solv. p. m."; audit P-22, 2026-12-02)*

**Rule 4.3: In a one-person status state, the status is the role.** For an order,
the clerical status, or the marital status of a single person, the status is stated once,
as the role of the participation: "presb." gives `fco:inRole rgo:priest` on the
participation of an `rgo:OrdinationState`; "cler." gives `fco:inRole rgo:cleric` and "laic."
`fco:inRole rgo:layperson` on an `rgo:EcclesiasticalStatusState`; "non
coniugatus" gives `fco:inRole rgo:unmarried`. It is not repeated as a value on the state,
so the two cannot drift apart. A named diocese stays on the state (`rgo:incardinatedIn`); after
"laic." it is not encoded, because a layman is not incardinated (RG VI 04733).
*(Decision, 2026-10-23; replaces the value properties `rgo:holyOrder` and
`rgo:ecclesiasticalStatus`, removed in rgo 0.14.0, and the proposed `rgo:statusHolder`.)*

**Rule 4.3a: "ostiarius" is mostly not an order.** In the RG, "ostiarius" or
"hostiarius" is nearly always an office, the doorkeeper of the papal palace ("hostiarius
porte ferree", "mag. hostiariorum") or of a prince ("hostiarius armorum"), or a prebend
called "hostiaria". Extract `rgo:porter` only where the text names the order; a bare
"ostiarius" after a name is not enough, although `rgo:porter` has the altLabel
"ostiarius". Of its 38 occurrences in RG I–X, 24 are an office, 12 a prebend, and two
are unclear (RG X 08242 "ostiarius Opolien.", RG X 09944). *(rgo 0.14.0; design-log.tsv,
2026-12-03)*

**Rule 4.5: In an act the person has a capacity; the benefice is what the act is about.**
In every event, and in a lawsuit (a state of its parties, Rule 2.6), the person takes part in a capacity, and the benefice the act concerns is
`rgo:concernsBenefice` (the historians' *bezieht sich auf Pfründe*). Each is attached only
where the text names it, so a benefice can be named without a grantee and a grantee without
a benefice. Only in a person–benefice relation state (`rgo:BeneficeRelationState`: title,
expectancy, holding) is the benefice the role, as a status is the role in
Rule 4.3: there the one person occupies the post or has a right to it. A capacity in an
event says nothing about holding, title or claim; these are relation states, asserted only
where the text states them (Rule 2.7).

| Act or state | The person's role | The benefice |
|---|---|---|
| provision, collation, other conferral ("*de prov.*", "*coll.*") | `rgo:grantee`; also `rgo:petitioner` if he petitioned; `rgo:conferrer` if named | `rgo:concernsBenefice` |
| dispensation ("*cum disp. retin. A cum B*") | `rgo:grantee`, once | `rgo:concernsBenefice` A and B |
| expectancy grant ("*gr. expect. ad B1 et B2*") | `rgo:grantee` | `rgo:concernsBenefice` B1 and B2; the grant initiates one expectancy state per benefice (Rule 6.9) |
| grace without a benefice (indulgence; licence, e.g. the portable altar) | `rgo:grantee` | — |
| vacancy ("*vac. p. o. N.*", "*p. res. N.*") | `rgo:predecessor` | `rgo:concernsBenefice` |
| annate obligation ("*oblig. sup. annat.*") | `rgo:obligor` | `rgo:concernsBenefice` |
| annate payment ("*solv.*"; "*p. m. X*") | `rgo:payer`; X `rgo:paymentAgent` | `rgo:concernsBenefice`, only where named |
| exchange ("*perm.*") | `rgo:exchangeParty` | `rgo:exchangedBenefice` |
| lawsuit ("*litig.*", "*proc.*"; a state, Rule 2.6) | `rgo:litigant` (plaintiff, defendant only if stated) | `rgo:hasLitigationSubject` (may be no benefice) |
| value ("*(8 m. arg.)*", "*insimul*") | — | `rgo:valuedBenefice`, `rgo:jointlyValuedBenefice` |
| title, expectancy, holding (states of one person to a benefice) | the benefice itself | — |

`rgo:exchangedBenefice`, `rgo:valuedBenefice` and `rgo:jointlyValuedBenefice` are
subproperties of `rgo:concernsBenefice`; `rgo:hasLitigationSubject` is not, because a lawsuit
can be about money, tithes or a jurisdiction (1.5 % of RG I–X). *(checked)* *(P-20 / R-2, plan
2026-12-02; historians: bezieht_sich_auf_Pfruende, hat_Zahler, hat_Zahlungsbeauftragten,
hat_Zahlungszusager, hat_abweichenden_Gnadenempfaenger; their hand annotation of RG V/1: the
payer "in der Rolle [implizit] Zahler", the payment "hat Gegenstand … Pfründe"; their annotation
of RG III 01482: "Provisio für Johannes Zadelmann über die genannte Pfründe", "p. m. …
Zahlungsbeauftragter")*

**Rule 4.6: Posts, values and capacities are different sorts of role.** A role value is a
particular post (`fco:Position`: a benefice, the one canonry at St Severus), a kind of
position, grade or status (`rgo:EcclesiasticalOffice`, `rgo:HolyOrder`,
`rgo:EcclesiasticalStatus`, `rgo:MaritalStatus`, `rgo:AcademicDegree`: canon, priest,
cleric, married, master), or a capacity in an act or relation (`fco:ParticipantRole`:
petitioner, grantee, party, husband). A new role value gets exactly one of these classes;
the reasoner rejects a value in two. Only a post can be vacant or expected; its kind is a
value on the post (`rgo:hasOffice`), never the post itself. A title the RG names without
classifying it stays a plain `fco:ActorRole` (`rgo:abbreviator`, Rule 3.1). *(P-19, audit
plan 2026-12-02; historians: Pfründe, Kirchliches Amt, Weihegrad, Kirchlicher Stand,
Familienstand, Akademischer Grad and Funktion are separate classes with no shared subclass)*

**Rule 4.4: Clauses are read as a whole.** A clause that governs several objects (e.g. a
non-obstance clause, "*n. o. A, B, C*") gets one reading: an annotation whose body is the
clause and whose target spans the whole clause, from its cue ("*n. o.*") to the end of its
last object. The factoids for the objects target only their own words and are
`prov:wasDerivedFrom` the reading, because the clause is what makes the objects read as
they do. The reading is reviewed on its own; rejecting it calls its sub-claims into
question. The reading is typed `fco:ExtractedContent`, not `fco:Factoid`: it carries a
status but no `fcx:sourceMarkedUncertain`. It is not a second claim of the clause: the
clause is content of the act and is claimed by the act's factoid (`rgo:LegalClause`).
If the act has no such clause, the act's factoid is wrong, not only the reading.
A clause with one object needs no reading of its own: the object's factoid targets the
clause from its cue (RG II 07996, "*n. o. vicar. in eccl. mon. s. Michaelis …*"). A value
in brackets after an object, also a joint value that closes the list ("*(insimul 6 m.
arg.)*", Rule 2.5b), is a claim of its own and not an object of the clause: it is not
derived from the reading, and the reading ends with the last object.
*(RG III 01482/1, commit 7057be1; RG IV 02985/1; RG V 01099/1)*

**Rule 4.7: Several persons named together are a group; an institution is named as an
institution.** Where the text names several persons as belonging together and acting
jointly, the actor is one `fco:Group`: "*abb. et conv. mon. …*", "*prep. etc. eccl. …*",
"*dec. et cap.*", "*universitas ville*", "*proconsules et consules et commune op.*",
"*Johannis et soc. de Medicis*" (the partners of Johannes de Medicis; Johannes, named, is also
a person of his own). Where it names a church, a Stift, a monastery, an altar, a hospital or a
confraternity as such ("*eccl.*", "*colleg. eccl.*", "*mon.*", "*alt.*", "*hosp.*"), the actor
is an `fco:Institution` of the matching kind. A Stift and its "*prep. etc.*" are two
individuals; do not type one node both (they are disjoint). The RGO label "collegiate
chapter" (`rgo:CollegiateChurch`) names the Stift, an institution, and so would a "cathedral
chapter" (Domstift). Joint petitioners named one by one ("*Henricus … et Johannes …*",
"*Colinus Voginelet et uxor Margarita*") stay persons with one participation each (RG VI
02029); a group is extracted only where the text names them as one. *(Historians' ontology:
Personengruppe with Stiftskapitel "prep. etc. eccl.", Klostergemeinschaft "abb. etc.",
Bürgergemeinschaft "universitas ville"; Institution with Stift, Kloster, Hospital,
Kalandsbruderschaft. Plan P-14, 2026-12-02.)*

**Rule 4.8: Assert the narrowest value; reach the broader one by query.** Some role and
office values have a broader value that is itself a value: `rgo:plaintiff` and
`rgo:defendant` are narrower than `rgo:litigant`, `rgo:archbishop` is narrower than
`rgo:bishop` (each linked with `skos:broader`). Assert the narrowest value the text gives
("*actor*" → `rgo:plaintiff`, "*aep.*" → `rgo:archbishop`) and never the broader one in
addition, so that the two cannot drift apart (as in Rule 4.3). A grouping that is never
itself a value is a class instead: the holy orders are grouped by `rgo:MajorOrder` and
`rgo:MinorOrder` (query `?r a rgo:MajorOrder`). `skos:broader` has no OWL effect, so a
query for the broader value follows the path: `fco:inRole/skos:broader* rgo:litigant`
finds all parties, `rgo:hasOffice/skos:broader* rgo:bishop` all sees, archbishoprics
included (with a reasoner, `?b a rgo:Bishopric` too: its definition lists the narrower
offices). A plain `fco:inRole rgo:litigant` finds only the parties whose side the text
does not state. *(Audit findings I-40, Q-37; design log 2026-11-26 and 2026-12-03; tests
TF-litigation-parties, TF-office-bishop, TF-office-bishopric, NEG-bishopric-list-drift)*

**Rule 4.9: "(supplic.)" in the head names the supplicant.** In a head like
"*Fredericus Gresser … cler. Magunt. dioc., fam. Jordani ep. Sabinen. card. de Ursinis
(supplic.)*" the person named directly before "*(supplic.)*" is the one who submits the
supplications for another ("*N. supplicante*", an ablative absolute): here the cardinal
supplicates for his familiar. Give that person the role `rgo:supplicant` in the
supplications of the vita. The person of the vita stays the petitioner (`rgo:petitioner`),
with or without "*(supplic.)*", and is the grantee as well (`rgo:grantee`, Rule 4.2).
Never give the supplicant `rgo:petitioner`, and never take it from the person of the vita:
the petitioner is the one for whom the grace is asked. The supplicant
is usually a patron of the vita's person (a cardinal, a prince, a bishop, often after
"*fam.*", "*cap.*" or "*dil.*"); that relation is its own claim and is extracted as well.
Do not leave the supplicant out because only some regests of the vita are in view: the
head belongs to every regest. Which notices of the vita the remark covers is open (OQ-19).
Until it is answered, apply it to every notice from the register of supplications
("*S*" in the reference).
*(Review with a historian, 2026-12-04: "X suppliziert für Y (Petenten)"; it
replaces the reading of 2026-12-03, which made the supplicant the petitioner and took the
role from the person of the vita. DMW run 01a23b71 on RG V 01928 left the cardinal out,
run 01a23e8e#25 followed the old reading; worked example: the fixture of RG V 01928,
tests TF-supplicant-in-head and NEG-supplicant-not-petitioner.)*

## 5. Entities: mentions, attestations, evidence sets

**Rule 5.1: One mention per occurrence, and the span is the name.** Every occurrence of an
entity in the text is exactly one `fco:Mention` with the exact words (`fco:surfaceForm`, a
quote and position selector on the fragment), in exactly one mode (scope note of
`fco:Mention`): an `fco:ExplicitMention` when it names the entity (a given name alone is a
name: "*Anna*"), an `fco:CoreferentMention` when it points back to an earlier mention
(Rule 2.8), an `fco:ImplicitMention` when it designates an entity the text does not name,
only descriptively or through a relation ("*uxor*" in "*Adulphus de Lohusen domic. Colon. et
uxor*", RG IV 00045), an `fco:GenericMention` when it names an entity only by its kind
(Rule 5.6). The span is the name or the naming phrase of that entity only: in
"*Conradi Transfelt olim fam. Bonifatii IX.*" the mentions are "*Conradi Transfelt*" and
"*Bonifatii IX.*"; the relation between them is the claim's evidence, not a mention. So is
"*ux.*" in "*Anna ux.*": it is the evidence of the marriage claim, not a mention of the
husband, who is named ("*Albertus*"). A benefice or institution phrase may contain the
mentions of its parts ("*vicar. ad alt. s. Juliani in eccl. b. Marie*" contains the altar
and the church), and a span that names several entities carries one mention for each. The
surname inside a full name and each parenthesised variant are explicit mentions of their own
*(decision, 2026-11-26)*. The two anchors agree: the target's `oa:hasSource` is the
mention's `fco:hasSource`, the `fco:surfaceForm` is the `oa:exact` (with several spans it
contains each), and the `oa:exact` is the fragment text from `oa:start` to `oa:end`.
A claim names its participants and objects by their mentions, never by the entity record
(Rule 5.10), so every entity that takes part in a claim has a mention, of any mode. *(checked: every participant and object of a claim is a
mention bundled in an attestation; no claim points at a proxy or a canonical entity (Rule 5.5); every proxy is attested;
every attestation has a mention; a person's span holds no other person; the anchors agree)* *(DMW run on RG V
01099, 2026-11-26; benefice-as-role check: audit 2026-11-30, Q-27; modes and anchors, audit 2026-11-30)*

**Rule 5.2: 1. Konsolidierungsschritt: one attestation per entity and vita.** The mentions
of one entity within one petitioner vita are bundled in one `fco:EntityAttestation`
(`fco:refersToEntityAttestation`). The attestation and each mention name their fragment
with `fco:hasSource`; that the vita is their coherence context (`fco:hasCoherenceContext`)
follows from it and is generated, not written (Rule 1.5). Short names, "*d.*" and pronouns
are mentions of the same attestation (Rule 2.8). This holds across the head and the regesta:
"*Johannes Pfluger*" in the head and "*Johannis*" in the regest of RG VI 02029 are two
mentions of one attestation, not two attestations in one evidence set. The attestation's
sources (`fco:hasSource`) are exactly the fragments its mentions lie in, so that "entities
attested in regest R" gives the same answer through the attestation and through its
mentions. *(checked, with OWL 2 RL inference: one vita per attestation; no second attestation
of the same entity in the vita, rejected or superseded ones aside; sources equal the
mentions' fragments)* *(FCO 0.8.1, scope note of fco:EntityAttestation; audit 2026-11-30,
I-10, Q-05, Q-41)*

**Rule 5.3: 2. Konsolidierungsschritt: identification across vitae.** Each entity of a vita has
one `fco:EntityEvidenceSet` holding that vita's attestation (`fco:hasEvidenceAttestation`); its
`fco:evidencesEntity` is the proxy the attestation attests, exactly one value. Attestations of
the same entity from **different** vitae are joined by identifying each vita's set with the
same canonical entity (`fco:EntityIdentificationAssertion`), never by putting them into one
set. The canonical entity is the historians' final node (Schritt 3, e.g. S3-010); the
identification act carries the Begründung, and each identification can be rejected on its own.
Two attestations of one vita in a set mean that step 1 was missed. Worked example:
`rgi_crossvita.ttl` (S3-010 and Conrad Dransfelt/Transfelt across RG II 07996, RG V 01099 and
RG V 05146). *(checked: one vita and one proxy per set; every attestation in a set, as a
warning: a missing set hides the entity from the identification worklist but asserts nothing
false; same-vita pairs as a warning)* *(R-6, 2026-11-30; historians' working paper
Transfelt_Konrad_RG5, Schritt 3)*

**Rule 5.4: Identification is not extraction.** Linking an evidence set to a canonical or
external entity (`fco:EntityIdentificationAssertion`, `fco:identifiedWith`) is a later,
attributed step, never part of extracting one entry. A record that names another office does
not by itself name another benefice: a benefice converted into another species stays the same
benefice (*conversio*, CIC 1917 c. 1421; "*ut rectoria par. eccl. s. Johannis ... erigeretur in
prepos.*", RG V 06457), so records before and after an attested conversion may be identified
with one canonical benefice. A vicarage newly erected in a church, or a chapel separated from
its mother church and erected into a parish church, is a new benefice. *(audit 2026-11-30,
P-21)* A benefice is identified on evidence
beyond institution and office (vacancy, predecessor, litigation): a chapter has several
canonries, and one vita can name two of them ("*can. prebend. eccl. Lubic. ... qui litig. ...
sup. aliis can. et preb. eccl. Lubic.*", RG V 05146). *(P-17, audit 2026-11-30)*
Identification links; it does not copy. The source's `rgo:attachedToInstitution`,
`rgo:locatedIn` and `rgo:inDiocese` stay between the proxies, and a query lifts them to the
canonical entities at the statuses it accepts (scope note of `rgo:attachedToInstitution`).
A link between canonical entities is written only when another source states it (an
editors' addition or index, an authority file). *(tested: TF-canonical-geography-lifted,
NEG-canonical-link-copied)* *(audit Q-42, 2026-12-01)*

**Rule 5.5: The vita's node is a proxy, not the entity.** What an attestation introduces is a
record of the entity as this vita presents it: type it `fco:EntityProxy` and give the kind
the text claims as `fco:claimedKind` (`fco:Person`, `rgo:Benefice`, `rgo:ParishChurch`,
`rgo:Dignity` where the text calls a particular benefice "*dign.*", not for "*dign. etc.*",
Rule 5.6 …), never as `rdf:type`. What the text says the entity is (`rgo:attachedToInstitution`,
`rgo:locatedIn`, `rgo:inDiocese`, `rgo:hasOffice` …) links proxies of the same vita. A claim
does not point at the proxy: its participants and objects are mentions (Rule 5.10), and the
proxy is reached from the mention through its attestation. Extraction never points at a canonical node (an instance of `fco:Person`,
`rgo:Benefice` … or any target of `fco:identifiedWith`); only identification reaches it
(Rule 5.4). *(checked)* Counting follows the identification layer: "which persons are named in
the RG" counts proxies joined by validated identifications once, every other proxy as an
entity of its own, flagged as not yet identified (scope note of `fco:identifiedWith`; tests
RG-A.8, RG-F.6, RG-C.13-dioceses). *(Decision R-1, audit 2026-11-30; historians' paper
Transfelt_Konrad_RG5, Schritt 1-3)*

**Rule 5.6: An entity named only by its kind is never identified.** The object of a general
expectancy or reservation names no particular benefice, only its kind and where it is to fall
vacant: "*gr. expect. ... ad can. c. reserv. preb. eccl. Lubic.*", "*ad dign. etc. eccl.
Magdeburg.*", "*de benef. ad coll. abb. etc. mon. s. Galli*". Its mention is an `fco:GenericMention`; the proxy carries what the
source names (`fco:claimedKind rgo:Benefice`, `rgo:attachedToInstitution`, `rgo:hasOffice` for "*can.*"), and the institution
in the phrase is an explicit mention of its own. "*dign. etc.*" abbreviates "*dignitas,
personatus, administratio vel officium*": assert no office and no `rgo:Dignity`. Such an entity
is never identified with a canonical benefice, never bundled with a mention of a particular benefice, and not counted as a post; the
benefice obtained later ("*de nova prov. de can. et maior. preb. eccl. Lubic. vac. p.o.
Thiderici Screye*") is a different entity. A special reservation of a named benefice is not
covered by this rule. *(checked: es:GenericNotIdentified, es:GenericNotBundledWithParticular)* *(FCO 0.9.0, fco:GenericMention; audit 2026-11-30, P-17)*

**Rule 5.7: A split leaves the claims as extracted.** When identification finds that one
proxy covers two entities (RG IV 06680 merges a Utrecht and a Bremen canon of the same
name), the proxy's evidence set is superseded by finer ones (`fcx:supersededBy`, decided by
an `fcx:Adjudication`), each with its own attestation, proxy and identification. The claims
and their mentions stay as extracted. Each claim that reaches the old proxy (through the mention of a
participant, role or direct value of its event or state, or of nested content that no other
claim asserts, section 6) gets `fco:usesEntityEvidenceSet` to the successor that applies to it. The link is per claim,
not per participation: the RG names the petitioner in the head, rarely in the regest, so a
merged vita is split by regests, and the head's one name mention belongs to both persons.
The identification step sets it, extraction never does. It does not write the triple into
the claim's own data, which stay as the run wrote them: the triple goes into a named graph
whose name is the adjudication that decided the split (in the fixtures a file of its own,
`rgi_constructed.Adjudication_2.ttl`), so that it is on record which step said so, without
a further triple. Every other
`fco:usesEntityEvidenceSet` triple is derived from the claim's content by the closure
generator (`src/rules/uses-entity-evidence-set.rq`) and is never asserted. Several
split proxies in one claim each get their own link. The entity is read under the one
non-superseded successor its claim names; none or several means unresolved, to be reviewed
(CQ-M8). A split along proxy boundaries (each successor evidences an existing proxy) needs
no link. If one proxy needs two successors within one claim (it stands for two persons
there, or two proxies are re-partitioned crosswise), the claim itself is misread: supersede
it with a corrected claim. *(checked: TF-split-claims, TF-canonical-claims,
NEG-split-unresolved, NEG-uses-outside-revision, NEG-superseded-set-identified)*
*(constructed illustration RG IV 06680, rgi_constructed.ttl)*

**Rule 5.8: One node, one kind.** A node is never typed with two kinds that FCO and RGO keep
apart: a mention or a claim is not the person, event or benefice it is about; an event is not
a state; a person or an institution is not a role or benefice; a benefice is not its church;
an institution is not its place; a vita, its head and a regest are three nodes (where the text
has no separate head or regest, mint only the parts it has); a regest is not the curial unit
it summarises; a faculty, a vacancy reason or a currency is a value, never the node that has
it; a patrocinium is the dedication, not the saint or the church; an amount or a legal clause
is content of an act, not the act. Where one phrase names several referents ("*par. eccl. in
Womszheim*": benefice, institution, place, diocese), mint one node per referent, each with its
own mention and a label that says what it is ("Pfarrpfründe an der Pfarrkirche in Womszheim",
"Pfarrkirche in Womszheim"). *(checked: the reasoner rejects such data, fco 0.9.0, rgo 0.14.0;
tests in `src/evaluation/provoke/`)* *(Audit finding I-09, 2026-12-03)*

**Rule 5.9: Names are surface forms and labels.** Extraction records a name as the
`fco:surfaceForm` of its mention (Rule 5.1) and writes `rdfs:label` (German and English,
Rule 2.5a) on every node it creates. It never writes `fco:preferredNameForThePerson` or
`fco:variantNameForThePerson`: these are authority-level names of a canonical person, filled
only when persons are imported from or aligned with an authority file (GND). A query for the
name of an entity reads `rdfs:label`, or the surface forms of its mentions.
The label is in the nominative and says what the node is; the wording of the text stays in
the surface form: "*s. Benedicti*" is labelled "hl. Benedikt" / "St Benedict", "*Magunt.
dioc.*" "Diözese Mainz" / "diocese of Mainz". A benefice is labelled as the benefice, not as
its holder ("Vikarie am Altar …", not "Vikar …"). The label of a proxy ends with the RG
number of its vita ("(Proxy, RG V 01099)"), so that the same benefice or person in two
vitae can be told apart before they are identified (Rule 5.3).
*(fco 0.9.0; design-log.tsv, 2026-11-26 and 2026-12-03; label form: review of the DMW runs
with a historian, 2026-12-04, runs 01a21db7#31 and 01a21dd1#22)*

**Rule 5.10: A claim points at mentions, not at entities.** The participant of a
participation (`fco:participatingActor`), a benefice or other entity in its role
(`fco:inRole`), and every entity a claim's event or state names directly
(`rgo:concernsBenefice`, `rgo:exchangedBenefice`, `rgo:valuedBenefice`,
`rgo:jointlyValuedBenefice`, `rgo:hasLitigationSubject`, `rgo:incardinatedIn`,
`rgo:rightOver`) is the **mention** through which that entity enters the statement, never the
proxy and never a canonical entity. In "*perm. causa inter ipsum et Conradum Dransfelt de can.
et preb. eccl. b. Marie Erfford.*" (RG II 07996) the two parties to the exchange are the
mentions "*ipsum*" and "*Conradum Dransfelt*", and the exchanged benefice is the mention
"*can. et preb. eccl. b. Marie Erfford.*". Who "*ipsum*" is, is said once, by the attestation
the mention is bundled in (Rule 5.2). There is no link from a claim to an entity, asserted or
derived: the one way is claim → mention → attestation → proxy. A role that is a value
(`rgo:petitioner`, `rgo:priest`) stays the value. Which mention:

1. the mention of the entity inside the text span of the claim. Of a name form inside a
   longer one take the longer ("*Conradum Dransfelt*", not "*Dransfelt*"). A mention inside
   the span of a narrower claim nested in this one belongs to that claim: "*(Conrado coll.
   post o. Conradi Ossenfurt)*" is the collation claim's, not the mandate's;
2. if the span holds none (the entity is understood, not named, there), the nearest mention
   of it before the span in the same head or regest; of a run of name forms ("*Mentz (Mancz,
   Mencz)*") the first;
3. else the first mention in the head of the vita. This is the usual case for the person of
   the vita, whom the regests rarely name;
4. else the first mention after the span in the same head or regest.

One slot takes one mention. A back-reference is taken itself, not its antecedent: the party is
"*ipsum*", and `fco:hasAntecedent` leads on to the name (Rule 2.8). Cases 2 to 4 are a
reading, not a computation: the extractor decides them. An entity with no mention in the vita
cannot take part in a claim; if the text implies it ("*et uxor*"), record the implicit mention
first (Rule 5.1). The person of a merged vita is named once, in the head, so the claims of
both persons point at the same mention; which person a claim is about is then said by
`fco:usesEntityEvidenceSet` (Rule 5.7).

**Giving a mention to another entity.** When a reviewer or a later run reads a mention as
another entity of the vita (whose is "*ipsum*"?), nothing is rewritten and no claim is
touched. The mention is superseded (`fcx:supersededBy`, decided by an `fcx:Adjudication`) by
a new mention of the same fragment and span in the attestation of the other entity. Every
claim that points at the superseded mention is from then on read for the other entity: a
slot is read at the last successor of its mention.

```sparql
?participation fco:participatingActor ?m0 .
?m0 fcx:supersededBy* ?m .
FILTER NOT EXISTS { ?m fcx:supersededBy ?later }
?m fco:refersToEntityAttestation/fco:attestsEntity ?entity .
```

Without the filter the query returns every reading the slot has had. A mention is superseded
only by a mention of the same place; a claim that stands does not point at a rejected mention
or at a superseded one without a successor that stands. If the claim itself was misread (not
only whom a word refers to), supersede the claim as before (section 8). *(checked:
es:ClaimSlotIsMention, es:RoleIsValueOrMention, es:SupersededMentionKeepsItsPlace,
es:ClaimMentionCanBeRead; tests CQ-M7, CQ-M7-inverse, CQ-M8, TF-claim-follows-mention,
NEG-claim-points-at-entity, NEG-claim-mention-unreadable, NEG-superseded-mention-moved;
`src/tools/claim_mentions.py` converts data whose claims point at proxies, choosing the
mention by the order above, and prints every case that is not case 1)* *(fco 0.12.0, the
owner's decision of 2026-12-04: "the claim is attached to the mention so that the mention can
be attached to another entity attestation"; no link from claim to entity; it replaces
`fco:dependsOnMention` of fco 0.10.0 and reverses decision R-1 for claims; CQ-M7 and CQ-M8 of
the historians' Gruppe M; RG II 07996; constructed illustration RG II 00065,
rgi_constructed.ttl)*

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
not in the text. An executor is attached only when named. The ordered act is typed with its
act class (e.g. `rgo:ConfirmationEvent`): an `fco:Event` node is an event as described, and
what the source claims about it is read from the link that reaches it (`fco:assertsEvent`:
stated; `rgo:mandatedAct`: ordered; see the `fco:Event` scope note). If another source later
says the act was carried out, its factoid asserts the same node. *(Audit 2026-11-30, I-13)*
"*m. prov. X de B … vac. p. …*" is the same pattern with a conferral as the ordered act
(worked example RG IX 00185): the mandate is the grace (Rule 6.8) with X as `rgo:grantee`
and the persons of the head as `rgo:petitioner`; the ordered act is an
`rgo:BeneficeConferralEvent` with X as `rgo:grantee` and B as `rgo:concernsBenefice`, and
it `fco:acknowledges` the vacancy, which gets its own factoid as in a "*de prov.*". A
query for papal provisions therefore also follows `rgo:mandatedAct` (test
TF-mandate-provision; scope note of `rgo:ProvisionEvent`). The Camera books such a letter
as the provision itself ("*s.d. 12. oct. 69 sibi prov. fuit*", RG IX 02666 for RG IX
00185), and later volumes print the same grace as "*prov. … (m. <executors>)*" (RG IV, IX,
X) or add "*(exec.: …)*" after the letter (RG V). *(Plan P-28, 2026-11-30)*

**Rule 6.2: "conf." is a confirmation of what follows.** "*conf. prov. …*" gives an
`rgo:ConfirmationEvent` that `rgo:confirms` the following act (here the provision).

**Rule 6.3: "prov. fact. a X" names the conferrer.** "*prov. fact. a Lodovico …*" gives a
conferral with X in the role `rgo:conferrer`. If X is not the pope (a provost, a
bishop, a chapter), the act is an `rgo:BeneficeConferralEvent`, never an
`rgo:ProvisionEvent` (which is papal and disjoint from `rgo:CollationEvent`). The grantee
(`rgo:grantee`) and the benefice (`rgo:concernsBenefice`) are attached only when the text
names them, each on its own (Rule 4.5; open: OQ-11, OQ-12).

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
the other benefices assert no holding, title or other relation state of either party, and no
participation in their role (Rule 4.5).

**Rule 6.6: "X coll." is a collation to X.** "*Conrado coll. post o. Conradi Ossenfurt*"
gives an `rgo:CollationEvent` (its own factoid: the text states it) with X in the role
`rgo:grantee` and `rgo:concernsBenefice` the benefice, and `fco:acknowledges` the
`rgo:VacancyEvent` ("*post o.*" = `rgo:vacancy-by-death`, the deceased in the role
`rgo:predecessor`, the vacancy `rgo:concernsBenefice` the same benefice, no holding of
his: Rule 2.7). X's participation is his title (Rule 2.1). Only because the exchange
acknowledges that title (Rule 6.5) does it get an `rgo:BeneficeTitleState` (X in the role
of the benefice, Rule 4.5), which the collation `fco:initiates`. No collator is invented.

**Rule 6.7: A non-obstance after nested acts belongs to the outermost act.** The
"*n. o. …*" at the end of a mandate is `rgo:hasLegalClause` of the mandate, not of the
confirmation, the conferral or the exchange (owner's reading of RG II 07996).

**Rule 6.8: The grace is the papal act; an executor carries it out.** A papal mandate that
orders a grace ("*m. prov.*", "*m. conf.*") is itself the grace: assert the
`rgo:MandateEvent` also as `rgo:GraceEvent`, with the petitioner and, when named, the
grantee (`rgo:grantee`) on it. The ordered act is its execution by the executor or ordinary:
type it by what he does (`rgo:BeneficeConferralEvent`, `rgo:ConfirmationEvent`), never by a
papal grace class (`rgo:ProvisionEvent` is the papal grant itself), and give it no factoid
(Rule 6.1). Count graces by the acts a factoid asserts; the kind of a mandate's grace is the
class of its ordered act ("*m. conf.*": `rgo:ConfirmationEvent`), and a papal grace that
orders a conferral is a provision ("*m. prov.*", whose ordered act is an
`rgo:BeneficeConferralEvent`; P-28). A mandate whose grace has a class of its own is asserted
with that class and counted by it, not by its ordered act: a mandated expectancy ("*m. f. gr.
de benef. ad coll. …*", 488 subentries, mostly RG II) is an `rgo:ExpectancyGrantEvent`, never
a provision (Rule 6.9). The mandate is not typed with the class of its ordered act
(`rgo:ProvisionEvent` would make it a second conferral). *(checked:
NEG-ordered-act-not-a-grace; RG-G.22; TF-mandate-provision;
NEG-mandate-is-not-the-ordered-act)* *(P-27, plan
2026-12-03; historians: Gnadenerweis "durch den Papst gewährte Gnade", Exekutor "mit der
Durchführung eines päpstlichen Gnadenerweises … beauftragt", Mandat is an
Expeditionsmodalität; Göller, RG I, p. 90\*, via Boeselager 1999, p. 459: forma commissoria
and forma gratiosa; the Camera books a "*m. prov.*" letter as a provision under the papal
date)*

**Rule 6.9: "gr. expect." is the grant of an expectancy.** "*(de|motu pr.|cui conc. erat)
gr. expect. [s.d. D] ad B1 et B2 …*" gives an `rgo:ExpectancyGrantEvent` with its own
factoid (the text states the grant, also in a relative clause such as "*cui conc. erat*"),
the person in the role `rgo:grantee` and each expected benefice as `rgo:concernsBenefice`;
the grant `fco:initiates` one `rgo:BeneficeExpectancyState` per expected benefice (the
person in the role of the benefice, Rule 4.5). "*s.d. D*" is the date the source gives the
grant: a `fcx:contentDateRecord` on the factoid that asserts the grant, pointing to a
`time:GeneralDateTimeDescription` with `fcx:originalExpression` ("*25. apr. 24*"),
`time:hasTRS fcx:julianCalendar` and the Julian components; never the regest's terminal date
(Rule 2.9). "*vig. gr. expect.*" in a later act acknowledges the expectancy state
(`fco:acknowledges`). Later changes ("*perinde valere*", "*reval.*", "*mutatio gr.
expect.*") are graces of their own that refer to the grant; until they have a class, do not
attach what they add to the grant: in RG V 05146 the Magdeburg dignity, named only in the
perinde valere clause, is not initiated by the grant and keeps its own factoid. *(checked:
TF-expectancy-grant-date)* *(P-27, plan 2026-12-03; OQ-4 answered from the sources:
historians' Expektanz < Pfruendenvergabe < Gnadenerweis; in RG I-X 1,819 subentries cite
"*gr. expect. s.d. <date>*" and at least 956 register the grant itself, "*de gr. expect.*";
Boeselager 1999, p. 202: the date decided precedence among expectants)*

**Rule 6.10: Every inner act or state reaches its claim by one path.** An inner node gets
no assertion of its own, so its source, Fundstelle, run and status are those of the
assertion that claims the outermost act. Every node extracted under rules 6.1-6.6 (and
every state an asserted act acknowledges, initiates or terminates) must be reachable by

```sparql
?a (fco:assertsEvent|fco:assertsState)
   /(fco:acknowledges|rgo:confirms|fco:initiates|fco:terminates|rgo:mandatedAct|rgo:onAccountOf|rgo:anticipates)* ?n .
?a fco:hasSource ?regest .
```

The path gives provenance only: what the source says about the inner node is the last
relation on the path (ordered, presupposed, sought for, expected, brought about, ended), not that it
took place. A new nesting relation is added to this rule, to the comment of the FCO
event–state section and to the guard test NEG-content-node-without-claim, which fails while
any node is unreachable; TF-nested-claim-source resolves inner nodes of RG II 07996 to their
regest. *(Audit 2026-11-30, Q-16)*

## 7. Case notes

### RG VI 02029

> Henricus Sc(h)ulteti (Scultetus) et Johannes Pfluger presb. Spiren. dioc. litt. ap.
> abbrev.: de prov. Johannis sup. par. eccl. in Womszheim Spiren. dioc. (8 m. arg. ) vac.
> p. o. Johannis Fabri ac p. res. Henrici , qui litig. sup. ea contra Friderichum Honneken
> presb. Spiren. dioc. 12. oct. 1454 S 475 38rs.

| Text | Extract? | Note |
|---|---|---|
| Henricus, Johannes in the head | yes | joint petitioners; one attestation each for the whole vita: "*Johannis*", "*Henrici*" and "*qui*" in the regest are mentions of it (Rule 5.2) |
| presb. Spiren. dioc. | yes, per person | order + diocese (Rules 2.3, 2.4); the order is the role of the participation, `fco:inRole rgo:priest` (Rule 4.3) |
| litt. ap. abbrev. | yes, the title, per person | "curial office" only as an addition (Rule 3.1) |
| de prov. Johannis | yes | provision to Johannes only; Henricus is a petitioner but not the grantee |
| par. eccl. in Womszheim Spiren. dioc. | yes | benefice (office `rgo:parishRector`, Rule 3.2), institution (`rgo:ParishChurch`, Rule 2.11), place, diocese |
| (8 m. arg.) | yes | value of the parish church, as stated (Rule 2.5) |
| vac. p. o. Johannis Fabri | yes | vacancy by death; Fabri is a new person; not what he had (Rule 2.7) |
| ac p. res. Henrici | yes | vacancy by resignation; not what it ends (Rule 2.7) |
| qui litig. sup. ea contra Friderichum Honneken | yes | lawsuit (a state); both as "party to the suit", not plaintiff/defendant; no outcome (Rule 2.6) |
| Honneken presb. Spiren. dioc. | yes | order + diocese for Honneken |
| that Fabri held the church until his death | **no** | not stated (Rule 2.7) |
| a title state for Johannes | **no** | his participation in the provision is the title (Rule 2.1) |
| that Henricus won or held the church | **no** | not stated |
| that Johannes obtained possession | **no** | at most an inference (Rule 1.3) |
| the pope as grantor | **no** | Rule 2.2 |
| a state of Henricus's or Honneken's standing in the suit | **no** | the lawsuit is one state of both parties; what a party has is a holding or a title (Rules 2.6, 2.7) |

### RG V 01099, regest 1

> de vicar. ad alt. s. Juliane in colleg. eccl. b. Marie Erfforden. Magunt. dioc. (4 m. arg.)
> vac. p.o. Conradi Transfelt olim fam. Bonifatii [IX.]; n.o. par. eccl. s. Andree
> Erfforden., vicar. in par. eccl. s. Egidii Erfforden. et can. et preb. eccl. s. Petri
> Sultzen. Magunt. dioc. (insimul 6 m. arg.) 25. mart. 37 S 344 239vs, 5. apr. 1437 S 333 271v.

| Text | Extract? | Note |
|---|---|---|
| de vicar. … | yes | provision of the vicarage to Conradus: the RG's short form of a provision supplication (Rule 2.1); the provision `rgo:concernsBenefice` the vicarage, Conradus takes part as `rgo:grantee` (his title) and as petitioner |
| vicar. ad alt. s. Juliane in colleg. eccl. b. Marie Erfforden. | yes | vicarage, attached to the altar; the altar lies in the Kollegiatstift (Rule 2.12) |
| Magunt. dioc. | yes | the diocese of every place-named institution before it, on the institution (Rule 2.11) |
| (4 m. arg.) | yes | value of the vicarage (Rule 2.5) |
| vac. p.o. Conradi Transfelt | yes | vacancy by death (`rgo:hasVacancyReason`), Transfelt as `rgo:predecessor`, the vacancy `rgo:concernsBenefice` the vicarage; the provision acknowledges it (Rule 2.7) |
| Conradi Transfelt, Bonifatii [IX.] | yes, two mentions | each person its own span (Rule 5.1) |
| olim fam. | yes | familiarity, "olim" kept; no death (Rule 2.10) |
| n.o. par. eccl. …, vicar. …, can. et preb. … | yes | one clause on the provision with one reading, from "n.o." to "Magunt. dioc."; a holding of Conradus for each of the three benefices, derived from the reading (Rule 4.4), each benefice with the office it names (Rule 3.2) |
| (insimul 6 m. arg.) | yes | one joint value for the three (Rule 2.5b) |
| 25. mart. 37 S 344 239vs | yes | one source citation: this date with its Fundstelle (Rule 2.9) |
| 5. apr. 1437 S 333 271v | yes | a second source citation: this date with its Fundstelle (Rule 2.9) |
| that Transfelt is dead | **no** | "vac. p.o." states the vacancy by death; "olim" adds nothing (Rule 2.10) |
| that Transfelt held the vicarage | **no** | not stated (Rule 2.7) |
| a title state for Conradus | **no** | his participation as `rgo:grantee` in the provision is the title (Rule 2.1) |
| the pope as grantor | **no** | Rule 2.2 |

`rgi_transfelt.ttl` encodes every *yes* row of this table except the vacancy, which no test reads yet (a partial fixture, section "Where an extractor looks").

### RG IX 00185, regest 1

> Andreas (de) Geystingen rect. par. eccl. s. Michaelis in Geystingen Colon. dioc. in 82. sue
> et. an. constit. et Johannes Beirbruch de Siborch presb. d. dioc.: m. prov. d. Johanni de d.
> par. eccl. (90 fl. renen. ) vac. p. resign. d. Andree et assign. d. Andree pens. ann. 28 fl.
> renen. 12. oct. 1469 ( exped. 21. nov. 69 ) L 686 32r-33v.

| Text | Extract? | Note |
|---|---|---|
| Andreas … et Johannes … | yes | both petitioners: the resigning holder first, then the provisee (RG Bearbeitungshinweise, p. 43) |
| rect. par. eccl. s. Michaelis in Geystingen Colon. dioc. | yes | Andreas's holding of the parish rectorate (Rule 3.2); church, place, diocese (Rule 2.11) |
| in 82. sue et. an. constit. | **not yet** | ordinal year of life, not 82 completed years; no RGO term (RG-B.2; open-questions.md) |
| presb. d. dioc. | yes | Johannes's order and incardination (Rules 2.4, 4.3); "d. dioc." refers back to Cologne |
| m. prov. d. Johanni de d. par. eccl. | yes | the mandate is the grace; the ordered provision is its content (Rules 6.1, 6.8) |
| (90 fl. renen. ) | yes | value of the benefice in Rhenish florins, `rgo:rhenishFlorin` (Rules 2.5, 2.5a) |
| vac. p. resign. d. Andree | yes | vacancy by resignation, Andreas `rgo:predecessor`; not what he gave up (Rule 2.7) |
| et assign. d. Andree pens. ann. 28 fl. renen. | **not yet** | pension assignment ordered by the same mandate; no RGO term (open-questions.md) |
| 12. oct. 1469 | yes | the date on the regest's source citation, with its Fundstelle (Rule 2.9) |
| ( exped. 21. nov. 69 ) | yes | expedition date on the same source citation (`rgo:expedition-date`), not an event |
| that the provision was carried out, or that Johannes held the church | **no** | not stated (Rules 1.1, 6.1); the Camera later notes "n. habuit effectum" (RG IX 02666) |
| the pope as grantor, an executor | **no** | Rule 2.2; no executor is named |

### RG V 01928, head and regest 1

> Fredericus Gresser (Grosser, Gretzser) (de Konnigisse) cler. Magunt. dioc., fam. Jordani
> ep. Sabinen. card. de Ursinis (supplic.)
>
> de vicar. ad alt. in hosp. s. Crucis e.m. op. de Kenigisse (Konnigisse) Magunt. dioc.
> (3 m. arg., de iure patron. laic.) vac. p.o. Theoderici Herwig (Herwyck) 4. mai. 1434 S 301 79v.

| Text | Extract? | Note |
|---|---|---|
| Fredericus Gresser | yes | the person of the vita; petitioner and grantee of the provision (Rules 4.2, 4.9) |
| cler. Magunt. dioc. | yes | clerical status and diocese (Rules 2.4, 4.3) |
| fam. Jordani … card. de Ursinis | yes | familiarity between Fredericus and the cardinal; its own claim |
| Jordani ep. Sabinen. card. de Ursinis | yes, one mention | the name encloses the titles; "ep. Sabinen." is his see, "card." his office (Rules 3.2, 3.5) |
| (supplic.) | yes | makes the cardinal the `rgo:supplicant` of the supplications (Rule 4.9) |
| de vicar. … vac. p.o. Theoderici Herwig | yes | supplication for a provision; petitioner and grantee Fredericus, supplicant the cardinal |
| (3 m. arg., de iure patron. laic.) | yes | value and lay patronage, two claims (Rules 2.5, 2.5d) |
| that the cardinal is the petitioner | **no** | he supplicates for Fredericus; the petitioner is the one for whom the grace is asked |
| that the cardinal receives the vicarage | **no** | the grace is for Fredericus |

## 8. Run records

*(Decision, 2026-12-03, P-45. Requirements: CQ-D1 "ExtractionRun as a prov:Activity with
mandatory configuration metadata", CQ-B5 "an ingestion record ... so datasets built years apart
remain interpretable". Checks: shape `es:RunRecord`, tests CQ-D1, CQ-B5, NEG-run-record,
NEG-run-conforms-current, NEG-one-generating-act.)* Whoever extracts (a historian by hand, the
DMW, an agent in Claude Code, a script), every activity that generates content is recorded
the same way, so that its output can be read years later and compared across runs.

**Rule 8.1: Every generating activity carries a run record.** *(checked)* This covers
extraction runs (`fcx:ExtractionRun`; types `fcx:content-extraction`,
`fcx:entity-identification`) and inference acts (`hico:InterpretationAct` of type
`fcx:claim-inference`; not extraction runs, Rule 1.3).

| What | How |
|---|---|
| who | `prov:wasAssociatedWith` each software agent and the responsible person. A model's agent IRI ends in the model identifier (`rgi:Agent_LLM_claude-opus-5-5`); the model `prov:actedOnBehalfOf` the workflow or the person |
| guideline | exactly one `fcx:promptVersion`: by hand or by an agent, this profile pinned to a commit, `"src/guide/extraction.md@<commit>"`; in the DMW the version of the bound guideline or prompt |
| parameters | `fcx:parameterSettings`, only where the pipeline sets parameters (DMW); a hand encoding has none |
| module versions used | `prov:used` the `owl:versionIRI` of fco, fcx and rgo as the run worked with them |
| module versions conformed to | `dcterms:conformsTo` the `owl:versionIRI` of each module the output conforms to now (Rule 8.2) |
| when | `prov:endedAtTime`, an `xsd:dateTime` |
| kind | `hico:hasInterpretationType` and `hico:hasInterpretationCriterion` |

Every generated node has exactly one `prov:wasGeneratedBy`: its extraction run or, for an
inferred assertion, its inference act. A query for the act that produced a claim therefore
follows `prov:wasGeneratedBy` and does not require `fcx:ExtractionRun`. *(CQ-D1)*

**Rule 8.2: A migration moves `dcterms:conformsTo`, never `prov:used`.** When output is
migrated to new module versions (by hand or by script), `prov:used` keeps the versions the
run worked with: they say what the output was ingested under (CQ-B5). `dcterms:conformsTo` is
set to the versions the migrated output conforms to. The migration is noted in the file
header and in the CHANGELOG; git keeps the diff. No migration activity is minted: if it
generated the revised nodes, a node would have two generating acts; if not, "conforms now"
would need a path query with a negation. A fixture registered in `xd.toml` is migrated with
every release, so its runs name the current versions (test NEG-run-conforms-current).
*(Maintainer's practice in RG III 01482, file versions 0.2.0 and 0.3.0, 2026-10-14)*

**Rule 8.3: A run record completed afterwards comes from the encoding commit.** Where a
record is incomplete, take what is missing from the commit that first recorded the run's
output: `prov:used` the releases whose terms the output used then (normally those current at
that commit; where the iteration ended in a release, that release); `fcx:promptVersion` the
guideline file at that commit, pinned to the last commit that changed it; a missing end time
is the commit time, an upper bound, and a comment says so. *(This reproduces the records the
maintainer made for RG III 01482 and RG VI 02029. The versions current at a run's end time
would name rgo 0.2.0 for RG III 01482, which lacks 22 of its terms, and a profile without
the rules 4.1 and 4.2 that RG VI 02029 follows.)*

**Rule 8.4: An adjudication that interprets is typed as such.** An adjudication generates no
content; it records its reviewer and time (`fcx:Adjudication`). Where the decision itself
rests on grounds of its own (a criterion such as `rgo:editorial-convention`), it is also
typed `hico:InterpretationAct` with the type `fcx:adjudication-decision`, never
`fcx:content-extraction`. *(Scope note of fcx:Adjudication, 2026-07-23; rgi:Adjudication_1 in the
constructed illustration rgi_constructed.ttl; test NEG-adjudication-typed)*

**Rule 8.5: An adjudication names who decided and when.** *(checked)* Every `fcx:Adjudication`
names the agent or agents that decided with `prov:wasAssociatedWith` (IRIs; a joint decision
names all of them) and has exactly one `prov:endedAtTime`, an `xsd:dateTime` with a time zone
(`"2026-06-30T10:15:00Z"^^xsd:dateTime`). The derived status compares the decisions of
different agents and orders those of one agent (Rule 2.17); an adjudication without agent or
time counts for no one, and neither does its `fcx:setsAside`, so that who settled a reading
is always on record. A decision that changes an earlier one is a new adjudication; the
earlier one is kept. A settlement names the earlier adjudications whose decisions about the
nodes it decides it sets aside (`fcx:setsAside`), and decides those nodes itself. *(Shape es:AdjudicationRecord; test NEG-adjudication-record; owner
decision 2026-12-05, fcx 0.6.0)*
