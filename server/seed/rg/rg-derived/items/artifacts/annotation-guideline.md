<!-- dmw-artifact/1 -->
<!-- item_id: 01a15806-d722-75c5-a78e-28c778ca98ac -->
<!-- name: Annotation guideline -->
<!-- description: The annotation guideline rendered from the RG label list and the ontology, with each label's meaning, trigger forms and examples. -->
<!-- media_type: text/markdown -->
<!-- schema: markdown -->
<!-- derived_from: 01a15888-b3a3-7388-8a8c-ce93a1eb5169@ad29334f1231e46b18894e8ffdf5a4bc4abb13f3 -->
<!-- derived_from: 01a15806-d722-75c5-a78e-28c64e2dc86f@5f5389a6d0c91375dd7c2c7ae71add7d1df4d6bf -->
<!-- derived_from: 01a158b0-3cd3-70b5-975c-0f5b1c20c838@0e8d9a585892a8cc9e6e5e40f8fc7302bfcc7df6 -->
<!-- derived_from: 01a15806-d722-75c5-a78e-28ca80ecc384@62c12b44472dba89d3a44914689d2ef43857c6bf -->
<!-- derived_from: 01a15806-d722-75c5-a78e-28cbd3a18305@4a573d3dcc9b998b0a0899a53aa229b6c077799a -->
<!-- derived_from: 01a15806-d722-75c5-a78e-28cc6ab1ba44@a5915c25818bb2cd8cbe5774456291d32a8a43bb -->
<!-- derived_from: 01a15806-d722-75c5-a78e-28cd84a22a13@6551d7706aa2d74ec375bb170f0c358db20060ab -->
<!-- derived_from: 01a15806-d722-75c5-a78e-28ce36204c2f@1ae985a442483a81d47b72938e503e60e9c1abb3 -->
<!-- derived_from: 01a15806-d722-75c5-a78e-28cfd6581ca4@9909872a738d6174a36b5a8747d81adffdedbebc -->

# Annotation guideline: RG core labels (v1)

Die neun übernommenen Kernlabels (CO-8), ergänzt um spezifische Klassen mit RG-Triggern aus der geprüften Ontologie, für die Annotation ausdrücklich genannter Sachverhalte.

## General principles

* Annotate only what the text states explicitly. Leave implied things untagged.
* Prefer recall with fidelity to the text: tag every span a label fits, including spelling variants, inflections and abbreviations, not only the examples shown.
* Spans of different labels never overlap. In doubt, choose the label the text's own words support best.
* Abbreviation stops belong to the span.
* The examples are illustrations, not a closed list. The text to tag is in **bold**.

## Category: Actor

### Label: Person (`person`)

* **Ontology terms:** `https://hisqu.de/ontology#Person`

#### Description

Diese Klasse umfasst Personen, die das Potenzial haben, absichtliche Handlungen auszuführen, für die jemand verantwortlich gemacht werden kann.

Ontology: This class comprises people, who have the potential to
        perform intentional actions of kinds for which someone may be held responsible.

### Label: Gruppe (`group`)

* **Ontology terms:** `https://hisqu.de/ontology#Group`

#### Description

Diese Klasse umfasst Gruppen, die das Potenzial haben, absichtliche Handlungen auszuführen, für die jemand verantwortlich gemacht werden kann.

Ontology: This class comprises groups (of people), who have the potential to
        perform intentional actions of kinds for which someone may be held responsible.

### Label: Institution (`institution`)

* **Ontology terms:** `https://hisqu.de/ontology#Institution`

#### Description

Diese Klasse umfasst Institutionen, die das Potenzial haben, absichtliche Handlungen auszuführen, für die jemand verantwortlich gemacht werden kann.

Ontology: This class comprises institutions, who have the potential to
        perform intentional actions of kinds for which someone may be held responsible.

## Category: Actor Role

### Label: Akteur-Rolle (`actor_role`)

* **Ontology terms:** `https://hisqu.de/ontology#ActorRole`

#### Description

