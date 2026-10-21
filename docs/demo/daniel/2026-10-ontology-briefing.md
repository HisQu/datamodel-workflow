# Briefing: DMW on Daniel Motz's ontology stack

For Johannes, before the meeting with Daniel. Written 2026-10-21 (lane h3). It answers
"i need reasons why they might be different and why we don't take daniels proposed ones?"
and asks for the RG VI 02029 head question and the OMF findings to be "properly explained
… so i can actually confront him about it properly"
([verbatim](../../sources/johannes-intent-2026-10-21.md#verbatim)).

**How to read it.** Part 1 sets the scene. Part 2 goes through the disputed cases one by
one. Part 7 is the cheat sheet for the meeting. Every claim about Daniel's files was checked
in the files themselves (read-only clone `../.local/ontology-dev/`, commit `d084bada`), not
only in our summaries. File references are relative to `C:\Users\Johannes\Documents\DMW\`.
Anything not checked is marked **(not verified)**.

**State of our decisions.** The move runs on the orchestrator's provisional answers
([ontology-move.md §5](../rg/ontology-move.md#5-questions-for-johannes-and-daniel)). On
2026-10-21 Johannes approved three revisions: drop the bridge module (OMQ-11), re-run the
build-out Workflow instead of carrying campaign classes over (OMQ-3), and keep the FCO
mapping as RG project data (OMQ-2)
([verbatim](../../sources/johannes-intent-2026-10-21.md#follow-up-same-morning-verbatim)).
He also set the base: build strictly on FCO 0.7.0 and RGO 0.5.0 for now; deviations stay
open proposals in DMW for review. [Phase 3](../rg/ontology-move-phase-3.md) carries this
out: the bridge and the old core leave the RG model through DMW's own change sets, and old
runs stay readable through the versions in the history. Saved run 09 is input for the
build-out re-run, not its result.

## 1. Orientation

### Words you will hear

| Word | One plain sentence |
|---|---|
| Triple, Turtle | RDF stores every fact as a three-part sentence (subject, property, object); Turtle is the text format the `.ttl` files are written in. |
| IRI, namespace, prefix | Every term has a web-address-like name (IRI); terms that share a stem form a namespace, abbreviated by a prefix such as `rgo:`. |
| Class, individual | A class is a kind of thing (`rgo:VacancyEvent`); an individual is one member of a kind (the vacancy of the Womszheim church). |
| Subclass | "A is a subclass of B" means every A is also a B, so a query for B finds the As. |
| Property, domain, range | A property links two things; its domain says what kind the subject is, its range what kind the object is, and a reasoner *concludes* those kinds from any use. |
| Reasoner, OWL 2 RL | A reasoner draws the conclusions the definitions allow; OWL 2 RL is the rule set DMW's checks use. |
| Event, state | An event happens (a provision is granted); a state holds for a while (someone holds a benefice). |
| Factoid | One claim a source makes, kept separate from the world it describes, so it can be anchored, reviewed and rejected on its own. |
| Participation, role | People are attached to an event or state through a participation node that names their role in it (petitioner, party to a suit). |
| Value vocabulary | A fixed list of individuals used as values (Daniel's twelve vacancy reasons), instead of one class per value. |
| `skos:altLabel`, SKOS match | An alternative name of a term (Daniel puts register forms like `vac. p. o.` here); SKOS match properties say how close two terms in different vocabularies are. |
| Deprecated | A term kept so old data stays readable, marked "do not use any more". |
| SHACL shape | A data check: "every factoid must have a source", reported as a violation or warning. |
| Competency question (CQ) | A question the model must be able to answer, written as a SPARQL query (the RDF query language) with an expected result. |

### Daniel's stack

Three layers in `HisQu/Ontology-Development`, branch `rgo-0.5.0-rg-vi-02029`, commit
`d084bada` (2026-10-14), CC BY 4.0:

- **FCO 0.7.0** (Factoid Core Ontology): source-independent. Factoids, mentions of people
  anchored to exact character spans, events and states with participations, inferences as
  separate "assertions", identity as a revisable claim instead of `owl:sameAs`.
- **FCX 0.1.4** (extraction): the review lifecycle (`candidate`, `validated`, `rejected`,
  `superseded`), extraction runs, and the stated date of a regest (EDTF, Julian calendar).
- **RGO 0.5.0** (RG ontology, four files): vita, head and regest; RG events and states
  (provision, vacancy, litigation, dispensation, title, holding, expectancy); roles; value
  vocabularies such as the twelve vacancy reasons.
- Beside the files: an **extraction guide** (`src/guide/extraction.md`) of numbered rules on
  what becomes a claim, open **caveats** (`docs/caveats.md`), and two worked real vitae
  (RG III 01482, RG VI 02029), all `fcx:candidate`, "encoded by an LLM, not yet reviewed".
  No SHACL shapes.

### DMW's earlier RG model (`rg:`)

- **33 terms from v1's core**: `HisQu/Ontology-Development` as v1 checked it out
  (`core2duo`, commit `d9cb1be`), namespace `https://hisqu.de/ontology#`. This was an
  *earlier state of Daniel's own repository*. Daniel retired that namespace in RGO 0.3.0
  ("D-1 Namespace split-brain. Resolved", `src/ontology/mockup/README.md:145`).
- **23 terms the campaign added** on 2026-10-20 (21 classes, 2 properties;
  [campaign.md](../rg/campaign.md#results-2026-10-20) counts 19 classes). The process engineer
  (Codex, `gpt-6.1-sol`) proposed them in DMW's RG modelling runs on four entries
  (RG 3 58, RG 5 240, RG 7 441, RG 9 5046); the curator (Claude) audited and merged them.
  Each class needed a second entry as evidence. They are saved runs 03 to 06 in
  `v2/server/seed/rg/rg-derived/saved-runs/`.
- The campaign worked against the old core, **before** Daniel's 0.5.0 existed in DMW. So
  the disputes below are not "our design against his": they are what the agents found
  necessary for four entries, set against what Daniel decided for two other vitae.

### What DMW does now

```mermaid
flowchart LR
  T[Historians' taxonomy<br/>frozen reference, never imported] -. SKOS alignment .-> X
  F[FCO 0.7.0] --> R[RGO 0.5.0] --> X[RG extension rgx:<br/>only what RGO lacks]
  FX[FCX 0.1.4] --> R
```

- Daniel's six files are imported **unchanged**, pinned to `d084bada` (OM-CS-1, merged).
- What RGO lacks goes into an **RG extension**, prefix `rgx:`
  (`https://w3id.org/hisqu/rg-extension#`, local only), owned by the RG curators, offered to
  Daniel. A term he adopts is deprecated in favour of his `rgo:` term.
- The **historians' taxonomy** (v1 `main` `1390cd8`, `files/raw/rg_ontology.ttl`) stays a
  frozen reference: new terms align to it, nothing imports it.
- **OMQ-7 (c), provisional:** follow RGO wherever it decided differently, except where a
  competency question needs the distinction. Six old terms are held for that reason
  (`Vacancy`, `ProspectiveVacancy`, `ProvisionMandate`, `Petition`, `Death`, `Resignation`;
  [phase 2 §6](../rg/ontology-move-phase-2.md#6-flags-for-johannes-and-daniel)).

**So the honest short answer to "why don't we take Daniel's?" is: we do, by default.** The
six are *held*, not rejected. Part 2 shows that in most cases Daniel's model is the better
one, and that in two or three it loses something a question needs.

## 2. OMQ-7: where RGO decided differently

Evidence for the campaign side: `rgo-assertions.ttl` below means
`v2/server/seed/rg/rg-derived/items/ontology-modules/rgo-assertions.ttl` (the old classes);
"run 05" means `saved-runs/05-modelling-rg7-10700441.json`. Daniel's side:
`rgo_events.ttl` means `.local/ontology-dev/src/ontology/rgo_events.ttl`.

### 2.1 Vacancy: a state or an event?

- **RG text:** "decan. eiusdem eccl. vac. per ob. Mensonis" (RG 3 58).
- **Campaign:** `rg:Vacancy`, a **state**: "A state in which an office or benefice lacks an
  incumbent" (`rgo-assertions.ttl:199`). Proposed in run 03 for RG 3 58, second entry RG 3 230.
  The agent's reason was practical: "I'll keep the noble-origin and vacancy states separate".
- **RGO:** `rgo:VacancyEvent`, an **event**: "A benefice becoming vacant, as given in an RG
  structural element as the ground of a provision" (`rgo_events.ttl:459`). The vacancy
  `fco:terminates` the old holder's holding state; the provision `fco:acknowledges` the
  vacancy; the reason comes from a value vocabulary (`rgo_events.ttl:480-488`).
- **What it changes:** RGO's event links into the rest of the life cycle (holding ends, title
  begins, provision rests on the vacancy). The campaign's state links to nothing; RG 3 58's
  notes admit "causal links … remain prose". No competency question needs the state reading.
- **Verdict:** **Daniel's is simply better.** Adopt `rgo:VacancyEvent`.
- **Ask:** nothing on the kind. Keep the vacancy for 2.2.

### 2.2 Prospective vacancy (`vacat.`)

- **RG text:** "de mai. vicar. … vacat. p. resign. Johannis Wedel" (RG 7 441, third notice):
  the vicarage *will become* vacant. `vac.` reports a vacancy; `vacat.` announces one.
- **Campaign:** `rg:ProspectiveVacancy`, subclass of `rg:Vacancy`: "described by the source
  as still to occur" (`rgo-assertions.ttl:150`). In run 05 the curator confirmed the reading
  (entry 16): "'vacat. p. resign.' a vacancy that will occur by resignation". The same run
  created the CQ **"Can a regest distinguish an existing vacancy from a prospective vacancy
  while preserving each notice's exact wording, dating evidence and separate archival
  witness?"** (expected: yes; `competency-questions/can-a-regest-distinguish-…json`).
- **RGO:** both forms collapse. `rgo:VacancyReason` is "The reason for which a benefice has
  become vacant (vac.) or will become vacant (vacat.)" (`rgo_events.ttl:1143`); the reason
  `rgo:vacancy-by-death` carries both "vac. p. o." and "vacat. p. o." (`rgo_events.ttl:1180`).
  Nothing in RGO records which one the text said.
- **What it changes:** under RGO the CQ can only be answered by string-matching the anchored
  text for "vacat.", which the [audit](../rg/campaign-audit-2026-10-20.md) already flagged
  as weak ("The vacancy query additionally requires specific lexical strings").
- **Fair to Daniel:** the campaign's own model was flawed too. The audit (A9): a
  prospective vacancy as a subclass of a state "whose definition describes actual absence of
  an incumbent" is contradictory; "choose whether Vacancy is temporally neutral, or model
  prospective claims with explicit temporal/modality context."
- **Verdict:** this is the strongest case for keeping a distinction. Not as the campaign's
  subclass, but as one marker on Daniel's event.
- **Proposal:** keep `rgo:VacancyEvent`, add a marker for "announced, not yet occurred"
  (for example a boolean or a two-value vocabulary, stated/announced). Daniel's
  `rgo:BeneficeExpectancyState` is "directed at a future vacancy" (`rgo_events.ttl:682`), so
  a prospective vacancy already matters in his model.
- **Ask Daniel:** "Your vacancy reasons cover *vac.* and *vacat.* alike. How should a regest
  say that a vacancy is announced, not reported? Would a marker on `VacancyEvent` do?"

### 2.3 Petition: event or role?

- **RG text:** "m. (supplic. capit. eccl. Monast.) prov. super decan." (RG 3 58): the chapter
  of Münster petitions for Henricus van Buren.
- **Campaign:** `rg:Petition`, an **event** with roles `petitioner` and `beneficiary`
  (`rgo-assertions.ttl:143`). Evidence RG 3 58 and RG 3 230 ("supplic. Wladislao rege
  Polon."). The CQ **"Which petitions were made on behalf of someone other than the
  petitioner, and by whom?"** came from the curator's audit in run 03, which asked for a
  general question in place of four person-specific ones.
- **RGO:** `rgo:petitioner` is a **role on the grant itself**: "The role of a person who
  approaches the curia with a petition, in a grant of grace (e.g. rgo:ProvisionEvent). The
  petitioner is not necessarily the grantee" (`rgo_events.ttl:1307`). Daniel's example is
  exactly this case: in RG VI 02029 both men petition, "the provision is granted to Johannes
  only". The role is "asserted on the act, not derived from the position in the head"
  (`rgo_events.ttl:1320`).
- **What it changes:** the CQ is still answerable: a provision whose `petitioner` participant
  differs from the participant in the benefice's role. One node fewer per regest. A separate
  event would only pay off for a petition that was *not* granted, and Daniel's rule 2.1 says
  an S-register "de prov." is a granted grace (`src/guide/extraction.md:54`).
- **Verdict:** **Daniel's is better.** Rewrite the CQ against `rgo:petitioner` (planned in
  OM-CS-6).
- **Ask Daniel:** "For a grace that is not a benefice (a dispensation, an indulgence), what
  role does the grantee take? RG 3 58's chapter petitions for someone else; we need the
  'someone else' in every kind of grace."

### 2.4 Death

- **RG text:** "vac. per ob. Mensonis" (RG 3 58); "vac. p. o. Johannis Kuster" (RG 7 441).
- **Campaign:** `rg:Death`, an **event**, "without implying that the date of the register
  notice is the date of death" (`rgo-assertions.ttl:68`). The point was dating: RG 3 58's
  notes list "death date" among the unknown facts, and the CQ "Which notice claims carry a
  dating fragment, and which events do those claims assert?" must not give "15 mart. 1410"
  to Mensonis's death.
- **RGO:** no death event. The deprecated `rgo:VacancyByDeath` still states the reason:
  "The death itself is not modelled as a separate event: the RG mentions it only as the
  ground of the vacancy" (`rgo_events.ttl:520-522`). Today a vacancy carries
  `rgo:hasVacancyReason rgo:vacancy-by-death`, and the dead holder joins the vacancy "in the
  role of the vacated benefice" (`rgo_events.ttl:461`).
- **What it changes:** "who died, according to which regest" is still answerable (holders of
  vacancies by death). The dating worry disappears: FCX dates only the regest, never the
  event. What is lost: deaths that are *not* a vacancy ground. The historians' own `Tod` is
  an event, recorded "als terminus ante quem für ihren Lebensstatus", and their examples
  include "quond." and "defuncti in curia" in a surrogation (RG IV 00246) (historians'
  taxonomy, `historians-taxonomy.md:6975`).
- **Verdict:** **follow Daniel** for "vac. p. o.". For "quond." (deceased, no vacancy) the
  extension candidate `rgx:DeceasedStatus` (part 5) covers it.
- **Ask Daniel:** "Your reason ('the RG mentions it only as the ground of the vacancy') sits
  on a deprecated class. Is it still the rule? How do you want *quond.* or *defunctus* outside
  a vacancy expressed?"

### 2.5 Resignation

- **RG text:** "vac. p. resign. quond. Johannis Middelman" (RG 7 441); in RG VI 02029
  "ac p. res. Henrici, qui litig. sup. ea contra Friderichum Honneken".
- **Campaign:** `rg:Resignation`, an **event**: "A renunciation of an office, benefice or
  associated right, which a source may describe as completed or prospective"
  (`rgo-assertions.ttl:178`). RG 7 441 has three. The historians also model `Resignation`
  as an event (`historians-taxonomy.md:6950`).
- **RGO:** only a vacancy reason, `rgo:vacancy-by-resignation`, "possibly in return for a
  pension" (`rgo_events.ttl:1186-1191`). Deliberately: rule 2.7 says "vac. … p. res. N."
  "does **not** state what N. gave up: a holding, a title, or only a disputed claim"
  (`src/guide/extraction.md:94`). His caveat "What does a resignation give up? (to resolve
  with Nico)" ends: "No `ResignationEvent` class yet" (`docs/caveats.md:87`).
- **What it changes:** no current DMW CQ needs the event. Daniel's caveat notes that the
  historians' CQ C.14 lists Resignation as its own kind of benefice transaction, so a later
  CQ will.
- **Verdict:** **Daniel's caution is right** for "vac. p. res.". The campaign's class claimed
  more than the text says. Gap: a regest whose *subject* is a resignation (historians'
  example "de resign. benef.", RG III 00034) has no place in RGO yet.
- **Ask Daniel:** "When Nico answers, will a resignation become an event? Until then, how
  should a regest that *is* a resignation be encoded?"

### 2.6 `m. prov.`: a mandate to provide

- **RG text:** "m. (supplic. capit. eccl. Monast.) prov. super decan." (RG 3 58, L 138 69v);
  in RG 9 5046 "de prov. si neutri … S 624 175rss, m. (exped. 21. mai. 68) L 667 …".
- **Campaign:** `rg:ProvisionMandate`, "An event in which an authority orders provision …
  without asserting that the commanded provision or installation was executed"
  (`rgo-assertions.ttl:157`). The agent was unsure from the start; in run 03 it wrote:
  "'m.' remains uncertain because its expansion is not supplied; I provisionally marked it
  as a mandate event." The curator accepted it.
- **RGO:** `rgo:ProvisionEvent` lists the formulas "de prov.", "de prov. si neutri", "de nova
  prov." (`rgo_events.ttl:86`); not "m. prov.". It covers both stages: "the petition was
  granted or the letter of grace was issued".
- **The historians' reading** (`historians-taxonomy.md:3009`): `Mandat` (trigger "m.") is an
  *expedition modality*: the act is to be carried out "durch eine vor Ort handelnde Person,
  insbesondere einen Exekutor", and the letter is addressed to that person. On that reading
  "m. prov." is a provision issued as a mandate, not a separate act. RG 9 5046 fits it: the
  "m." follows the S-register grant and points to the letter register (L).
- **What it changes:** on the historians' reading, the campaign's model counts one provision
  twice in RG 9 5046 (a si neutri event and a mandate event). Under RGO it is one `ProvisionEvent`; what is lost is
  only *how* it was expedited.
- **Verdict:** **lean to Daniel**, plus a modality marker. Our reading of "m." follows the
  historians' taxonomy; a historian should confirm it **(not verified with a historian)**.
- **Ask Daniel:** "Is *m. prov.* a `ProvisionEvent` for you? Rule 2.1 covers S-register
  'de prov.'; does an L-register *m. prov.* also initiate a title? Will RGO record the
  expedition modality (the historians' `Expeditionsmodalitaet`)?"

### 2.7 "si neutri": a conditional provision

- **RG text:** "de prov. si neutri de eisdem (6 m. arg.)" (RG 9 5046); Daniel's own example
  "de prov. si neutri de prepos. eccl. b. Marie Traiect." (RG IV 06680).
- **Campaign:** `rg:ProvisionSiNeutri`: "A provision conditional on neither opposing litigant
  having a right to the disputed benefice, without asserting that the condition was met"
  (`rgo-assertions.ttl:164`). Run 06 used it in the CQ **"Can a regest retain separate dating
  fragments and archival witnesses for a conditional provision and a letter expedition?"**
- **Historians:** "eine besondere Form der nova provisio, die bei einem laufenden
  Pfründenprozess erbeten wird"; it takes effect only if neither party has a right
  (`historians-taxonomy.md:3826`; and the editorial note on "Prozessausgang, bei dem keiner
  Recht bekommt": "Nur in diesem Fall werden die Provisionen si neutri, si nulli, surrogatio
  ad ius wirksam").
- **RGO:** a plain `ProvisionEvent`, and every provision "gives the grantee a title … (ius ad
  rem; fco:initiates rgo:BeneficeTitleState)" (`rgo_events.ttl:88`).
- **What it changes:** under RGO a si neutri grant asserts a title **unconditionally**, which
  is more than the text says. That clashes with Daniel's own rule 1.1 ("If the text does not
  say it, it is not a factoid") and touches his rule 1.4: a statement that holds only under
  a condition. Here the condition is *stated* by the source, not assumed, which his
  possible-worlds sketch (`docs/idea.md:47`) does not cover yet.
- **Note for us:** phase 2's bridge mapped `rg:ProvisionSiNeutri` to `rgo:ProvisionEvent`
  (the bridge is gone since phase 3; RG history `4ffb9bc2ed8a.json`) although a CQ uses it.
  Under OMQ-7 (c) the distinction is held: the label follows RGO 0.5.0, and si neutri as
  its own provision form stays an open proposal citing that question (phase 3, P3-CS-7).
- **Verdict:** **the campaign has a point.** Not necessarily as a subclass: a "provision
  form" value vocabulary (simple, nova, si neutri, si nulli) would follow Daniel's own
  pattern for vacancy reasons and marital status, and cover 2.6 to 2.8 at once (our
  proposal).
- **Ask Daniel:** "Should a si neutri provision initiate a title? If not, how does RGO mark a
  grant whose effect depends on a condition the source states?"

### 2.8 "de nova prov.": a renewed provision

- **RG text:** "de nova prov. de perp. vicar. in par. eccl. s. Johannis bapt. in op.
  Luneburg" (RG 7 441).
- **Campaign:** `rg:RenewedProvision`, defined thinly ("A renewed provision to a benefice,
  without by itself asserting a petition, mandate, grant or installation",
  `rgo-assertions.ttl:171`). No CQ uses it.
- **Historians:** a renewed provision of a benefice "die der Supplikant bereits früher
  erworben hat", requested "meistens bei drohendem Rechtsstreit"
  (`historians-taxonomy.md:3223`).
- **RGO:** a formula of `ProvisionEvent` (`rgo_events.ttl:86`).
- **What it changes:** RGO loses the implication that the petitioner already had the
  benefice. No current question asks for it.
- **Verdict:** **follow Daniel**; record the form in the provision-form vocabulary if he
  accepts 2.7's proposal.
- **Ask Daniel:** bundle with 2.7.

### 2.9 Summary

| Case | Better model | Needs from Daniel |
|---|---|---|
| Vacancy as event | Daniel | nothing |
| Prospective vacancy | neither as is | a "announced" marker on `VacancyEvent` |
| Petition | Daniel | grantee role for non-benefice graces |
| Death | Daniel (vacancy deaths) | deaths outside vacancies |
| Resignation | Daniel (for now) | outcome of the caveat with Nico |
| `m. prov.` | Daniel, plus modality | is it a provision; expedition modality |
| si neutri | campaign's point stands | conditional grants; no unconditional title |
| de nova | Daniel | provision-form vocabulary (with si neutri) |

## 3. The RG VI 02029 head question (OMF-8)

**What a vita, head and regest are.** The RG prints one *Petentenvita* (petitioner's vita)
per person: a **head** naming the person, with title, order and diocese, followed by the
**regests**: one short summary per papal register entry, separated in print by " - ". RGO
has the same three: `rgo:PetitionerVita`, `rgo:PetitionerVitaHead` ("containing the
biographical and social information about the petitioner"), `rgo:Regesta`
(`rgo_bibliography.ttl:153-213`). Facts placed on the head are about the person for the whole
vita; facts in a regest are what that one entry says, with its date.

**What RG_data shows** (`components/RG_data/rg_json/rg6.json`, entry `10602029`, and
`rg_xml/rg6.xml`): head **"Henricus Sc(h)ulteti (Scultetus)"**, then **eight** regests from
1449 to 1454. Regest 6 begins "et Ciriacus Lecksteyn cler. Argent. dioc.: de prov. Ciriaci
…"; regest 8, the last, begins **"et Johannes Pfluger presb. Spiren. dioc. litt. ap.
abbrev.: de prov. Johannis sup. par. eccl. in Womszheim …"**.

**What Daniel's file shows** (`rgi_RG_VI_02029.ttl:126` and `:136`):

| | Daniel | RG_data |
|---|---|---|
| Head | "Henricus Sc(h)ulteti (Scultetus) **et Johannes Pfluger presb. Spiren. dioc. litt. ap. abbrev.**" | "Henricus Sc(h)ulteti (Scultetus)" |
| Regest | one regest, numbered /1, starting "de prov. Johannis …" | regest 8 of 8, starting "et Johannes Pfluger … abbrev.: de prov. Johannis …" |
| Spacing | "(8 m. arg. )" | "(8 m. arg.)" |

Character by character, the rest of the regest is identical. The difference is the split
point (60 characters moved from the regest into the head) and one extra space. Daniel's
source was his annotation document, which prints the passage exactly as his head plus
regest (`src/ontology/mockup/RG III 01482 etc..docx`, section "RG VI 02029"). Where that
passage came from is **(not verified)**; it may be RG Online's view of a single regest,
which repeats the head. His file comment says "The RG prints the head and the first regest
in one line, separated by ':'" (`rgi_RG_VI_02029.ttl:120`); for this vita it is the eighth.

**Why it matters.**

1. **Who the vita is about.** With Pfluger in the head, he is a petitioner of the whole vita
   (Daniel's label: "petitioners' vita of Henricus Schulteti and Johannes Pfluger"). In
   RG_data he joins Henricus for one 1454 petition only. Completing the vita (OMQ-10) on
   Daniel's split would make Pfluger a party to the 1449 to 1452 entries too.
2. **Whose attributes.** Daniel applies "presb. Spiren. dioc. litt. ap. abbrev." to both men
   (rule 2.3, "Usually it applies to both, but this is a reading"), and attaches the four
   factoids to the head (`rgi_RG_VI_02029.ttl:128-131`): Henricus a priest of Speyer and an
   abbreviator, vita-wide. In RG_data the phrase follows Pfluger inside the 1454 regest, the
   same "et + name + attributes:" pattern as regest 6 for Ciriacus; and regest 3 calls Henricus
   "cler. Magunt. dioc." in 1450. This *suggests* the attributes describe Pfluger only. It
   does not prove it; a historian decides.
3. **Anchors.** Every mention is anchored by character offsets counted from the start of its
   fragment. With a different split all offsets move: "Johannis Fabri" starts at 85 in
   Daniel's regest and at 144 in RG_data's. His encoding cannot be laid onto DMW's
   documents without re-anchoring (OMQ-9).

**Ask Daniel:** "RG_data has Pfluger at the start of the eighth regest, not in the head. Which
text did you encode from, and do you agree the split follows RG_data? If so, do the priest
and abbreviator factoids for Henricus stand?"

**Check it yourself:** `python -c "import json;d=json.load(open('components/RG_data/rg_json/rg6.json',encoding='utf-8'))['10602029'];print(d['header']);print(d['subentries']['1']['text'].split(' - ')[7])"`.

## 4. Findings OMF-1 to OMF-10

Paths below are under `.local/ontology-dev/` unless stated.

**OMF-1 `fco:hasSource` is used on mentions.** *Found:* its domain is `fco:Factoid`
(`src/ontology/fco.ttl:844`), but 48 mentions use it (41 explicit, 7 coreferent; e.g.
`src/ontology/mockup/rgi_RG_VI_02029.ttl:279`). *Why it matters:* a reasoner concludes from
the domain that every such mention *is a factoid*, against his README: mentions are "kept
distinct from propositional factoids" (`mockup/README.md:47`). Queries for factoids then
return name mentions; DMW's factoid shape warned on all 48 ("asserts an event or state"). *Verify:* the two lines above.
*Fix:* widen the domain to `fco:ExtractedContent`, or use `prov:wasDerivedFrom` (the parent
property) on mentions. *Sure:* high; counted with rdflib today.

**OMF-2 The import names the wrong IRI.** *Found:* FCX and RGO import `<https://hisqu.de/fco#>`
(`fco_extraction.ttl:56`, `rgo_core.ttl:37`); FCO's ontology IRI is `<https://hisqu.de/fco>`
(`fco.ttl:32`). Also `rdfs:isDefinedBy` is `…/fco#` and `…/fcx#` with a hash but `…/rgo`
without. *Why:* a tool that follows imports looks for an ontology that does not exist under
that name; the hash/no-hash mix breaks "which terms does this ontology define". *Fix:* drop
the `#` in both imports; pick one form for `isDefinedBy`. *Sure:* high.

**OMF-3 Three RGO files have no ontology header.** *Found:* `rgo_bibliography.ttl`,
`rgo_events.ttl`, `rgo_geo.ttl` contain no `owl:Ontology`; only `catont.sh` glues them to
`rgo_core.ttl`. *Why:* DMW loads files one by one, so only one of RGO's four files carries
the version 0.5.0; the others cannot be pinned by their own version. *Verify:*
`grep -c owl:Ontology src/ontology/rgo_*.ttl` gives 1 only for `rgo_core.ttl`, 0 for the
other three. *Fix:* a header
per file, importing `rgo_core`. *Sure:* high.

**OMF-4 RGO imports a vocabulary that does not resolve.** *Found:* `rgo_core.ttl:36` imports
Viewsari; his README's D-4 says it "does not resolve publicly" (`mockup/README.md:148`).
*Why:* anyone loading RGO with imports switched on gets an error. *Fix:* drop the import or
ship a local copy. *Sure:* high (from his own note; we did not fetch the URL).

**OMF-5 The mockup README is out of date.** *Found:* it says "fco.ttl … 0.4.0 draft"
(`mockup/README.md:9`; the file is 0.7.0), lists a `rgo_provenance.ttl` that does not exist
(`:10`), and says "no reasoner, Turtle parser, or `robot report` run has been executed"
(`:151`). *Why:* readers and agents take the README as the guide. DMW's run: all files parse,
OWL 2 RL finds them consistent ([ontology-move §1.5](../rg/ontology-move.md#15-load-and-check-results);
not re-run for this briefing). *Fix:* update the three lines. *Sure:* high.

**OMF-6 A clause reading uses an assertion-only property.** *Found:* `fcx:sourceMarkedUncertain`
has domain `fco:Assertion` (`fco_extraction.ttl:379`); it is used on
`rgi:Reading_NonObstance_Provision_Zadelman` (`mockup/rgi_RG_III_01482.ttl:1401`, value at
`:1417`), typed only `oa:Annotation` and `prov:Entity`. *Why:* clause readings (rule 4.4)
have no FCO class; the reading becomes an assertion only by side effect (it also carries
`fco:hasSource`, so OMF-1 makes it a factoid). *Fix:* give clause readings a class, or move
the flag. *Sure:* high.

**OMF-7 Ordination participations have no role.** *Found:* the three ordination states in RG VI
02029 attach the person without `fco:inRole` (e.g. `rgi_RG_VI_02029.ttl:690-698`). Daniel
knows: rule 4.3 "Open (proposed, not yet decided): … `rgo:statusHolder`"
(`src/guide/extraction.md:136`). *Why:* his own rule 4.2 says "A participation without a role
is a gap in the vocabulary"; DMW's role shape reports 3 violations. *Fix:* adopt
`rgo:statusHolder`. *Sure:* high; this is a nudge, not a discovery.

**OMF-8 The head/regest split of RG VI 02029.** See part 3. *Sure:* high on the text
difference; the reading of the attributes is for a historian.

**OMF-9 `skos:altLabel` mixes kinds of names.** *Found:* of RGO's 75 alternative labels, 73
are Latin, but they mix register forms ("vac. p. o.", "gr. expect."), expanded Latin
("vacatio", "gratia expectativa"), legal concepts ("ius ad rem", `rgo_events.ttl:635`) and
modern synonyms ("Bittsteller", "supplicant", `rgo_events.ttl:1302`). *Why:* DMW uses the
register forms as triggers to find terms in the text, and checks that each trigger occurs in
the corpus. "ius ad rem" never occurs in a regest; the campaign's curator had ruled
"Triggers are the register's word forms" and dropped expanded Latin (run 03). Daniel's
caveat "When using abbreviations" (`docs/caveats.md:77`) points the same way. *Fix:* a
register-form subproperty of `skos:altLabel`. *Sure:* high on the mix; the fix is our
proposal.

**OMF-10 What RGO lacks.** The extension candidates of part 5. *Sure:* medium: they come
from four entries and a lexical shortlist, not a full corpus search.

## 5. The eleven `rgx:` extension candidates

Proposed by Codex in saved run 09 (`saved-runs/09-om-cs-3-rg-extension.json`), change set
"OM-CS-3: RG extension for eleven campaign classes, with their alignment", **open, not
merged**. Nine come from the campaign, two (`BullReading`, `GraceExtension`) from an unmerged
run on RG 6 10605564. Under Johannes's revised OMQ-3 they will be re-derived by re-running
the build-out Workflow on Daniel's stack; this list is the evidence of what RGO lacks today.

| Term (parent) | Register form | Why RGO lacks it | Question for Daniel |
|---|---|---|---|
| `AcademicQualification` (state) | `mag.`, `bac.`, `lic.` | no degree state; RGO has `OrdinationState` for orders only | A state plus a degree vocabulary, like `OrdinationState`? |
| `BeneficeAcceptance` (event) | `acc.` | RGO has the expectancy, not the act of accepting under it | Is acceptance an event, or does it start a title? |
| `BeneficeIncompatibility` (state) | `incompat.` | appears only inside `DispensationEvent`'s definition | Needed as its own term, or a clause of the dispensation? |
| `BirthImpediment` (state) | `def. nat.` | no impediments at all | A state? How does a dispensation point to the impediment it lifts (`rgo:setsAside` is for non-obstance clauses only)? |
| `BullReading` (event) | `l. b.` | no register-procedure acts | Does RGO want curial procedure steps? |
| `Concession` (event) | `conc.` | no general grant; his caveat "How should a grant be modeled?" is open | Will RGO add a general grant above provision, dispensation, indulgence? |
| `DeceasedStatus` (state) | `quond.` | death only as a vacancy reason (2.4) | Acceptable as a state? |
| `GraceExtension` (event) | `exten.` | no amendment of an earlier grace | Same as `Concession`? |
| `LetterExpedition` (event) | `exped.` | no expedition act; RG 9 5046 "exped. 21. mai. 68" | With 2.6: one expedition model? |
| `NobleOrigin` (state) | `de nob. gen.` | no social standing | A state plus a standing vocabulary? |
| `UnlawfulBeneficeHolding` (state) | `indebite occup.`, `intrusum` | `BeneficeHoldingState` is ius in re, which an intruder lacks | Where does an intruder's possession go? |

**The `lic.` homonym (AL-3).** AL-3 is DMW's check that two terms do not share a register
form. `lic.` is a trigger of `rgx:AcademicQualification` ("lic. in decr.", licentiate) and,
in the historians' taxonomy, of `Erlaubnis_licentia`, a papal permission
(`historians-taxonomy.md:1521`; in the register, for example "de lic. erig. capel.").
The proposal records it as a homonym the merging curator must acknowledge
(`skos:editorialNote` on `rgx:AcademicQualification`). The historians flag the same problem
for "res." (resignatio or reservatio, `historians-taxonomy.md:6950`). **Ask Daniel:** how RGO
will disambiguate register forms by context, as his own caveat asks.

**Two small points in the proposal.** `rgx:DeceasedStatus` aligns to `rgo:VacancyByDeath`,
which Daniel deprecated; it should point to `rgo:vacancy-by-death`. And "only the supplied
lexical shortlist was consulted" (`dmwt:noReferenceMatch`): the taxonomy matcher did not run.

## 6. How to show this in DMW

- **Reviews** (`/reviews` in the RG project): the open change set "OM-CS-3: RG extension for
  eleven campaign classes, with their alignment". Its page shows the triple diff, the **term
  alignments** panel (each class's SKOS matches to RGO and the taxonomy), and the checks: the
  AL-3 `lic.` finding and the AL-5 warnings for register forms without an occurrence.
- **Threads:** "OM-CS-3: RG extension for eleven campaign classes (Codex, second run)",
  saved run 09: the brief, the curator's shortlist and the agent's reasoning per class.
- **Ontology:** Daniel's six merged modules, so `rgo:VacancyEvent`, `rgo:petitioner` and the
  vacancy reasons can be opened as term pages. The old `rg:` terms and the bridge have
  left the model (phase 3); their versions are in the history.
- The **OMQ-7 change set** (the held terms resolved after this meeting) is planned as an MVP 4
  case for a second demo with Daniel: "We can do that as an MVP 4 case for another demo with
  Daniel" ([verbatim](../../sources/johannes-intent-2026-10-21.md#verbatim)).

These pages were not opened on a running server for this briefing **(not verified live)**;
the seed acceptance of 2026-10-21 replayed run 09's open change set
([phase 2 §1](../rg/ontology-move-phase-2.md#1-status)).

## 7. Cheat sheet: questions for Daniel, in order

Start with what he will agree to, end with what needs historians.

1. **Thanks and frame.** DMW now builds on your stack, pinned at `d084bada`, imported
   unchanged. Where you decided differently we follow you by default; six old terms wait
   on this conversation.
2. **OMF-2, OMF-3, OMF-5** (housekeeping): import `fco` without `#`; one `isDefinedBy` form;
   a header per RGO file; README update. Will you take pull requests for these?
3. **OMF-1:** mentions use `fco:hasSource`, so they become factoids. Widen the domain to
   `fco:ExtractedContent`, or use `prov:wasDerivedFrom`?
4. **OMF-6:** clause readings need a class before they can carry `sourceMarkedUncertain`.
5. **OMF-7:** is `rgo:statusHolder` coming?
6. **OMF-4:** drop or vendor the Viewsari import?
7. **Head of RG VI 02029 (OMF-8):** RG_data has Pfluger at the start of regest 8. Which text
   did you encode from? Do the priest and abbreviator factoids for Henricus stand?
8. **Prospective vacancy:** how should a regest mark *vacat.* (announced) against *vac.*
   (reported)? A marker on `VacancyEvent`?
9. **si neutri:** should a conditional provision initiate a title? How is a condition the
   source states encoded (next to rule 1.4)?
10. **Provision forms:** would a value vocabulary (simple, nova, si neutri, si nulli) suit
    you, like the vacancy reasons?
11. **`m. prov.`:** a `ProvisionEvent`? Will RGO record the expedition modality?
12. **Petition:** what role does the grantee of a non-benefice grace take?
13. **Death:** is "the RG mentions it only as the ground of the vacancy" still the rule? How
    to express *quond.*?
14. **Resignation:** what came of the question for Nico? How to encode a regest that *is* a
    resignation?
15. **Extension (part 5):** which of the eleven would you adopt into `rgo:`? Where does an
    intruder's possession go? How should RGO disambiguate `lic.` and `res.`?
16. **Register forms (OMF-9):** a subproperty of `skos:altLabel` for forms that occur in the
    text?
17. **Release:** when will you tag, so DMW can repin from a commit to a release?
