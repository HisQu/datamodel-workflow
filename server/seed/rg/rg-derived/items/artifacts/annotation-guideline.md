<!-- dmw-artifact/1 -->
<!-- item_id: 01a15806-d722-75c5-a78e-28c778ca98ac -->
<!-- name: Annotation guideline -->
<!-- description: Annotation guideline from ontology term cards for RG core labels (v1). -->
<!-- media_type: text/markdown -->
<!-- schema: markdown -->
<!-- derived_from: 01a17a8f-fc1b-7363-9daf-715dbc45376b@11ecd9b2b993c4076a7b6611c435fd116f41d0aa -->
<!-- derived_from: 01a15806-d722-75c5-a78e-28c64e2dc86f@0ce198ccb30c492d9acc30329ee92055d2602eb2 -->
<!-- derived_from: 01a158b0-3cd3-70b5-975c-0f5b1c20c838@e237062ce1183f38ac956e64b30da19b92cc2265 -->
<!-- derived_from: 01a15b45-dd91-7656-b182-e982153b13b2@19b9013524cf4983a48270b7d158d6106b11726e -->
<!-- derived_from: 01a15b45-dd91-7656-b182-e983d64b9d79@936ba0992fd230dd34613920e589058610c4c703 -->
<!-- derived_from: 01a15b45-dd91-7656-b182-e984ab34e57e@eb070ae9de369db0e15402f6bc92a00e96d74e1f -->
<!-- derived_from: 01a15b45-dd91-7656-b182-e9858a5a9c54@115696ae5349644e8576055f5530aa8624706797 -->
<!-- derived_from: 01a15b45-dd91-7656-b182-e98661b97914@a82d417b0c3310cc7039982603e1186961546bc1 -->
<!-- derived_from: 01a15b45-dd91-7656-b182-e98739ed070e@6d40c7e876d917c608722bc566648833c2c70dd2 -->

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

* **Ontology terms:** `https://hisqu.de/fco#Person`

#### Description

Diese Klasse umfasst Personen, die das Potenzial haben, absichtliche Handlungen auszuführen, für die jemand verantwortlich gemacht werden kann.

Ontology: This class comprises people who have the potential to perform intentional actions of
kinds for which someone may be held responsible.

### Label: Gruppe (`group`)

* **Ontology terms:** `https://hisqu.de/fco#Group`

#### Description

Diese Klasse umfasst Gruppen, die das Potenzial haben, absichtliche Handlungen auszuführen, für die jemand verantwortlich gemacht werden kann.

Ontology: This class comprises groups of people who have the potential to perform intentional
actions of kinds for which someone may be held responsible.

### Label: Institution (`institution`)

* **Ontology terms:** `https://hisqu.de/fco#Institution`

#### Description

Diese Klasse umfasst Institutionen, die das Potenzial haben, absichtliche Handlungen auszuführen, für die jemand verantwortlich gemacht werden kann.

Ontology: This class comprises institutions that have the potential to perform intentional
actions of kinds for which someone may be held responsible.

## Category: Actor Role

### Label: Akteur-Rolle (`actor_role`)

* **Ontology terms:** `https://hisqu.de/fco#ActorRole`

#### Description

Eine abstrakte, sozial oder institutionell konstituierte Position, die ein Akteur einnehmen kann und an die typischerweise Rechte, Pflichten, Tätigkeiten oder Einkünfte geknüpft sind. Im Repertorium Germanicum subsumiert die Klasse kirchliche und weltliche Ämter, Pfründen, institutionalisierte Funktionen sowie Berufe.

Ontology: An abstract, socially or institutionally constituted position which an actor can
occupy and to which rights, duties, activities, or revenues are typically attached. A role is
distinct from its incumbent and from the act of taking it on: it persists as a stable entity
regardless of whether it is currently held, vacant, or held only as an expectancy.

* **Note:** Planned alignment (future version): the CIDOC CRM core has no direct
equivalent; modelling via crm:E55_Type or as a class of a CRM extension is to be
examined.
* **Note:** Geplantes Alignment (zukünftige Version): In der CIDOC-CRM-Kernspezifikation existiert
kein direktes Äquivalent; eine Modellierung über crm:E55_Type oder als eigenständige Klasse
in einer CRM-Erweiterung ist zu prüfen.

#### When to use it

Eine Rolle ist von ihrem Träger und vom Akt ihrer Übernahme zu unterscheiden: sie besteht als stabile Entität fort, unabhängig davon, ob sie aktuell besetzt, vakant oder anwartschaftlich erwartet wird.

## Category: Place

### Label: Ort (`place`)

* **Ontology terms:** `https://hisqu.de/fco#Place`

#### Description

Ausdehnungen im natürlichen Raum, insbesondere auf der Oberfläche der Erde (CIDOC E53 Place).

Ontology: „Diese Klasse umfasst Ausdehnungen im natürlichen Raum, in dem wir leben, insbesondere
auf der Oberfläche der Erde, im rein physikalischen Sinn: unabhängig von zeitlichen Phänomenen
und von Materie." (CIDOC-CRM E53 Place)

* **Note:** Planned alignment (future version): rdfs:subClassOf crm:E53_Place (CIDOC CRM).
* **Note:** Geplantes Alignment (zukünftige Version): rdfs:subClassOf crm:E53_Place (CIDOC-CRM).

#### When to use it

Nur für Orte, die keine Diözese sind: diözesane Angaben erhalten das Label Diözese, damit dieselbe Spanne nicht zweimal annotiert wird.