Eine abstrakte, sozial oder institutionell konstituierte Position, die ein Akteur einnehmen kann und an die typischerweise Rechte, Pflichten, Tätigkeiten oder Einkünfte geknüpft sind. Im Repertorium Germanicum subsumiert die Klasse kirchliche und weltliche Ämter, Pfründen, institutionalisierte Funktionen sowie Berufe.

Ontology: An abstract, socially or institutionally constituted position which an actor can occupy and
to which rights, duties, activities, or revenues are typically attached. A role is distinct from
its incumbent and from the act of taking it on: it persists as a stable entity regardless of
whether it is currently held, vacant, or held only as an expectancy. Within the Repertorium
Germanicum the class subsumes ecclesiastical and secular offices, benefices, institutionalised
functions, and occupations.

#### When to use it

Eine Rolle ist von ihrem Träger und vom Akt ihrer Übernahme zu unterscheiden: sie besteht als stabile Entität fort, unabhängig davon, ob sie aktuell besetzt, vakant oder anwartschaftlich erwartet wird.

## Category: Place

### Label: Ort (`place`)

* **Ontology terms:** `https://hisqu.de/ontology#Place`

#### Description

Ausdehnungen im natürlichen Raum, insbesondere auf der Oberfläche der Erde (CIDOC E53 Place).

Ontology: „Diese Klasse umfasst Ausdehnungen im natürlichen Raum, in dem wir leben,
  insbesondere auf der Oberfläche der Erde, im rein physikalischen Sinn: unabhängig von zeitlichen
  Phänomenen und von Materie. Sie können zur Beschreibung der physischen Lage von Dingen oder
  Phänomenen oder anderer Bereiche von Interesse dienen. Geometrisch bilden Instanzen von E53 Place
  einzelne zusammenhängende Flächen oder eine endliche Aggregation voneinander getrennter Flächen
  im Raum, die jeweils für sich zusammenhängend sind. Sie können unscharfe Grenzen aufweisen.“
  (CIDOC)

#### When to use it

Nur für Orte, die keine Diözese sind: diözesane Angaben erhalten das Label Diözese, damit dieselbe Spanne nicht zweimal annotiert wird.

### Label: Diözese (`diocese`)

* **Ontology terms:** `https://hisqu.de/ontology#Diocesis`

#### Description

Diese Klasse umfasst die Diözesen, die in den Regesten des Repertorium Germanicum als Herkunfts- oder Wirkungsorte von Personen oder als Orte von Ereignissen genannt werden.

Ontology: This class comprises the dioceses that are mentioned in the regesta of the Repertorium Germanicum as places of origin or activity of persons or as locations of events.

#### When to use it

Für diözesane Angaben statt Ort.

## Category: Event

### Label: Ereignis (`event`)

* **Ontology terms:** `https://hisqu.de/ontology#Event`

#### Description

Ein Geschehen, das durch ein Faktoid behauptet oder auf dieses bezogen ist. Ereignisse können rechtlicher (z. B. Provision, Resignation, Dispens), administrativer (z. B. Expedition, Registrierung) oder biographischer Natur (z. B. Tod, Weihe) sein.

Ontology: An occurrence asserted by or related to a factoid. Events may be legal (e.g.
provision, resignation, dispensation), administrative (e.g. expedition, registration), or
biographical (e.g. death, ordination) in nature. The source-near claim about an event is
documented on the factoid; the event itself may be used for consolidated or inferred
historical modelling.

#### When to use it

Wo ein spezifisches Ereignislabel zum Wortlaut passt, dieses statt Ereignis verwenden. Ereignis bleibt für ausdrücklich genannte Geschehen ohne passendes spezifisches Label; Spannen verschiedener Labels überlappen nie.

### Label: Pfründenannahme (`benefice_acceptance`)

* **Ontology terms:** `https://hisqu.de/ontology#BeneficeAcceptance`

#### Description

Eine ausdrücklich genannte Annahme einer angebotenen oder verfügbaren Pfründe.

Ontology: An act of accepting an offered or available benefice, distinct from its grant, installation or subsequent possession.

#### When to use it