### Label: Diözese (`diocese`)

* **Ontology terms:** `https://hisqu.de/rgo#Diocesis`

#### Description

Diese Klasse umfasst die Diözesen, die in den Regesten des Repertorium Germanicum als Herkunfts- oder Wirkungsorte von Personen oder als Orte von Ereignissen genannt werden.

Ontology: This class comprises the dioceses that are mentioned in the regesta of the Repertorium Germanicum as places of origin or activity of persons or as locations of events.

#### When to use it

Für diözesane Angaben statt Ort.

## Category: Event

### Label: Ereignis (`event`)

* **Ontology terms:** `https://hisqu.de/fco#Event`

#### Description

Ein Geschehen, das durch ein Faktoid behauptet oder auf dieses bezogen ist. Ereignisse können rechtlicher (z. B. Provision, Resignation, Dispens), administrativer (z. B. Expedition, Registrierung) oder biographischer Natur (z. B. Tod, Weihe) sein.

Ontology: An occurrence asserted by or related to a factoid. Events may be legal, administrative,
or biographical in nature. The source-near claim about an event is documented on the factoid;
the event itself may be used for consolidated or inferred historical modelling.

* **Note:** This class connects factoids to actors. An event points to a participation with
fco:hasParticipation; the participation points to the actor with fco:participatingActor and
to the role asserted in this specific event with fco:inRole.
* **Note:** Diese Klasse verbindet Faktoide mit Akteuren. Ein Ereignis verweist mit
fco:hasParticipation auf eine Beteiligung; die Beteiligung verweist mit
fco:participatingActor auf den Akteur und mit fco:inRole auf die Rolle, die in diesem
konkreten Ereignis behauptet wird.

#### When to use it

Wo ein spezifisches Ereignislabel zum Wortlaut passt, dieses statt Ereignis verwenden. Ereignis bleibt für ausdrücklich genannte Geschehen ohne passendes spezifisches Label; Spannen verschiedener Labels überlappen nie.

### Label: Dispens (`dispensation`)

* **Ontology terms:** `https://hisqu.de/rgo#DispensationEvent`

#### Description

Eine Befreiung von einer sonst geltenden kirchenrechtlichen Regel.

Ontology: A papal exemption from a norm of canon law, as documented in an RG
structural element — in benefice matters typically the permission to retain
incompatible benefices together ("cum disp. retin."). The benefices
concerned are attached via fco:hasParticipation in their roles.

#### When to use it

Die Dispensformel markieren, ohne die erlaubte Handlung als ausgeführt anzusehen. Benannte Hindernisse und Inkompatibilität getrennt annotieren.

#### Standard examples

* Text: **dispensatio**  
  Annotation: `[Type: dispensation, Value: "dispensatio"]`
* Text: "cum **disp.** retin. thesaur. cum …  
  Annotation: `[Type: dispensation, Value: "disp."]`
* From the label list: 10300058, subentry.1 (01a15888-9264-771e-a60e-b0800c9b78f9@cc00d090aa10f311692bb98ee6e39214a797821a#subentry.1): cum **disp.** retin. decan. cum prepos. ad 4 an.
* From the label list: 10500240, subentry.1 (01a15888-9268-76bb-9c7d-e0e5fe9f6ca3@1f2967a0b70a29154970c259c35026de4c2cff8a#subentry.1): de uberiori **disp.** sup. def. nat. (p., s.)

### Label: Rechtsstreit (`litigation`)

* **Ontology terms:** `https://hisqu.de/rgo#LitigationEvent`

#### Description

Ein in der Quelle ausdrücklich genannter Rechtsstreit.

Ontology: A lawsuit, as documented in an RG structural element (RG formulas:
"proc. de", "sup. qua litig. contra", "n. o. lite sup."). The subject
of the dispute (usually a benefice) is given with rgo:hasLitigationSubject;
the parties are attached via fco:hasParticipation in the role rgo:litigant
or, where the source says so, rgo:plaintiff or rgo:defendant.

* **Note:** Since rgo 0.5.0 the parties no longer take part in the role of the
contested benefice but in a party role; the benefice becomes the subject of
the dispute. "contra" gives the direction of the regest's sentence, not who
opened the case: without an explicit statement use rgo:litigant. No outcome is
inferred (cf. extraction guide, rule 2.6).
* **Note:** Seit rgo 0.5.0 nehmen die Parteien nicht mehr in der Rolle der
umstrittenen Pfründe teil, sondern in einer Parteirolle; die Pfründe wird
Streitgegenstand. "contra" gibt die Richtung des Regestensatzes an, nicht,
wer den Prozess eröffnet hat: ohne ausdrückliche Angabe ist rgo:litigant zu
verwenden. Ein Ausgang wird nicht erschlossen (vgl. Extraktionsleitfaden,
Regel 2.6).

#### When to use it

Das Streitgeschehen markieren; Parteien und Verfahrensrollen getrennt annotieren. Daraus kein Urteil oder Ergebnis ableiten.

#### Standard examples

* Text: **processus**  
  Annotation: `[Type: litigation, Value: "processus"]`
* Text: … III 01482); "qui **litig.** sup. ea contra …  
  Annotation: `[Type: litigation, Value: "litig."]`
* Text: " **proc.** de vic. par. …  
  Annotation: `[Type: litigation, Value: "proc."]`
* Text: **lis**  
  Annotation: `[Type: litigation, Value: "lis"]`
* From the label list: 10700441, head (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#head): **litig.** contra quond. Jacobum Sunenkremer
* From the label list: 10905046, head (01a15888-9274-72e0-9df6-2605114f564d@746d292db2c2c3910845638456ffdc30d6ee13fd#head): qui **litig.** desup. coram Johanne de Cesarinis aud.

### Label: Provisionsmandat (`provision_mandate`)

* **Ontology terms:** `https://hisqu.de/rgo#ProvisionEvent`

#### Description

Ein Auftrag einer Autorität zur Provision auf ein Amt oder eine Pfründe.

Ontology: The papal grant (provision) of a benefice or office to a petitioner,
as documented in an RG structural element (RG formulas: "de prov.",
"de prov. si neutri", "de nova prov."): the petition was granted or the
letter of grace was issued. Its legal interpretation concerns title (ius ad rem),
not evidence of possession (ius in re). A separate title state and fco:initiates
are optional representations of supported or separately interpreted content,
not automatic extraction requirements. Whether the title was ever enforced is not stated by the regest; a
holding must be attested separately or inferred.

* **Note:** Because a provision only gives a title, competing provisions for the
same benefice are historically normal and NOT a content contradiction: several
persons can hold a title at the same time. A contradiction in the sense of
CQ-B3 arises only from overlapping holding states (rgo:BeneficeHoldingState).
The ground of the provision (the vacancy) is attached with fco:acknowledges, its
non-obstances with rgo:hasLegalClause. The grantor (the pope) is not modelled on
the act; it is inferred from the editorial and bibliographic information of the
RG volume.

A source may introduce an otherwise unidentified episode; supported meaning,
not prior canonical identification, is the criterion. A causal transition and a
temporal bound are different propositions; derivability alone does not make
either dispensable. Extraction does not synthesize transitions from terminal
dates.
* **Note:** Weil eine Provision nur einen Titel verschafft, sind konkurrierende
Provisionen für dieselbe Pfründe historisch normal und KEIN inhaltlicher
Widerspruch: mehrere Personen können zugleich einen Titel innehaben. Ein
Widerspruch im Sinne von CQ-B3 entsteht erst bei überlappenden Besitzzuständen
(rgo:BeneficeHoldingState). Die Begründung der Provision (Vakanz) wird mit
fco:acknowledges, ihre Non-Obstanzen mit rgo:hasLegalClause angebunden. Der
Gnadengewährer (Papst) wird nicht am Akt modelliert, sondern aus den
editorischen und bibliographischen Angaben des RG-Bandes erschlossen.

Eine Quelle kann selbst eine bisher nicht identifizierte Episode einführen;
entscheidend ist belegte Bedeutung, nicht eine vorgängige kanonische
Identität. Kausaler Übergang und zeitliche Grenze sind verschiedene Aussagen;
keine wird allein wegen Ableitbarkeit verworfen. Die Extraktion leitet keine
Übergänge aus Schlussdaten ab.

#### When to use it

Die Mandats- und Provisionssignale markieren; Ausführung, Einsetzung und Besitz sind damit nicht belegt. Bei einem eingeschobenen Bittgesuch getrennte Signalspannen wählen, die dessen Annotation nicht überlappen.

#### Standard examples

* From the label list: 10300058, subentry.1 (01a15888-9264-771e-a60e-b0800c9b78f9@cc00d090aa10f311692bb98ee6e39214a797821a#subentry.1): **m.** (supplic. capit. eccl. Monast.) **prov.** super decan.

### Label: Provision si neutri (`provision_si_neutri`)

* **Ontology terms:** `https://hisqu.de/rgo#ProvisionEvent`

#### Description

Eine Provision unter der Bedingung, dass keiner der gegnerischen Streitenden ein Recht auf die umstrittene Pfründe hat.

Ontology: The papal grant (provision) of a benefice or office to a petitioner,
as documented in an RG structural element (RG formulas: "de prov.",
"de prov. si neutri", "de nova prov."): the petition was granted or the
letter of grace was issued. Its legal interpretation concerns title (ius ad rem),
not evidence of possession (ius in re). A separate title state and fco:initiates
are optional representations of supported or separately interpreted content,
not automatic extraction requirements. Whether the title was ever enforced is not stated by the regest; a
holding must be attested separately or inferred.

* **Note:** Because a provision only gives a title, competing provisions for the
same benefice are historically normal and NOT a content contradiction: several
persons can hold a title at the same time. A contradiction in the sense of
CQ-B3 arises only from overlapping holding states (rgo:BeneficeHoldingState).
The ground of the provision (the vacancy) is attached with fco:acknowledges, its
non-obstances with rgo:hasLegalClause. The grantor (the pope) is not modelled on
the act; it is inferred from the editorial and bibliographic information of the
RG volume.

A source may introduce an otherwise unidentified episode; supported meaning,
not prior canonical identification, is the criterion. A causal transition and a
temporal bound are different propositions; derivability alone does not make
either dispensable. Extraction does not synthesize transitions from terminal
dates.
* **Note:** Weil eine Provision nur einen Titel verschafft, sind konkurrierende
Provisionen für dieselbe Pfründe historisch normal und KEIN inhaltlicher
Widerspruch: mehrere Personen können zugleich einen Titel innehaben. Ein
Widerspruch im Sinne von CQ-B3 entsteht erst bei überlappenden Besitzzuständen
(rgo:BeneficeHoldingState). Die Begründung der Provision (Vakanz) wird mit
fco:acknowledges, ihre Non-Obstanzen mit rgo:hasLegalClause angebunden. Der
Gnadengewährer (Papst) wird nicht am Akt modelliert, sondern aus den
editorischen und bibliographischen Angaben des RG-Bandes erschlossen.

Eine Quelle kann selbst eine bisher nicht identifizierte Episode einführen;
entscheidend ist belegte Bedeutung, nicht eine vorgängige kanonische
Identität. Kausaler Übergang und zeitliche Grenze sind verschiedene Aussagen;
keine wird allein wegen Ableitbarkeit verworfen. Die Extraktion leitet keine
Übergänge aus Schlussdaten ab.

#### When to use it

Die zusammengehörige Formel prov. si neutri markieren. Weder die Erfüllung der Bedingung noch die Ausführung der Provision unterstellen.

#### Standard examples

* From the label list: 10905046, subentry.1 (01a15888-9274-72e0-9df6-2605114f564d@746d292db2c2c3910845638456ffdc30d6ee13fd#subentry.1): de **prov. si neutri** de eisdem (6 m. arg.)

### Label: Erneute Provision (`renewed_provision`)

* **Ontology terms:** `https://hisqu.de/rgo#ProvisionEvent`

#### Description

Eine ausdrücklich als erneut bezeichnete Provision auf eine Pfründe.

Ontology: The papal grant (provision) of a benefice or office to a petitioner,
as documented in an RG structural element (RG formulas: "de prov.",
"de prov. si neutri", "de nova prov."): the petition was granted or the
letter of grace was issued. Its legal interpretation concerns title (ius ad rem),
not evidence of possession (ius in re). A separate title state and fco:initiates
are optional representations of supported or separately interpreted content,
not automatic extraction requirements. Whether the title was ever enforced is not stated by the regest; a
holding must be attested separately or inferred.

* **Note:** Because a provision only gives a title, competing provisions for the
same benefice are historically normal and NOT a content contradiction: several
persons can hold a title at the same time. A contradiction in the sense of
CQ-B3 arises only from overlapping holding states (rgo:BeneficeHoldingState).
The ground of the provision (the vacancy) is attached with fco:acknowledges, its
non-obstances with rgo:hasLegalClause. The grantor (the pope) is not modelled on
the act; it is inferred from the editorial and bibliographic information of the
RG volume.

A source may introduce an otherwise unidentified episode; supported meaning,
not prior canonical identification, is the criterion. A causal transition and a
temporal bound are different propositions; derivability alone does not make
either dispensable. Extraction does not synthesize transitions from terminal
dates.
* **Note:** Weil eine Provision nur einen Titel verschafft, sind konkurrierende
Provisionen für dieselbe Pfründe historisch normal und KEIN inhaltlicher
Widerspruch: mehrere Personen können zugleich einen Titel innehaben. Ein
Widerspruch im Sinne von CQ-B3 entsteht erst bei überlappenden Besitzzuständen
(rgo:BeneficeHoldingState). Die Begründung der Provision (Vakanz) wird mit
fco:acknowledges, ihre Non-Obstanzen mit rgo:hasLegalClause angebunden. Der
Gnadengewährer (Papst) wird nicht am Akt modelliert, sondern aus den
editorischen und bibliographischen Angaben des RG-Bandes erschlossen.

Eine Quelle kann selbst eine bisher nicht identifizierte Episode einführen;
entscheidend ist belegte Bedeutung, nicht eine vorgängige kanonische
Identität. Kausaler Übergang und zeitliche Grenze sind verschiedene Aussagen;
keine wird allein wegen Ableitbarkeit verworfen. Die Extraktion leitet keine
Übergänge aus Schlussdaten ab.

#### When to use it

Die Formel nova prov. markieren; ihre Nennung allein belegt weder Bittgesuch noch Mandat, Bewilligung oder Einsetzung.

#### Standard examples

* From the label list: 10700441, subentry.1 (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#subentry.1): de **nova prov.** de perp. vicar.

### Label: Künftige Vakanz (`prospective_vacancy`)

* **Ontology terms:** `https://hisqu.de/rgo#VacancyEvent`

#### Description

Eine in der Quelle ausdrücklich als künftig dargestellte Vakanz eines Amtes oder einer Pfründe.

Ontology: A benefice becoming vacant, as given in an RG structural element as
the ground of a provision (RG formulas: "vac. per ob.", "vac. p. resign.",
"vac. p. priv."). The person whose death, resignation or other circumstance is cited is attached via fco:hasParticipation
in the role of the vacated benefice.

* **Note:** A vacancy claim does not require reconstructed holding. Use fco:terminates
only for a supported or separately interpreted transition; the reason is given with
rgo:hasVacancyReason from the value vocabulary rgo:VacancyReason. A provision
grounded in the vacancy acknowledges it with fco:acknowledges. Since rgo 0.4.0
this replaces the subclass rgo:VacancyByDeath and the property
rgo:fillsVacancy. For a vacancy by resignation the source often does not say
what the resigner gave up (a holding, a title, or merely a position in a
lawsuit); then no fco:terminates is asserted (extraction guide, rule 2.7; open
question in docs/caveats.md).

A newly introduced, source-local episode may be content when supported by the
source. A transition is neither mandatory nor merely a date bound. Existing
transition instances still require individual review; no migration is
implied.
* **Note:** Eine Vakanzbehauptung erfordert keinen rekonstruierten Besitz. fco:terminates
ist nur bei belegtem oder gesondert interpretiertem Übergang zu verwenden; der
Vakanzgrund wird mit
rgo:hasVacancyReason aus dem Wertevokabular rgo:VacancyReason angegeben. Eine
Provision, die sich auf die Vakanz stützt, erkennt sie mit fco:acknowledges an.
Seit rgo 0.4.0 ersetzt dies die Unterklasse rgo:VacancyByDeath und die
Eigenschaft rgo:fillsVacancy. Bei Vakanz durch Resignation sagt die Quelle oft
nicht, was der Resignierende aufgab (Besitz, Titel oder bloß eine Prozessposition);
dann wird kein fco:terminates behauptet (Extraktionsleitfaden, Regel 2.7; offene
Frage in docs/caveats.md).

Auch eine neu eingeführte, quellenlokale Episode darf Inhalt sein, wenn die
Quelle sie trägt. Ein Übergang ist keine Pflicht und keine bloße Datumsgrenze.
Bestehende Übergangsinstanzen sind dennoch einzeln zu prüfen; eine Migration
folgt daraus nicht.

#### When to use it

Bei künftiger Vakanz dieses spezifische Label statt Vakanz verwenden; vacat. anhand des Kontexts deuten. Ein getrennt genanntes Verzichtssignal nicht in dieselbe Spanne aufnehmen; keine bereits eingetretene Vakanz behaupten.

#### Standard examples

* Text: **vacatio**  
  Annotation: `[Type: prospective_vacancy, Value: "vacatio"]`
* Text: … eccl. … Magdeburg. **vac.** per ob. Henrici …  
  Annotation: `[Type: prospective_vacancy, Value: "vac."]`
* From the label list: 10700441, subentry.1 (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#subentry.1): **vacat.** p. resign. Johannis Wedel

### Label: Vakanz (`vacancy`)

* **Ontology terms:** `https://hisqu.de/rgo#VacancyEvent`

#### Description

Ein ausdrücklich genannter Zustand, in dem ein Amt oder eine Pfründe keinen Inhaber hat.

Ontology: A benefice becoming vacant, as given in an RG structural element as
the ground of a provision (RG formulas: "vac. per ob.", "vac. p. resign.",
"vac. p. priv."). The person whose death, resignation or other circumstance is cited is attached via fco:hasParticipation
in the role of the vacated benefice.

* **Note:** A vacancy claim does not require reconstructed holding. Use fco:terminates
only for a supported or separately interpreted transition; the reason is given with
rgo:hasVacancyReason from the value vocabulary rgo:VacancyReason. A provision
grounded in the vacancy acknowledges it with fco:acknowledges. Since rgo 0.4.0
this replaces the subclass rgo:VacancyByDeath and the property
rgo:fillsVacancy. For a vacancy by resignation the source often does not say
what the resigner gave up (a holding, a title, or merely a position in a
lawsuit); then no fco:terminates is asserted (extraction guide, rule 2.7; open
question in docs/caveats.md).

A newly introduced, source-local episode may be content when supported by the
source. A transition is neither mandatory nor merely a date bound. Existing
transition instances still require individual review; no migration is
implied.
* **Note:** Eine Vakanzbehauptung erfordert keinen rekonstruierten Besitz. fco:terminates
ist nur bei belegtem oder gesondert interpretiertem Übergang zu verwenden; der
Vakanzgrund wird mit
rgo:hasVacancyReason aus dem Wertevokabular rgo:VacancyReason angegeben. Eine
Provision, die sich auf die Vakanz stützt, erkennt sie mit fco:acknowledges an.
Seit rgo 0.4.0 ersetzt dies die Unterklasse rgo:VacancyByDeath und die
Eigenschaft rgo:fillsVacancy. Bei Vakanz durch Resignation sagt die Quelle oft
nicht, was der Resignierende aufgab (Besitz, Titel oder bloß eine Prozessposition);
dann wird kein fco:terminates behauptet (Extraktionsleitfaden, Regel 2.7; offene
Frage in docs/caveats.md).

Auch eine neu eingeführte, quellenlokale Episode darf Inhalt sein, wenn die
Quelle sie trägt. Ein Übergang ist keine Pflicht und keine bloße Datumsgrenze.
Bestehende Übergangsinstanzen sind dennoch einzeln zu prüfen; eine Migration
folgt daraus nicht.

#### When to use it

Das Vakanzsignal getrennt von Tod oder Resignation markieren. Bei ausdrücklich künftiger Vakanz Künftige Vakanz bevorzugen; überlappende Annotationen beider Labels sind ausgeschlossen.

#### Standard examples

* Text: **vacatio**  
  Annotation: `[Type: vacancy, Value: "vacatio"]`
* Text: … eccl. … Magdeburg. **vac.** per ob. Henrici …  
  Annotation: `[Type: vacancy, Value: "vac."]`
* From the label list: 10300058, subentry.1 (01a15888-9264-771e-a60e-b0800c9b78f9@cc00d090aa10f311692bb98ee6e39214a797821a#subentry.1): decan. eiusdem eccl. **vac.** per ob. Mensonis
* From the label list: 10700441, subentry.1 (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#subentry.1): quam **vac.** p. resign. quond. Johannis Middelman

## Category: State

### Label: Zustand (`state`)

* **Ontology terms:** `https://hisqu.de/fco#State`

#### Description

Ein Zustand, der durch ein Faktoid behauptet wird. Zustände können rechtlicher (z. B. Besitz, Pfründenstatus), administrativer (z. B. Registrierung, Expedition) oder biographischer Natur (z. B. Status als Kanoniker) sein.

Ontology: A condition asserted by a factoid. States describe conditions or situations that
persist over a period of time, as distinct from punctual events. The source-near claim about a
state is documented on the factoid.

* **Note:** This class connects factoids to actors. A state points to a participation with
fco:hasParticipation; the participation points to the actor with fco:participatingActor and
to the role asserted in this specific state with fco:inRole.
* **Note:** Diese Klasse verbindet Faktoide mit Akteuren. Ein Zustand verweist mit
fco:hasParticipation auf eine Beteiligung; die Beteiligung verweist mit
fco:participatingActor auf den Akteur und mit fco:inRole auf die Rolle, die in diesem
konkreten Zustand behauptet wird.

#### When to use it

Wo ein spezifisches Zustandslabel zum Wortlaut passt, dieses statt Zustand verwenden. Zustand bleibt für ausdrücklich genannte Zustände ohne passendes spezifisches Label; Spannen verschiedener Labels überlappen nie.

## Category: Fragment

### Label: Kuriale Überlieferungseinheit (`curial_unit_of_transmission`)

* **Ontology terms:** `https://hisqu.de/rgo#CurialUnitOfTransmission`

#### Description

Ein Dokument, auf das sich im Repertorium Germanicum bezogen wird und das eine Darstellung belegt, ergänzt oder widerlegt. Quellennachweise können auf Archivdokumente, Regestenwerke, gedruckte Editionen oder Sekundärliteratur verweisen.

Ontology: A concrete unit of the transmission of records of the papal curia whose
content is processed in one or more entries of the Repertorium Germanicum: e.g. a
register series, a register volume, or an entry within it (after the historians'
ontology, Kuriale Überlieferungseinheit). Units can be nested (frbr:partOf).
Shelfmark and folio identify the unit but are not the unit itself. Secondary
literature and editions are not curial units of transmission.

#### When to use it

Für jede Quelle wird eine Annotation vergeben; zusammengesetzte Fundstellen bilden eine Einheit.

## Category: Other

### Label: Pfründenannahme (`benefice_acceptance`)

#### Description

Eine ausdrücklich genannte Annahme einer angebotenen oder verfügbaren Pfründe.

#### When to use it

Die Annahmeformel markieren; daraus weder Verleihung noch Einsetzung oder Besitz ableiten.

#### Standard examples

* From the label list: 10905046, head (01a15888-9274-72e0-9df6-2605114f564d@746d292db2c2c3910845638456ffdc30d6ee13fd#head): Pauli Rath **acc.**

### Label: Bewilligung (`concession`)

#### Description

Eine Bewilligung einer erbetenen Gunst oder Erlaubnis.

#### When to use it

Das Bewilligungssignal markieren; die Ausübung der Erlaubnis ist damit nicht belegt. Die genannte Inkompatibilität erhält eine eigene, getrennte Spanne.

#### Standard examples

* From the label list: 10500240, subentry.1 (01a15888-9268-76bb-9c7d-e0e5fe9f6ca3@1f2967a0b70a29154970c259c35026de4c2cff8a#subentry.1): (**conc.** de omn. et de incompat. ad vitam)

### Label: Briefexpedition (`letter_expedition`)

#### Description

Ein ausdrücklich genannter Verwaltungsakt der Briefexpedition.

#### When to use it

Das Expeditionssignal markieren; das Expeditionsdatum von der Bewilligung und deren Datum unterscheiden. Eine bloße Expeditionsmodalität ist kein Beleg für einen ausgeführten Akt.

#### Standard examples

* From the label list: 10905046, subentry.1 (01a15888-9274-72e0-9df6-2605114f564d@746d292db2c2c3910845638456ffdc30d6ee13fd#subentry.1): m. (**exped.** 21. mai. 68)

### Label: Akademische Qualifikation (`academic_qualification`)

#### Description

Ein ausdrücklich genannter akademischer Grad oder eine akademische Qualifikation einer Person.

#### When to use it

Den Grad mit seiner ausdrücklich genannten Fachangabe markieren, auch wenn die Fachangabe vor dem Grad steht. Dafür dieses Label statt Akteur-Rolle verwenden; ein Amt nicht aus dem Grad ableiten.

#### Standard examples

* From the label list: 10500240, head (01a15888-9268-76bb-9c7d-e0e5fe9f6ca3@1f2967a0b70a29154970c259c35026de4c2cff8a#head): **mag. in theol.**
* From the label list: 10905046, head (01a15888-9274-72e0-9df6-2605114f564d@746d292db2c2c3910845638456ffdc30d6ee13fd#head): **in decr. lic.**

### Label: Pfründeninkompatibilität (`benefice_incompatibility`)

#### Description

Eine ausdrücklich genannte kirchenrechtliche Unvereinbarkeit von Pfründen.

#### When to use it

Die Inkompatibilitätsformel getrennt von Dispens oder Bewilligung markieren. Ihre Nennung als Gegenstand einer Erlaubnis behauptet keinen tatsächlichen Besitz unvereinbarer Pfründen.

#### Standard examples

* From the label list: 10500240, subentry.1 (01a15888-9268-76bb-9c7d-e0e5fe9f6ca3@1f2967a0b70a29154970c259c35026de4c2cff8a#subentry.1): de disp. ad **incompat.**
* From the label list: 10500240, subentry.1 (01a15888-9268-76bb-9c7d-e0e5fe9f6ca3@1f2967a0b70a29154970c259c35026de4c2cff8a#subentry.1): conc. de omn. et de **incompat.** ad vitam

### Label: Geburtsbedingtes Weihe- oder Pfründenhindernis (`birth_impediment`)

#### Description

Ein ausdrücklich genanntes kirchenrechtliches Hindernis aufgrund der Geburtsumstände einer Person.

#### When to use it

Die Hindernisformel samt unmittelbar zugehöriger elterlicher Qualifikation markieren. Die Dispens getrennt annotieren; sie verändert weder die Abstammung noch löst sie ungenannte Personen auf.

#### Standard examples

* From the label list: 10500240, subentry.1 (01a15888-9268-76bb-9c7d-e0e5fe9f6ca3@1f2967a0b70a29154970c259c35026de4c2cff8a#subentry.1): sup. **def. nat. (p., s.)**

### Label: Verstorbenenstatus (`deceased_status`)

#### Description

Eine ausdrückliche Kennzeichnung einer Person als verstorben.

#### When to use it

quond. nur bei der im Kontext belegten Verstorbenenbedeutung markieren. Daraus kein eigenes datiertes Todesereignis ableiten; das explizite Sterbesignal ob. gehört zu Tod.

#### Standard examples

* From the label list: 10700441, head (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#head): contra **quond.** Jacobum Sunenkremer
* From the label list: 10700441, subentry.1 (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#subentry.1): resign. **quond.** Johannis Middelman

### Label: Adlige Herkunft (`noble_origin`)

#### Description

Eine in der Quelle ausdrücklich behauptete adlige Abstammung.

#### When to use it

Die Herkunftsformel einschließlich ausdrücklich genannter elterlicher Reichweite markieren. Keine ungenannten Vorfahren oder Adelsränge ergänzen.

#### Standard examples

* From the label list: 10300058, head (01a15888-9264-771e-a60e-b0800c9b78f9@cc00d090aa10f311692bb98ee6e39214a797821a#head): Henricus van Buren **de nob. gen.**
* From the label list: 10905046, head (01a15888-9274-72e0-9df6-2605114f564d@746d292db2c2c3910845638456ffdc30d6ee13fd#head): **ex utr. par. de nob. gen.**

### Label: Unrechtmäßiger Pfründenbesitz (`unlawful_benefice_holding`)

#### Description

Ein ausdrücklich als unrechtmäßig bezeichneter Pfründenbesitz einschließlich der Besetzung durch einen Eindringling.

#### When to use it

Die Unrechtmäßigkeits- und Besitzformel zusammen markieren und dieses Label statt Pfründenbesitz verwenden. Zeitliche Zusätze wie tunc bewahren; eine unsichere Verbauflösung nicht als gesicherten Erwerbsakt behandeln.

#### Standard examples

* From the label list: 10700441, head (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#head): **tunc intrusum**
* From the label list: 10700441, subentry.1 (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#subentry.1): Bernardus Schutte **indebite occup.**

## Category: vacancy reason: death

### Label: Tod (`death`)

* **Ontology terms:** `https://hisqu.de/rgo#vacancy-by-death`

#### Description

Ein ausdrücklich genanntes Sterbeereignis einer Person.

Ontology: The benefice has become or will become vacant because the previous holder has died.

#### When to use it

Das Sterbesignal markieren; die Vakanz getrennt annotieren. Das Regestdatum ist nicht automatisch das Todesdatum; quond. allein gehört zum Verstorbenenstatus.

#### Standard examples

* Text: **vac. per obitum**  
  Annotation: `[Type: death, Value: "vac. per obitum"]`
* Text: **vac. per mort.**  
  Annotation: `[Type: death, Value: "vac. per mort."]`
* Text: **vac. per ob.**  
  Annotation: `[Type: death, Value: "vac. per ob."]`
* Text: **vacat. p. o.**  
  Annotation: `[Type: death, Value: "vacat. p. o."]`
* Text: **vac. p. o.**  
  Annotation: `[Type: death, Value: "vac. p. o."]`
* Text: **vac. p.o.**  
  Annotation: `[Type: death, Value: "vac. p.o."]`
* From the label list: 10300058, subentry.1 (01a15888-9264-771e-a60e-b0800c9b78f9@cc00d090aa10f311692bb98ee6e39214a797821a#subentry.1): vac. per **ob.** Mensonis

## Category: petitioner

### Label: Bittgesuch (`petition`)

* **Ontology terms:** `https://hisqu.de/rgo#petitioner`

#### Description

Ein Bittgesuch um eine Gunst oder Entscheidung, auch im Namen eines anderen Akteurs.

Ontology: The role of a person who approaches the curia with a petition, in a
grant of grace (e.g. rgo:ProvisionEvent). The petitioner is not necessarily
the grantee and not necessarily the author of the petition.

* **Note:** Whoever stands in the head of a petitioner's vita is usually a
petitioner; this is a convention of the RG, not a necessity (cf. the indulgence
notes on petitioners not named in the head). The role is therefore asserted on
the act, not derived from the position in the head.
* **Note:** Wer im Kopf einer Petentenvita steht, ist in der Regel Petent; das
ist aber eine Konvention des RG, keine Notwendigkeit (vgl. die Ablass-Notizen
zu Petenten, die nicht im Kopf stehen). Die Rolle wird daher am Akt behauptet,
nicht aus der Position im Kopf abgeleitet.

#### When to use it

Das Bittsignal markieren; Bittsteller und Mandat getrennt halten. Ein in eine Mandatsformel eingeschobenes Bittgesuch erhält keine überlappende Mandatsspanne.

#### Standard examples

* Text: **Bittsteller**  
  Annotation: `[Type: petition, Value: "Bittsteller"]`
* Text: **supplicant**  
  Annotation: `[Type: petition, Value: "supplicant"]`
* From the label list: 10300058, subentry.1 (01a15888-9264-771e-a60e-b0800c9b78f9@cc00d090aa10f311692bb98ee6e39214a797821a#subentry.1): m. (**supplic.** capit. eccl. Monast.) prov.

## Category: vacancy reason: resignation

### Label: Resignation (`resignation`)

* **Ontology terms:** `https://hisqu.de/rgo#vacancy-by-resignation`

#### Description

Ein in der Quelle genannter Verzicht auf ein Amt, eine Pfründe oder ein zugehöriges Recht.

Ontology: The benefice has become or will become vacant because the previous holder renounces it, possibly in return for a pension.

#### When to use it

Das Verzichtssignal getrennt von der Vakanz markieren. Den im jeweiligen Hinweis genannten vollzogenen oder künftigen Charakter bewahren; kein Ausführungsdatum ergänzen.

#### Standard examples

* Text: **vac. per liberam resignationem**  
  Annotation: `[Type: resignation, Value: "vac. per liberam resignationem"]`
* Text: **vacat. p. resign.**  
  Annotation: `[Type: resignation, Value: "vacat. p. resign."]`
* Text: **vac. p. resign.**  
  Annotation: `[Type: resignation, Value: "vac. p. resign."]`
* Text: **vac. p. dim.**  
  Annotation: `[Type: resignation, Value: "vac. p. dim."]`
* From the label list: 10700441, subentry.1 (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#subentry.1): vac. p. **resign.** quond. Johannis Middelman
* From the label list: 10700441, subentry.1 (01a15888-926e-7208-97c0-3fd4a08d3e6d@a5b06bcc9f94abe75cc772131a464104a0accc1d#subentry.1): vacat. p. **resign.** Johannis Wedel

## Category: Benefice relation

### Label: Pfründenbesitz (`benefice_holding`)

* **Ontology terms:** `https://hisqu.de/rgo#BeneficeHoldingState`

#### Description

Ein ausdrücklich genannter Besitz einer oder mehrerer Pfründen durch einen Akteur.

Ontology: The state of a person actually holding a benefice (ius in re), as
claimed in an RG structural element — typically in the non-obstance clause
("n. o.") of a provision or in the petitioner's office title. The holder is
attached via fco:hasParticipation in the role of the benefice.

* **Note:** The beginning of a holding (induction, introductio in possessionem) is
rarely attested. A non-obstance may claim a holding; the source-associated date
does not automatically yield a terminus for its beginning. Such a temporal
interpretation requires separate justification (extraction rule 2.9). Only holding states
fall under the SHACL detection rule for competing holders (see rgo:Benefice); the
one-holder rule is not an OWL cardinality.
* **Note:** Der Beginn eines Besitzes (Einweisung, introductio in possessionem) ist
selten belegt. Eine Non-Obstanz kann Besitz behaupten; das quellenassoziierte
Datum ergibt jedoch keinen automatischen Terminus für dessen Beginn. Eine
solche zeitliche Interpretation ist gesondert zu begründen (Extraktionsregel 2.9). Nur für
Besitzzustände gilt die SHACL-Erkennungsregel für konkurrierende Inhaber (siehe
rgo:Benefice); die Ein-Inhaber-Regel ist keine OWL-Kardinalität.

#### When to use it

Die Besitzformel markieren; Bitte, Verleihung oder Expektanz allein belegen keinen Besitz. Bei ausdrücklich unrechtmäßigem Besitz das spezifische Label Unrechtmäßiger Pfründenbesitz verwenden; Jahreswerte nicht in die Besitzspanne ziehen.

#### Standard examples

* Text: **ius in re**  
  Annotation: `[Type: benefice_holding, Value: "ius in re"]`
* From the label list: 10500240, subentry.1 (01a15888-9268-76bb-9c7d-e0e5fe9f6ca3@1f2967a0b70a29154970c259c35026de4c2cff8a#subentry.1): 50 <25> m. arg., **quam obtin.**
* From the label list: 10500240, subentry.1 (01a15888-9268-76bb-9c7d-e0e5fe9f6ca3@1f2967a0b70a29154970c259c35026de4c2cff8a#subentry.1): 6 m. arg., **quos obtin.**

### Label: Expektanzberechtigung (`expectative_entitlement`)

* **Ontology terms:** `https://hisqu.de/rgo#BeneficeExpectancyState`

#### Description

Eine ausdrücklich genannte rechtliche Anwartschaft aus einer Expektanzgnade.

Ontology: The state of holding an expectancy to a benefice that is not yet vacant
or not yet determined (expectancy, reservation). Unlike a title it is directed at
a future vacancy; the role may therefore be a benefice determined only by kind
(e.g. a benefice in the collation of an abbot).

#### When to use it

Die Expektanzformel markieren; sie belegt weder Annahme noch tatsächlichen Besitz. Ein benanntes Annahmesignal erhält eine getrennte Spanne.

#### Standard examples

* Text: **gratia expectativa**  
  Annotation: `[Type: expectative_entitlement, Value: "gratia expectativa"]`
* Text: **gr. expect.**  
  Annotation: `[Type: expectative_entitlement, Value: "gr. expect."]`
* From the label list: 10905046, head (01a15888-9274-72e0-9df6-2605114f564d@746d292db2c2c3910845638456ffdc30d6ee13fd#head): vig. **gr. expect.** can. et preb.