Die Annahmeformel markieren; daraus weder Verleihung noch Einsetzung oder Besitz ableiten.

#### Standard examples

* Text: … p.o. Pauli Rath **acc.** ; 10508135, head: …  
  Annotation: `[Type: benefice_acceptance, Value: "acc."]`
* From the label list: 10905046, head (01a15888-9274-72e0-9df6-2605114f564d@746d292db2c2c3910845638456ffdc30d6ee13fd#head): Pauli Rath **acc.**

### Label: Bewilligung (`concession`)

* **Ontology terms:** `https://hisqu.de/ontology#Concession`

#### Description

Eine Bewilligung einer erbetenen Gunst oder Erlaubnis.

Ontology: An event granting a requested favour or permission, without by itself asserting that the beneficiary exercised it.

#### When to use it

Das Bewilligungssignal markieren; die Ausübung der Erlaubnis ist damit nicht belegt. Die genannte Inkompatibilität erhält eine eigene, getrennte Spanne.

#### Standard examples

* Text: 10500240, subentry.1: **conc.** de omn. et …  
  Annotation: `[Type: concession, Value: "conc."]`
* From the label list: 10500240, subentry.1 (01a15888-9268-76bb-9c7d-e0e5fe9f6ca3@1f2967a0b70a29154970c259c35026de4c2cff8a#subentry.1): (**conc.** de omn. et de incompat. ad vitam)

### Label: Tod (`death`)

* **Ontology terms:** `https://hisqu.de/ontology#Death`

#### Description

Ein ausdrücklich genanntes Sterbeereignis einer Person.

Ontology: An event in which a person dies, without implying that the date of the register notice is the date of death.

#### When to use it

Das Sterbesignal markieren; die Vakanz getrennt annotieren. Das Regestdatum ist nicht automatisch das Todesdatum; quond. allein gehört zum Verstorbenenstatus.

#### Standard examples

* Text: 10300058: vac. per **ob.** Mensonis; 10300230: vac. …  
  Annotation: `[Type: death, Value: "ob."]`
* From the label list: 10300058, subentry.1 (01a15888-9264-771e-a60e-b0800c9b78f9@cc00d090aa10f311692bb98ee6e39214a797821a#subentry.1): vac. per **ob.** Mensonis

### Label: Dispens (`dispensation`)

* **Ontology terms:** `https://hisqu.de/ontology#Dispensation`

#### Description

Eine Befreiung von einer sonst geltenden kirchenrechtlichen Regel.

Ontology: An event granting an exemption from an otherwise applicable canonical rule, without asserting that the permitted conduct occurred.

#### When to use it

Die Dispensformel markieren, ohne die erlaubte Handlung als ausgeführt anzusehen. Benannte Hindernisse und Inkompatibilität getrennt annotieren.

#### Standard examples

* Text: 10300058: cum **disp.** retin. decan. cum …  
  Annotation: `[Type: dispensation, Value: "disp."]`
* From the label list: 10300058, subentry.1 (01a15888-9264-771e-a60e-b0800c9b78f9@cc00d090aa10f311692bb98ee6e39214a797821a#subentry.1): cum **disp.** retin. decan. cum prepos. ad 4 an.
* From the label list: 10500240, subentry.1 (01a15888-9268-76bb-9c7d-e0e5fe9f6ca3@1f2967a0b70a29154970c259c35026de4c2cff8a#subentry.1): de uberiori **disp.** sup. def. nat. (p., s.)

### Label: Briefexpedition (`letter_expedition`)

* **Ontology terms:** `https://hisqu.de/ontology#LetterExpedition`

#### Description

Ein ausdrücklich genannter Verwaltungsakt der Briefexpedition.

Ontology: An administrative act of expediting a letter, distinct from granting its underlying favour or specifying an expedition modality.

#### When to use it

Das Expeditionssignal markieren; das Expeditionsdatum von der Bewilligung und deren Datum unterscheiden. Eine bloße Expeditionsmodalität ist kein Beleg für einen ausgeführten Akt.

#### Standard examples

* Text: … 135v-137v.; 10301724, subentry.1: **exped. litt.** super par. eccl. …  
  Annotation: `[Type: letter_expedition, Value: "exped. litt."]`
* Text: … subentry.1: m. ( **exped.** 21. mai. 68) …  
  Annotation: `[Type: letter_expedition, Value: "exped."]`
* From the label list: 10905046, subentry.1 (01a15888-9274-72e0-9df6-2605114f564d@746d292db2c2c3910845638456ffdc30d6ee13fd#subentry.1): m. (**exped.** 21. mai. 68)

### Label: Rechtsstreit (`litigation`)

* **Ontology terms:** `https://hisqu.de/ontology#Litigation`

#### Description

Ein in der Quelle ausdrücklich genannter Rechtsstreit.

Ontology: A legal dispute described by a source, without implying an adjudication or outcome.

#### When to use it

Das Streitgeschehen markieren; Parteien und Verfahrensrollen getrennt annotieren. Daraus kein Urteil oder Ergebnis ableiten.

#### Standard examples

* Text: 10700441, head: **litig.** contra quond. Jacobum …  
  Annotation: `[Type: litigation, Value: "litig."]`
* From the label list: 10700441, head (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#head): **litig.** contra quond. Jacobum Sunenkremer
* From the label list: 10905046, head (01a15888-9274-72e0-9df6-2605114f564d@746d292db2c2c3910845638456ffdc30d6ee13fd#head): qui **litig.** desup. coram Johanne de Cesarinis aud.

### Label: Bittgesuch (`petition`)

* **Ontology terms:** `https://hisqu.de/ontology#Petition`

#### Description

Ein Bittgesuch um eine Gunst oder Entscheidung, auch im Namen eines anderen Akteurs.

Ontology: An event in which an actor requests a favour or decision, including a request made on another actor's behalf.

#### When to use it

Das Bittsignal markieren; Bittsteller und Mandat getrennt halten. Ein in eine Mandatsformel eingeschobenes Bittgesuch erhält keine überlappende Mandatsspanne.

#### Standard examples

* Text: 10300058: **supplic.** capit. eccl. Monast.; …  
  Annotation: `[Type: petition, Value: "supplic."]`
* From the label list: 10300058, subentry.1 (01a15888-9264-771e-a60e-b0800c9b78f9@cc00d090aa10f311692bb98ee6e39214a797821a#subentry.1): m. (**supplic.** capit. eccl. Monast.) prov.

### Label: Provisionsmandat (`provision_mandate`)

* **Ontology terms:** `https://hisqu.de/ontology#ProvisionMandate`

#### Description

Ein Auftrag einer Autorität zur Provision auf ein Amt oder eine Pfründe.

Ontology: An event in which an authority orders provision to an office or benefice, without asserting that the commanded provision or installation was executed.

#### When to use it

Die Mandats- und Provisionssignale markieren; Ausführung, Einsetzung und Besitz sind damit nicht belegt. Bei einem eingeschobenen Bittgesuch getrennte Signalspannen wählen, die dessen Annotation nicht überlappen.

#### Standard examples

* Text: … super decan.; 10300230: **m. prov.** supplic. Wladislao rege …  
  Annotation: `[Type: provision_mandate, Value: "m. prov."]`
* From the label list: 10300058, subentry.1 (01a15888-9264-771e-a60e-b0800c9b78f9@cc00d090aa10f311692bb98ee6e39214a797821a#subentry.1): **m.** (supplic. capit. eccl. Monast.) **prov.** super decan.

### Label: Provision si neutri (`provision_si_neutri`)

* **Ontology terms:** `https://hisqu.de/ontology#ProvisionSiNeutri`

#### Description

Eine Provision unter der Bedingung, dass keiner der gegnerischen Streitenden ein Recht auf die umstrittene Pfründe hat.

Ontology: A provision conditional on neither opposing litigant having a right to the disputed benefice, without asserting that the condition was met or provision executed.

#### When to use it

Die zusammengehörige Formel prov. si neutri markieren. Weder die Erfüllung der Bedingung noch die Ausführung der Provision unterstellen.

#### Standard examples

* Text: 10905046, subentry.1: de **prov. si neutri** de eisdem (6 …  
  Annotation: `[Type: provision_si_neutri, Value: "prov. si neutri"]`
* Text: … subentry.1: de prov. **si neutri** de eisdem (6 …  
  Annotation: `[Type: provision_si_neutri, Value: "si neutri"]`
* From the label list: 10905046, subentry.1 (01a15888-9274-72e0-9df6-2605114f564d@746d292db2c2c3910845638456ffdc30d6ee13fd#subentry.1): de **prov. si neutri** de eisdem (6 m. arg.)

### Label: Erneute Provision (`renewed_provision`)

* **Ontology terms:** `https://hisqu.de/ontology#RenewedProvision`

#### Description

Eine ausdrücklich als erneut bezeichnete Provision auf eine Pfründe.

Ontology: A renewed provision to a benefice, without by itself asserting a petition, mandate, grant or installation.

#### When to use it

Die Formel nova prov. markieren; ihre Nennung allein belegt weder Bittgesuch noch Mandat, Bewilligung oder Einsetzung.

#### Standard examples

* Text: 10700441, subentry.1: de **nova prov.** de perp. vicar.; …  
  Annotation: `[Type: renewed_provision, Value: "nova prov."]`
* From the label list: 10700441, subentry.1 (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#subentry.1): de **nova prov.** de perp. vicar.

### Label: Resignation (`resignation`)

* **Ontology terms:** `https://hisqu.de/ontology#Resignation`

#### Description

Ein in der Quelle genannter Verzicht auf ein Amt, eine Pfründe oder ein zugehöriges Recht.

Ontology: A renunciation of an office, benefice or associated right, which a source may describe as completed or prospective without establishing its execution date.

#### When to use it

Das Verzichtssignal getrennt von der Vakanz markieren. Den im jeweiligen Hinweis genannten vollzogenen oder künftigen Charakter bewahren; kein Ausführungsdatum ergänzen.

#### Standard examples

* Text: … subentry.1: vac. p. **resign.** quond. Johannis Middelman; …  
  Annotation: `[Type: resignation, Value: "resign."]`
* From the label list: 10700441, subentry.1 (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#subentry.1): vac. p. **resign.** quond. Johannis Middelman
* From the label list: 10700441, subentry.1 (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#subentry.1): vacat. p. **resign.** Johannis Wedel

## Category: State

### Label: Zustand (`state`)

* **Ontology terms:** `https://hisqu.de/ontology#State`

#### Description

Ein Zustand, der durch ein Faktoid behauptet wird. Zustände können rechtlicher (z. B. Besitz, Pfründenstatus), administrativer (z. B. Registrierung, Expedition) oder biographischer Natur (z. B. Status als Kanoniker) sein.

Ontology: A state asserted by a factoid. States may be legal (e.g. possession, benefice status), administrative (e.g. registration,
expedition), or biographical (e.g. status as canon) in nature. The source-near claim about a state is documented on the factoid.

#### When to use it

Wo ein spezifisches Zustandslabel zum Wortlaut passt, dieses statt Zustand verwenden. Zustand bleibt für ausdrücklich genannte Zustände ohne passendes spezifisches Label; Spannen verschiedener Labels überlappen nie.

### Label: Akademische Qualifikation (`academic_qualification`)

* **Ontology terms:** `https://hisqu.de/ontology#AcademicQualification`

#### Description

Ein ausdrücklich genannter akademischer Grad oder eine akademische Qualifikation einer Person.

Ontology: A source-stated academic degree or qualification held by a person, distinct from an institutional office.

#### When to use it

Den Grad mit seiner ausdrücklich genannten Fachangabe markieren, auch wenn die Fachangabe vor dem Grad steht. Dafür dieses Label statt Akteur-Rolle verwenden; ein Amt nicht aus dem Grad ableiten.

#### Standard examples

* Text: … theol.; 10603158, head: **bac.** in theol. mag. …  
  Annotation: `[Type: academic_qualification, Value: "bac."]`
* Text: … art.; 10901735, head: **lic.** in decr.  
  Annotation: `[Type: academic_qualification, Value: "lic."]`
* Text: 10500240, head: **mag.** in theol.; 10603158, …  
  Annotation: `[Type: academic_qualification, Value: "mag."]`
* From the label list: 10500240, head (01a15888-9268-76bb-9c7d-e0e5fe9f6ca3@1f2967a0b70a29154970c259c35026de4c2cff8a#head): **mag. in theol.**
* From the label list: 10905046, head (01a15888-9274-72e0-9df6-2605114f564d@746d292db2c2c3910845638456ffdc30d6ee13fd#head): **in decr. lic.**

### Label: Pfründenbesitz (`benefice_holding`)

* **Ontology terms:** `https://hisqu.de/ontology#BeneficeHolding`

#### Description

Ein ausdrücklich genannter Besitz einer oder mehrerer Pfründen durch einen Akteur.

Ontology: A source-stated possession of one or more benefices by an actor, distinct from a request, grant or future entitlement to acquire them.

#### When to use it

Die Besitzformel markieren; Bitte, Verleihung oder Expektanz allein belegen keinen Besitz. Bei ausdrücklich unrechtmäßigem Besitz das spezifische Label Unrechtmäßiger Pfründenbesitz verwenden; Jahreswerte nicht in die Besitzspanne ziehen.

#### Standard examples

* Text: … p. 1 an. **possidet**  
  Annotation: `[Type: benefice_holding, Value: "possidet"]`
* Text: 10500240, subentry.1: quam **obtin.** ; quos obtin.; …  
  Annotation: `[Type: benefice_holding, Value: "obtin."]`
* From the label list: 10500240, subentry.1 (01a15888-9268-76bb-9c7d-e0e5fe9f6ca3@1f2967a0b70a29154970c259c35026de4c2cff8a#subentry.1): 50 <25> m. arg., **quam obtin.**
* From the label list: 10500240, subentry.1 (01a15888-9268-76bb-9c7d-e0e5fe9f6ca3@1f2967a0b70a29154970c259c35026de4c2cff8a#subentry.1): 6 m. arg., **quos obtin.**

### Label: Pfründeninkompatibilität (`benefice_incompatibility`)

* **Ontology terms:** `https://hisqu.de/ontology#BeneficeIncompatibility`

#### Description

Eine ausdrücklich genannte kirchenrechtliche Unvereinbarkeit von Pfründen.

Ontology: A canonical incompatibility of benefices that can be described as a legal subject without asserting that an actor actually holds incompatible benefices.

#### When to use it

Die Inkompatibilitätsformel getrennt von Dispens oder Bewilligung markieren. Ihre Nennung als Gegenstand einer Erlaubnis behauptet keinen tatsächlichen Besitz unvereinbarer Pfründen.

#### Standard examples

* Text: … de disp. ad **incompat.** ; conc. de …  
  Annotation: `[Type: benefice_incompatibility, Value: "incompat."]`
* From the label list: 10500240, subentry.1 (01a15888-9268-76bb-9c7d-e0e5fe9f6ca3@1f2967a0b70a29154970c259c35026de4c2cff8a#subentry.1): de disp. ad **incompat.**
* From the label list: 10500240, subentry.1 (01a15888-9268-76bb-9c7d-e0e5fe9f6ca3@1f2967a0b70a29154970c259c35026de4c2cff8a#subentry.1): conc. de omn. et de **incompat.** ad vitam

### Label: Geburtsbedingtes Weihe- oder Pfründenhindernis (`birth_impediment`)

* **Ontology terms:** `https://hisqu.de/ontology#BirthImpediment`

#### Description

Ein ausdrücklich genanntes kirchenrechtliches Hindernis aufgrund der Geburtsumstände einer Person.

Ontology: A source-stated canonical impediment arising from the circumstances of a person's birth, without implying that a dispensation alters the person's parentage.

#### When to use it

Die Hindernisformel samt unmittelbar zugehöriger elterlicher Qualifikation markieren. Die Dispens getrennt annotieren; sie verändert weder die Abstammung noch löst sie ungenannte Personen auf.

#### Standard examples

* Text: 10500240, subentry.1: **def. nat.** (p., s.); 10603158, …  
  Annotation: `[Type: birth_impediment, Value: "def. nat."]`
* From the label list: 10500240, subentry.1 (01a15888-9268-76bb-9c7d-e0e5fe9f6ca3@1f2967a0b70a29154970c259c35026de4c2cff8a#subentry.1): sup. **def. nat. (p., s.)**

### Label: Verstorbenenstatus (`deceased_status`)

* **Ontology terms:** `https://hisqu.de/ontology#DeceasedStatus`

#### Description

Eine ausdrückliche Kennzeichnung einer Person als verstorben.

Ontology: A source-stated status of a person as deceased, without asserting a separately dated death event.

#### When to use it

quond. nur bei der im Kontext belegten Verstorbenenbedeutung markieren. Daraus kein eigenes datiertes Todesereignis ableiten; das explizite Sterbesignal ob. gehört zu Tod.

#### Standard examples

* Text: 10700441, head: **quond.** Jacobum Sunenkremer; subentry.1: …  
  Annotation: `[Type: deceased_status, Value: "quond."]`
* From the label list: 10700441, head (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#head): contra **quond.** Jacobum Sunenkremer
* From the label list: 10700441, subentry.1 (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#subentry.1): resign. **quond.** Johannis Middelman

### Label: Expektanzberechtigung (`expectative_entitlement`)

* **Ontology terms:** `https://hisqu.de/ontology#ExpectativeEntitlement`

#### Description

Eine ausdrücklich genannte rechtliche Anwartschaft aus einer Expektanzgnade.

Ontology: A source-stated legal entitlement under an expectative grace to seek or accept a benefice, without asserting actual possession.

#### When to use it

Die Expektanzformel markieren; sie belegt weder Annahme noch tatsächlichen Besitz. Ein benanntes Annahmesignal erhält eine getrennte Spanne.

#### Standard examples

* Text: … head: qui vig. **gr. expect.** can. et preb. …  
  Annotation: `[Type: expectative_entitlement, Value: "gr. expect."]`
* From the label list: 10905046, head (01a15888-9274-72e0-9df6-2605114f564d@746d292db2c2c3910845638456ffdc30d6ee13fd#head): vig. **gr. expect.** can. et preb.

### Label: Adlige Herkunft (`noble_origin`)

* **Ontology terms:** `https://hisqu.de/ontology#NobleOrigin`

#### Description

Eine in der Quelle ausdrücklich behauptete adlige Abstammung.

Ontology: A source-asserted state of noble descent, without identifying unnamed ancestors or specifying a rank of nobility.

#### When to use it

Die Herkunftsformel einschließlich ausdrücklich genannter elterlicher Reichweite markieren. Keine ungenannten Vorfahren oder Adelsränge ergänzen.

#### Standard examples

* Text: 10300058: **de nob. gen.** ; 10406019: ex …  
  Annotation: `[Type: noble_origin, Value: "de nob. gen."]`
* From the label list: 10300058, head (01a15888-9264-771e-a60e-b0800c9b78f9@cc00d090aa10f311692bb98ee6e39214a797821a#head): Henricus van Buren **de nob. gen.**
* From the label list: 10905046, head (01a15888-9274-72e0-9df6-2605114f564d@746d292db2c2c3910845638456ffdc30d6ee13fd#head): **ex utr. par. de nob. gen.**

### Label: Künftige Vakanz (`prospective_vacancy`)

* **Ontology terms:** `https://hisqu.de/ontology#ProspectiveVacancy`

#### Description

Eine in der Quelle ausdrücklich als künftig dargestellte Vakanz eines Amtes oder einer Pfründe.

Ontology: A vacancy described by the source as still to occur, with absence of an incumbent applying at the prospective time rather than being asserted for the notice date.

#### When to use it

Bei künftiger Vakanz dieses spezifische Label statt Vakanz verwenden; vacat. anhand des Kontexts deuten. Ein getrennt genanntes Verzichtssignal nicht in dieselbe Spanne aufnehmen; keine bereits eingetretene Vakanz behaupten.

#### Standard examples

* Text: 10700441, subentry.1: **vacat.** p. resign. Johannis …  
  Annotation: `[Type: prospective_vacancy, Value: "vacat."]`
* From the label list: 10700441, subentry.1 (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#subentry.1): **vacat.** p. resign. Johannis Wedel

### Label: Unrechtmäßiger Pfründenbesitz (`unlawful_benefice_holding`)

* **Ontology terms:** `https://hisqu.de/ontology#UnlawfulBeneficeHolding`

#### Description

Ein ausdrücklich als unrechtmäßig bezeichneter Pfründenbesitz einschließlich der Besetzung durch einen Eindringling.

Ontology: A source-stated possession of a benefice without lawful entitlement, including an intruder's occupation.

#### When to use it

Die Unrechtmäßigkeits- und Besitzformel zusammen markieren und dieses Label statt Pfründenbesitz verwenden. Zeitliche Zusätze wie tunc bewahren; eine unsichere Verbauflösung nicht als gesicherten Erwerbsakt behandeln.

#### Standard examples

* Text: … can. Poznan. eam **indebite obtin.**  
  Annotation: `[Type: unlawful_benefice_holding, Value: "indebite obtin."]`
* Text: … subentry.1: Bernardus Schutte **indebite occup.** ; 10605113, subentry.1: …  
  Annotation: `[Type: unlawful_benefice_holding, Value: "indebite occup."]`
* Text: 10700441, head: tunc **intrusum** ; subentry.1: Bernardus …  
  Annotation: `[Type: unlawful_benefice_holding, Value: "intrusum"]`
* From the label list: 10700441, head (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#head): **tunc intrusum**
* From the label list: 10700441, subentry.1 (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#subentry.1): Bernardus Schutte **indebite occup.**

### Label: Vakanz (`vacancy`)

* **Ontology terms:** `https://hisqu.de/ontology#Vacancy`

#### Description

Ein ausdrücklich genannter Zustand, in dem ein Amt oder eine Pfründe keinen Inhaber hat.

Ontology: A state in which an office or benefice lacks an incumbent.

#### When to use it

Das Vakanzsignal getrennt von Tod oder Resignation markieren. Bei ausdrücklich künftiger Vakanz Künftige Vakanz bevorzugen; überlappende Annotationen beider Labels sind ausgeschlossen.

#### Standard examples

* Text: **vacat.**  
  Annotation: `[Type: vacancy, Value: "vacat."]`
* Text: … decan. eiusdem eccl. **vac.** per ob. Mensonis; …  
  Annotation: `[Type: vacancy, Value: "vac."]`
* From the label list: 10300058, subentry.1 (01a15888-9264-771e-a60e-b0800c9b78f9@cc00d090aa10f311692bb98ee6e39214a797821a#subentry.1): decan. eiusdem eccl. **vac.** per ob. Mensonis
* From the label list: 10700441, subentry.1 (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#subentry.1): quam **vac.** p. resign. quond. Johannis Middelman

## Category: Fragment

### Label: Kuriale Überlieferungseinheit (`curial_unit_of_transmission`)

* **Ontology terms:** `https://hisqu.de/ontology#CurialUnitOfTransmission`

#### Description

Ein Dokument, auf das sich im Repertorium Germanicum bezogen wird und das eine Darstellung belegt, ergänzt oder widerlegt. Quellennachweise können auf Archivdokumente, Regestenwerke, gedruckte Editionen oder Sekundärliteratur verweisen.

Ontology: A reference to a source or document that attests, supplements, or contradicts a matter
documented in the Repertorium Germanicum. Source references may point to archival documents
(e.g. original charters, copies), regesta works, printed editions, or secondary literature.

#### When to use it

Für jede Quelle wird eine Annotation vergeben; zusammengesetzte Fundstellen bilden eine Einheit.
