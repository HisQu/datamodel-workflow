# Evidenzbericht: Adoption, Wiederverwendung, Versionierung und Deprecation domänenspezifischer RDF/OWL-Vokabulare

## Ergebnisbild und Methode

**Untersuchungsstand:** 27. Oktober 2026, Europe/Berlin. Untersucht wurden primär normative Spezifikationen, veröffentlichte Ontologie-/Vokabulardateien, offizielle Release-Historien und Repositorien sowie peer-reviewte Arbeiten. Practitioner-Seiten und Preprints sind ausdrücklich als solche gekennzeichnet. Der vom Auftrag genannte DMW-Stand wurde **nicht als positives Beispiel vorausgesetzt**.

Eine wichtige Einschränkung betrifft genau dieses Beispiel: Die angegebene Datei `https://github.com/HisQu/datamodel-workflow/blob/v2/server/src/dmw/content/process/graph/dmw-process.ttl` ließ sich am Abrufdatum weder über den GitHub-Zugriff noch über den Webzugriff abrufen; der Webzugriff endete mit 404. Deshalb sind Aussagen über die tatsächlichen Klassen, Properties, `owl:versionIRI`-Tripel oder Release-Historie dieser Datei in diesem Bericht **nicht unabhängig verifiziert**; ich verwende dazu nur die neutralen Angaben aus der Aufgabenstellung. [S34, Zugriffskontrolle]. citeturn4view0

Die übergreifende Evidenz ist deutlich ungleich verteilt. Für **Persistenz, Dereferenzierbarkeit, Definitionen, Wiederverwendung und Release-Hygiene** gibt es starke, weitgehend übereinstimmende Community-Regeln bei W3C, OBO und FAIR. Für die Frage, ob etwa `camelCase` statt natürlicher Labels oder Singular statt Plural *kausal* zu höherer Adoption durch Historiker:innen oder Archivar:innen führt, gibt es dagegen kaum kontrollierte Nutzungsstudien. Die stärksten Namensbefunde stammen aus der OBO-Erhebung von Schober et al. und aus langjährig operationalisierten Style Guides, nicht aus randomisierten Adoptionsexperimenten. [P1, peer-reviewed; S1, Best Practice; S6, Dokumentation]. citeturn19search3turn0search4turn19search2

Das vielleicht wichtigste Muster über fast alle langlebigen Vokabulare lautet: **Die Identität eines Terms wird stabil gehalten, die Darstellung darf sich ändern.** OBO geht besonders weit, indem Term-IRIs weitgehend opake Identifikatoren verwenden; schema.org benutzt dagegen lesbare Term-IRIs und muss bei wirklichen Umbenennungen deshalb mit `supersededBy` und einem „attic“ arbeiten. DCMI, W3C-Vokabulare, FIBO und OBO halten Term-IRIs normalerweise versionsfrei und versionieren stattdessen Ontologie, Spezifikation oder Release-Artefakt. [S4, Spezifikation; S9, Richtlinie; S13–S14, Dokumentation; S26–S30, Spezifikationen/Ontologiedateien]. citeturn11search0turn1search0turn8search2turn24search6turn10search0turn10search1turn14search4

Für das konkrete Entscheidungsproblem folgt daraus ein belastbares Prinzip: **Eine stilistische Verbesserung ist noch kein Grund für eine neue IRI.** Ändern sich nur Groß-/Kleinschreibung, Singular/Plural oder die natürlichsprachliche Bezeichnung, kann und sollte in einem bereits veröffentlichten Vokabular häufig `rdfs:label`, Definition und Dokumentation geändert werden, während die Term-IRI bestehen bleibt. Eine neue IRI ist stärker begründet, wenn sich die *Bedeutung* ändert, ein Begriff geteilt/zusammengeführt wird oder ein bisheriger Term so missverständlich ist, dass die alte und neue Semantik nicht mehr identisch sind. Das ist eine Synthese aus OBO-, schema.org-, DCMI- und FIBO-Praxis, keine experimentell ermittelte Schwelle. [S6, S14, S5, S30; analytische Synthese]. citeturn19search2turn24search2turn24search6turn11search2turn14search0

Ebenso deutlich ist das Bild zur Upper-Ontology-Frage: Es gibt gute Gründe für BFO-/DOLCE-Ausrichtung, wenn **formale Interoperabilität und gemeinsames Schließen** das Ziel sind; es gibt aber **keine überzeugende empirische Evidenz, dass eine obligatorische Upper-Ontology-Ausrichtung die Übernahme durch nicht-ontologische Fachexpert:innen erhöht**. PROV-O, schema.org, DCAT und SKOS zeigen, dass breit genutzte Standards ohne normative BFO-/DOLCE-Unterordnung erfolgreich sein können. OBO zeigt umgekehrt, dass ein gemeinsamer formalontologischer Rahmen sehr wertvoll sein kann, wenn eine ganze Ontologiefamilie ihn tatsächlich teilt. [P7, peer-reviewed; S3, S13, S27, S33, Spezifikationen]. citeturn19search8turn10search2turn8search2turn10search1turn23search10

Schließlich ergibt sich aus CWLProv und RO-Crate ein ernstzunehmender Gegenentwurf zum projektinternen Prozessvokabular: Ein Projekt kann einen **bestehenden Workflow-/Provenance-/Packaging-Profile-Stack übernehmen und nur echte fachliche Lücken lokal ergänzen**. RO-Crate empfiehlt ausdrücklich, vorhandene Profile zu prüfen und wiederzuverwenden; CWLProv setzt bewusst mehrere bestehende Standards zusammen. Das ist kein Beweis, dass ein DMW-artiges Vokabular unnötig ist, aber es verschiebt die Beweislast: Ein eigener Term sollte einen semantischen Bedarf decken, den PROV/P-Plan/CWL/RO-Crate bzw. ein Profil davon nicht angemessen ausdrücken. [S21, S39, Dokumentation]. citeturn6search3turn6search19turn7search0

## Verständlichkeit und Übernahme durch Fachexpert:innen

**Frage 1 – Was macht ein Vokabular praktisch leicht adoptierbar?**

Die empirische Basis ist schwächer, als Ontology-Engineering-Handbücher manchmal vermuten lassen. Es existieren viele Best Practices und erfolgreiche Fallstudien, aber nur wenige Studien, die einzelne Designentscheidungen isolieren und eine höhere Wiederverwendungsrate messen. Besonders gut dokumentiert ist dagegen, dass erfolgreiche Ontologieentwicklung **Domänenexpert:innen früh und wiederholt einbindet**: Norris et al. beschreiben Stakeholder-Engagement als systematischen Teil der Ontologieentwicklung; Wright et al. dokumentieren für Behavior-Change-Ontologien einen Prozess aus Scope-Definition, Suche nach existierenden Ontologien, Wiederverwendung, Definitionen, Synonymen, Beispielen, Expertenreview und öffentlichem Issue-Tracking. [P2–P3, peer-reviewed]. citeturn1search1turn1search8

Das ist für Historiker:innen und Archivar:innen wichtiger als eine bestimmte IRI-Schreibweise: Die Nutzer:innen müssen erkennen können, **wann ein Term zutrifft, wann nicht, welche Alternativen existieren und wie ein realistischer Datensatz aussieht**. W3C Linked-Data-Best-Practices verlangen beziehungsweise empfehlen deshalb pro Vokabularterm Label, Definition und erläuternde Kommentare und ermutigen zu mehrsprachigen Varianten. OBO verlangt Textdefinitionen für einen großen Teil der Klassen und insbesondere für zentrale Begriffe; OBI geht weiter und fordert eine eindeutige Definition pro Term und empfiehlt eine genus-differentia-artige Form. [S1, Best Practice; S7, Richtlinie; S38, Practitioner Guideline]. citeturn0search4turn21search20turn19search13

**Namenskonventionen.** Schober et al. führten eine Erhebung zu Naming Practices in OBO-Ontologien durch und kamen zu dem Schluss, dass gemeinsame Namenskonventionen nicht nur kosmetisch sind, sondern Entwicklerfehler reduzieren und Konsument:innen helfen, die intendierte Bedeutung zu erkennen. Die heutige OBO-Regel operationalisiert dies mit genau einem `rdfs:label` je deklarierter Entität, innerhalb der Ontologie eindeutigen Labels, normalem englischem Text mit Leerzeichen, Großschreibung nur für Eigennamen und ohne CamelCase beziehungsweise Unterstriche in den *Labels*. [P1, peer-reviewed; S6, Richtlinie]. citeturn19search3turn19search2

Das darf jedoch nicht mit einer universellen Regel für die **IRI-Lokalnamen** verwechselt werden. schema.org benutzt für Typen TitleCase und für Properties lowerCamelCase und verlangt im Style Guide singuläre Namen; OBO trennt dagegen opake Identifikatoren von gut lesbaren Labels. Beide Ökosysteme sind funktionsfähig. Damit ist die belastbare Aussage nicht „CamelCase ist schlecht“, sondern: **Ein Vokabular sollte innerhalb seines Ökosystems konsistent sein und für Menschen ein separates, lesbares Label anbieten.** [S6, S12, Dokumentation]. citeturn19search2turn9search0

Auch für Singular versus Plural ist die Evidenz stärker als **Konvention** denn als Nutzungsversuch. schema.org verwendet singuläre Termnamen; OBO-orientierte Projekte wie FoodOn formulieren Klassen typischerweise im Singular, passend zur Interpretation „ein X ist ein Y, das …“. [S12, Style Guide; P14/Spezialrichtlinie, Praxis]. citeturn9search0turn19search18 Ein singuläres Klassenlabel wie „Workflow step“, „change set“ oder „reviewed artifact“ wäre daher konventioneller als ein Plural, aber nicht deswegen automatisch semantisch besser.

Bei Properties gibt es **keinen vergleichbar universellen Nomen-/Verb-Konsens**. schema.org hat lowerCamelCase-Properties mit sowohl nominalen als auch relationalen Namen; CIDOC-CRM dokumentiert Properties in lesbaren, richtungsabhängigen Verbphrasen. Für Domänenexpert:innen ist daher sinnvoller, die Relation als Satzfragment verständlich zu machen – etwa „has input port“, „was reviewed by“, „produced artifact“ – als sich dogmatisch auf „alle Properties sind Verben“ festzulegen. [S12, S28, Dokumentation]. citeturn9search0turn13search1

**Generische Namen wie `Item`, `Data`, `Entity`.** Für die Behauptung, solche Namen senkten empirisch die Adoption, fand sich **keine belastbare isolierende Studie**. Ein pauschales Verbot wäre sogar durch prominente Gegenbeispiele widerlegt: PROV-O hat `prov:Entity`, schema.org hat `Thing`, und beide sind als absichtlich sehr allgemeine Wurzelbegriffe konzipiert. [S13, S33, Spezifikation/Dokumentation]. citeturn8search2turn23search10 Problematisch wird ein generischer Name vielmehr, wenn ein domänennaher Term ohne Kontext mehrere plausible Bedeutungen hat – etwa wenn `Data` zugleich Datei, logischer Datentyp, Datenwert und versioniertes Artefakt bedeuten könnte. Das ist eine semantische Ambiguität, nicht primär eine lexikalische Stilfrage. [Analytische Schlussfolgerung aus S1, S6 und P1]. citeturn0search4turn19search2turn19search3

Für das Projekt folgt daraus: Ein bewusster Oberbegriff `Entity` oder `Artifact` kann gerechtfertigt sein; ein mittlerer Domänenbegriff sollte dagegen möglichst verraten, *welche Art* von Ding er meint. Gerade bei „Data“ ist es günstiger, etwa zwischen `DataType`, `DataValue`, `Dataset`, `FileArtifact` und `PortValue` zu unterscheiden, **wenn diese Unterscheidungen fachlich tatsächlich bestehen**. Das ist eine Designempfehlung, kein empirischer Nachweis für bestimmte Namen.

**Definitionen und Beispiele.** Hier ist die Community-Evidenz wesentlich einheitlicher. W3C empfiehlt Selbstbeschreibung von Vokabularen; OBO verlangt Textdefinitionen; CIDOC-CRM veröffentlicht für Klassen und Properties ausführliche Scope Notes und Beispiele; schema.org stellt Termseiten mit Definitionen und konkreten Markup-Beispielen bereit. [S1, S7, S13, S28, Best Practices/Dokumentation]. citeturn0search4turn21search20turn8search3turn13search1 Wright et al. berichten aus einem Ontologieentwicklungsprogramm, dass Definitionen, Synonyme und Beispiele zusammen mit Expertenreview Teil des wiederholten Entwicklungsprozesses waren. [P3, peer-reviewed]. citeturn1search8

Für fachfremde Ontologiekonsument:innen reicht deshalb eine automatisch erzeugte Tabelle „Class / domain / range“ nicht aus. Gute Dokumentation sollte zusätzlich mindestens ein **positives Beispiel**, bei leicht verwechselbaren Termen ein **Gegenbeispiel** und bei Beziehungen ein kleines vollständiges RDF-Beispiel zeigen. Das ist besonders wichtig bei workflow-nahen Unterscheidungen wie „Plan vs. Ausführung“, „Portdefinition vs. konkreter Wert“, „Artefakt vs. Version“ oder „Review-Aktivität vs. Review-Entscheidung“. [Synthese aus S1, S28, P3]. citeturn0search4turn13search1turn1search8

**Mehrsprachigkeit.** W3C empfiehlt mehrsprachige Labels, Definitionen und Kommentare; SKOS ist ausdrücklich auf sprachmarkierte `prefLabel`, `altLabel` und `hiddenLabel` ausgelegt. [S1, S3, Spezifikation]. citeturn0search4turn10search2 Dafür sollten nicht verschiedene IRIs für `Schritt`, `step` und `étape` entstehen; die stabile Ressource bekommt sprachspezifische Labels. Diese Trennung von Identität und Benennung ist gerade für Digital Humanities mit mehrsprachigen Nutzergruppen vorteilhaft. [S3, Spezifikation; analytische Anwendung]. citeturn10search2

Eine robuste Praxis wäre beispielsweise:

```turtle
dmw:WorkflowStep
    a owl:Class ;
    rdfs:label "workflow step"@en ;
    rdfs:label "Workflow-Schritt"@de ;
    skos:altLabel "process step"@en ;
    skos:definition "A planned unit of work ..."@en ;
    skos:definition "Eine geplante Arbeitseinheit ..."@de .
```

Dabei ist nicht entscheidend, ob die IRI `WorkflowStep`, `workflow-step` oder eine opake Kennung enthält; entscheidend ist, dass sie stabil bleibt und die human-readable Schicht gepflegt ist. [S1, S3, S6; Spezifikationen/Richtlinie]. citeturn0search4turn10search2turn19search2

**Competency Questions.** CQs sind in Ontology Engineering und besonders im Ontology-Design-Patterns-Umfeld ein etablierter Mechanismus, um Scope und erwartete Abfragen festzuhalten; der ODP-Katalog organisiert wiederverwendbare Muster als Lösungen wiederkehrender Modellierungsprobleme. [S17, Community-Dokumentation]. citeturn17search4 Die belastbare Evidenz, dass das bloße Publizieren von CQs die externe *Adoption* erhöht, ist allerdings schwach. Ihr direkter Wert liegt eher darin, Modellentscheidungen überprüfbar zu machen und Regressionen zu erkennen. Für das untersuchte Prozessproblem sollten CQs daher wie Akzeptanztests formuliert werden, etwa „Welche konkrete Tool-Version erzeugte dieses Artefakt?“, „Welcher Port erwartete welchen Datentyp?“ oder „Welche Release-Version enthält diese Change Set?“. Dass dies die Adoption kausal steigert, sollte nicht behauptet werden.

**WIDOCO, LODE, pyLODE und andere Generatoren.** WIDOCO erzeugt aus einer Ontologie HTML-Dokumentation, Cross-References, Diagramme und Metadaten und kann Änderungen zwischen Versionen dokumentieren; die Projektseite berichtet mehr als hundert dokumentierte Ontologien. Das ist ein **Adoptionsnachweis für das Tool**, nicht ein kontrollierter Beweis, dass WIDOCO-Dokumentation Domain Experts besser verstehen lässt. [S15, Practitioner Report; P10, Publikation]. citeturn15search28turn15search7 WIDOCO nutzt LODE für Teile der Cross-Reference-Dokumentation. [S15, Dokumentation]. citeturn15search0

pyLODE verfolgt denselben Grundzweck – statische, aus RDF/OWL abgeleitete Referenzdokumentation – und ist aktiv genug, dass Modellierungsdetails wie die Erkennung von Individuals in Issues diskutiert werden. Das illustriert zugleich die Grenze aller Generatoren: Was nicht sauber im Ontologiemodell bzw. in Annotationen steht, kann ein Generator kaum erklären. [S16, Software-/Issue-Dokumentation]. citeturn15search10 Es fand sich **keine belastbare vergleichende Nutzerstudie WIDOCO vs. LODE vs. pyLODE**, die für Historiker:innen oder Archivar:innen einen Sieger bestimmen würde.

Deshalb sollte ein Generator als **Referenzschicht**, nicht als gesamte Dokumentationsstrategie behandelt werden. Erfolgreiche Community-Projekte ergänzen maschinell generierte Termseiten um Narrativ, Modellierungsrezepte, Beispiele, Scope Notes, Migration Notes und Issue Tracker. CIDOC-CRM ist dafür ein besonders deutliches Gegenmodell zur rein generierten API-artigen Dokumentation. [S28, Dokumentation]. citeturn13search0turn13search1

**SKOS oder OWL?** SKOS ist bewusst ein leichtgewichtiges Modell für Knowledge-Organization-Systeme – Thesauri, Taxonomien und Concept Schemes – mit Labels, semantischen Beziehungen und Mapping-Relationen; es kann mit OWL kombiniert werden, ersetzt aber nicht die stärkere logische Modellierung einer OWL-Ontologie. [S3, W3C Recommendation]. citeturn10search2 Cox et al. sehen sowohl SKOS als auch OWL als geeignete standardisierte RDF-basierte Formen für FAIR-Vokabulare. [P8, peer-reviewed]. citeturn16search0

Es gibt **keinen guten empirischen Nachweis, dass SKOS generell „leichter adoptierbar“ als OWL ist**. Es ist leichter, wenn das Problem tatsächlich ein kontrolliertes Vokabular ist. Für Klassen, Subklassen, Properties und inferenzfähige Beziehungen eines Workflow-Modells ist OWL/RDFS dagegen natürlicher. Eine hybride Lösung ist deshalb plausibel: Workflowstruktur in RDFS/OWL, während etwa offene Listen von Datenformaten, Review-Kategorien oder Tätigkeitsarten als SKOS Concept Schemes geführt werden, sofern dafür keine Klassenlogik benötigt wird. [S3, Spezifikation; analytische Schlussfolgerung]. citeturn10search2

**Nullbefunde zu Frage 1.** Es fand sich kein überzeugender kausaler Nachweis, dass CamelCase gegenüber kebab-case oder opaken IDs die Wiederverwendung erhöht; kein belastbarer Nachweis eines generellen Adoptionseffekts singulärer statt pluraler IRIs; kein Nachweis, dass generische Oberbegriffe per se die Adoption senken; und keine vergleichende Studie, die einen HTML-Dokumentationsgenerator als nachweislich überlegen für nicht-ontologische Nutzergruppen ausweist. Dagegen ist die Evidenz für **konsistente, eindeutige Labels; klare Definitionen; Beispiele; Community-Review; resolvierbare Identifikatoren und gute Dokumentation** wesentlich stärker. [P1–P3, S1, S6–S7]. citeturn19search3turn1search1turn1search8turn0search4turn19search2turn21search20

## Wiederverwendung und Upper-Ontology-Ausrichtung

**Frage 2 – Wiederverwenden, importieren, unterordnen oder spiegeln?**

„Reuse“ bezeichnet in RDF/OWL mindestens vier technisch unterschiedliche Dinge, die nicht verwechselt werden sollten.

Die semantisch stärkste Form ist **dieselbe externe IRI direkt zu verwenden**. Wenn die externe Ontologie vollständig mit `owl:imports` importiert wird, stehen dem Reasoner auch deren importierte Axiome zur Verfügung. Das maximiert die formale semantische Kopplung, kann aber große Abhängigkeiten, unerwünschte Inferenzen oder Inkonsistenzen einführen. Genau diese praktischen Probleme – große Ontologien, fortlaufende Änderungen und unbeabsichtigte Konsequenzen vollständiger Imports – waren Motivation für MIREOT. [P4, peer-reviewed]. citeturn22search2

MIREOT wählt deshalb die zweite Form: **externe Identität wiederverwenden, aber nur einen benötigten Ausschnitt übernehmen**. Der lokale Term bleibt beispielsweise `prov:Activity` oder ein OBO-Term mit seiner Original-IRI; übernommen wird nur genügend Information, um ihn lokal zu referenzieren. Das reduziert Importgröße und Abhängigkeitsprobleme, bedeutet aber auch, dass der lokale Reasoner nicht automatisch die vollständige Semantik der Quellontologie kennt. [P4, peer-reviewed]. citeturn22search2turn22search4

OBO-Praxis tendiert klar in Richtung „IRI wiederverwenden statt lokale Dublette erfinden“. Der OBO-Tutorialtext formuliert ausdrücklich, dass die Nutzung eines Reference-Ontology-Terms bedeutet, dessen IRI im eigenen Datensatz zu verwenden. OBO verlangt außerdem die Wiederverwendung bestehender Relation-Ontology-Relationen, wenn diese passen. [S7–S8, Richtlinie/Tutorial]. citeturn21search20turn23search16

Die dritte Möglichkeit ist **lokale Spezialisierung**:

```turtle
dmw:HistoricalSourceReview
    rdfs:subClassOf prov:Activity .
```

Das ist semantisch korrekt, wenn der lokale Begriff wirklich *enger* ist. Es ist **kein Synonym und keine Umbenennung** von `prov:Activity`. Ein OWL-Reasoner darf aus `dmw:HistoricalSourceReview(x)` auf `prov:Activity(x)` schließen, nicht umgekehrt. [S37, OWL-Spezifikation]. citeturn23search11 Wenn zwei Begriffe identisch gemeint sind, erzeugt bloßes Subclassing eine künstliche semantische Differenz.

Die vierte Form ist eine **lokale Spiegelung mit Mapping**, etwa:

```turtle
dmw:Activity owl:equivalentClass prov:Activity .
```

oder schwächer eine SKOS-Abbildung. `owl:equivalentClass` ist eine starke logische Aussage; sie ist für Reasoner wesentlich folgenreicher als ein informatives Mapping. SKOS-Mappings wie `skos:exactMatch` gehören dagegen zu einem Knowledge-Organization-Modell und sollten nicht automatisch als OWL-Klassengleichheit gelesen werden. [S3, S37, Spezifikationen]. citeturn10search2turn23search11

Für Fachnutzer:innen ist die Spiegelung verführerisch, weil das Projekt „schönere“ lokale Namen erhält. Für Interoperabilität entsteht aber ein zusätzlicher Term, dessen Beziehung zum Standard dauerhaft gepflegt werden muss. Wenn `dmw:Activity` *wirklich* exakt `prov:Activity` meint, bringt die neue Klasse meist wenig außer zusätzlicher Oberfläche. Wenn sie dagegen eigene Semantik hat, sollte diese Differenz in Definition und Axiomen sichtbar sein und nicht durch `equivalentClass` verwischt werden. [P5, peer-reviewed Practitioner-Evidence; P16, Preprint]. citeturn2search6turn24search35

Halper et al. fassen die Praxisprobleme der Wiederverwendung als Spannungen um ontologische Verpflichtungen, Granularität und Ambiguität zusammen. Sie sprechen sich nicht gegen Reuse aus, sondern gegen mechanisches Reuse ohne Prüfung der Bedeutung. [P5, peer-reviewed]. citeturn22search5 Der Überblick zu Ontology-Reuse-Ansätzen kommt sogar zu dem Befund, dass es bis dahin keine allgemein wirksame Entscheidungsmethode gab, die Entwickler zuverlässig zur „richtigen“ Reuse-Strategie führt. [P16, Preprint]. citeturn24search35

Auch OBO zeigt, dass Regeln allein keine perfekte Orthogonalität erzeugen. Untersuchungen von OBO-Ontologien fanden Überschneidungen trotz der starken Foundry-Prinzipien; spätere Foundry-Arbeit operationalisierte deshalb automatisierte Qualitätschecks und Nutzungsnachweise. [P6–P7, peer-reviewed]. citeturn21search2turn19search8 Damit ist „reuse existing terms“ ein sehr nützliches Default, aber kein Ersatz für eine semantische Äquivalenzprüfung.

**Praktische Entscheidungsregel für einen Workflow-Wortschatz:** Ist die Bedeutung identisch, die fremde IRI direkt verwenden; ist die lokale Bedeutung enger, subclass/subproperty verwenden; ist nur eine interoperable Korrespondenz bekannt, ein explizites Mapping veröffentlichen; ist die externe Semantik ungeeignet oder instabil, einen eigenen Term mit dokumentierter Abgrenzung prägen. Ein vollständiges `owl:imports` sollte nur dann gewählt werden, wenn die importierten Axiome tatsächlich Teil des gewünschten logischen Vertrags sind. [Synthese aus P4–P5, S8, S37]. citeturn22search2turn22search5turn23search16turn23search11

Das ist für PROV-O, P-Plan und wfdesc besonders relevant. Eine lokale `Step`-Klasse kann beispielsweise eine echte Spezialisierung eines Plan-/Workflow-Konzepts sein. Eine lokale Dublette von `prov:Agent`, `prov:Entity` oder `prov:Activity` ist dagegen nur dann gerechtfertigt, wenn das Projekt bewusst eine andere Bedeutung braucht; allein der Wunsch nach konsistenteren lokalen Namen ist ein schwacher Grund. [S23, S25, S33; Spezifikation/Dokumentation]. citeturn23search3turn23search24turn23search10

**Frage 3 – Upper Ontologies: normativ, optional oder gar nicht?**

OBO Foundry repräsentiert das **normative Alignment-Modell**: gemeinsame obere Kategorien, BFO-orientierte Architektur und gemeinsame Relation Ontology sollen mehrere Domänenontologien interoperabel machen. Die OBO-Foundry-Literatur berichtet über die schrittweise Operationalisierung dieser Prinzipien und zugleich darüber, dass reale Ontologien nicht immer vollständig konform sind. [P7, peer-reviewed; S7, Richtlinie]. citeturn19search8turn21search20

Der Nutzen liegt primär in einem gemeinsamen formalen Bezugssystem. Zwei Domänenontologien, die denselben Upper-Level-Begriff verwenden, können leichter zusammen klassifiziert und auf Widersprüche geprüft werden. Engineering-Arbeiten berichten entsprechende Interoperabilitätsgewinne durch BFO-Ausrichtung; das ist jedoch überwiegend technische Interoperabilitätsevidenz, **keine Studie zur Akzeptanz durch Historiker:innen oder andere Domain Experts**. [P7 und dokumentierte BFO-Praxis; Evidenzgrenze]. citeturn19search8

DOLCE-/DUL-basierte Ontologien verfolgen eine ähnliche Idee mit anderer ontologischer Grundposition: Domänenbegriffe werden unter einer formalen oberen Ontologie ausgerichtet oder aus Content Ontology Design Patterns zusammengesetzt. Der Ontology-Design-Patterns-Ansatz ist dabei besonders interessant, weil kleine wiederverwendbare Modellierungslösungen statt eines monolithischen Imports im Vordergrund stehen. [S17, Community-Dokumentation]. citeturn17search4

PROV-O und schema.org markieren das entgegengesetzte Ende des Spektrums. PROV-O standardisiert bewusst eine domänenübergreifende Provenance-Struktur, ohne seine Kernklassen normativ BFO oder DOLCE unterzuordnen; schema.org hat ebenfalls keine solche Upper-Ontology-Verpflichtung. DCAT und SKOS folgen demselben pragmatischen Muster. [S3, S13, S27, S33, Spezifikationen]. citeturn10search2turn8search2turn10search1turn23search10

Damit gibt es einen wichtigen **Nullbefund**: Unter den hier untersuchten Quellen fand sich keine belastbare kontrollierte Studie, nach der eine obligatorische BFO- oder DOLCE-Ausrichtung die Adoption eines Vokabulars durch nicht-ontologische Domänenexpert:innen steigert. Ebenso gibt es keinen belastbaren Nachweis, dass das Fehlen einer Upper Ontology die Adoption verursacht. Was dokumentiert ist, sind Interoperabilitätsvorteile auf der einen und zusätzliche Modellierungs-/Abhängigkeitskomplexität auf der anderen Seite. MIREOTs Motivation zeigt allgemein, dass externe Ontologieabhängigkeiten reale Wartungs- und Inferenzkosten haben können. [P4, peer-reviewed]. citeturn22search2

Für ein interdisziplinäres Digital-Humanities-Projekt ist deshalb ein **optionales Alignment-Artefakt** besonders attraktiv, sofern kein konkreter Grund für normatives BFO/DOLCE-Reasoning vorliegt:

```text
dmw-process.ttl              Kernvokabular
alignments/dmw-prov.ttl      zusätzliche PROV-Axiome, soweit nicht schon normativ
alignments/dmw-bfo.ttl       optionales BFO-Alignment
alignments/dmw-cidoc.ttl     optionales CIDOC/CRMinf-Alignment
```

So kann die Kernsemantik unabhängig verständlich bleiben, während Ontologieingenieur:innen formale Brücken laden können. Das ist eine risikobasierte Empfehlung aus der beobachteten Praxis, kein empirisch bewiesenes „bestes“ Muster. [Synthese aus P4–P5, S17, S33].

## Veröffentlichung und Versionierung im Vergleich

**Frage 4 – Vergleich der tatsächlichen Publishing-Praxis.**

Die Tabelle unterscheidet bewusst zwischen einem **Term-Namensraum** und einem **versionsspezifischen Ontologie-/Spezifikations-IRI**. „k. V.“ bedeutet: in den geprüften Primärquellen nicht belastbar verifiziert; es bedeutet nicht, dass das Feld in keiner historischen Datei vorkommt.

| Projekt | PID / Namespace und Term-IRIs | Versionierung und OWL-Metadaten | Human-/Machine-Publishing | Release-Praxis und Source |
|---|---|---|---|---|
| **PROV-O** | W3C-eigene Domain; `http://www.w3.org/ns/prov#`, **Hash**; Term-IRIs ohne Release-Nummer. [S33] | Recommendation 2013; Term-IRIs stabil. Ein einheitlich genutztes `owl:versionIRI`/`owl:priorVersion`-Muster konnte in der hier ausgewerteten Quelle nicht als zentrale Release-Schnittstelle verifiziert werden. [S33] | W3C-Spezifikation plus RDF/OWL-Artefakte; Quellhistorie in W3C-Repo. [S33] | Standardisierungsrelease, danach sehr stabil; Source `w3c/prov`. [S33, Spezifikation/Repo]. citeturn23search10 |
| **P-Plan** | `http://purl.org/net/p-plan#`, **PURL + Hash**; Terms versionsfrei. [S23] | Dokumentation weist u. a. Version 1.3 und datierte Dokumentationssnapshots aus; `owl:versionInfo` wurde historisch verwendet, durchgehendes `owl:versionIRI`/`priorVersion`-Schema hier nicht verifiziert. [S23] | PURL-Vokabular plus generierte HTML-Dokumentation und OWL. [S23] | Mehrere frühe Releases/Versionen um 2012–2014; keine regelmäßige heutige Kadenz belegt. [S23, Dokumentation]. citeturn3search0turn23search3 |
| **OPMW / OPMW-PROV** | Eigene OPMW-Domain, typischer Namespace `http://www.opmw.org/ontology/`, **Slash**; Terms nicht releasekodiert. [S24] | Ursprünglich OPM-basiert, später auch PROV-O-Erweiterung; belastbares einheitliches `versionIRI`-/`priorVersion`-Release-Schema in der geprüften Projektseite nicht dokumentiert. [S24] | Projektseite und maschinenlesbares Ontologieartefakt; Source im Knowledge Capture & Discovery-Umfeld. [S24] | Keine feste Release-Kadenz dokumentiert; Projektseite 2022 aktualisiert. [S24, Dokumentation]. citeturn23search9 |
| **wfdesc / wfprov** | Historische PURLs, u. a. `http://purl.org/wf4ever/wfdesc#` und entsprechend wfprov; **Hash**. [S25] | Stabile Term-IRIs; ein durchgehend dokumentiertes `owl:versionIRI`/`priorVersion`-Schema konnte nicht verifiziert werden. [S25] | Wf4Ever Research-Object-Ontologies, HTML-Primer und Repository. [S25] | Projektaktivität ist historisch; keine aktuelle regelmäßige Release-Kadenz. [S25, Dokumentation/Repo]. citeturn23search24turn23search17 |
| **CWLProv** | Kein isoliertes, monolithisches Ontologiesystem; Profil kombiniert Research Object, PROV und weitere Vokabulare. [S21] | Profilversion statt `owl:versionIRI`-zentrierter Ontologieversionierung; OWL-Felder daher teilweise **nicht anwendbar**. [S21] | Spezifikation/Markdown und maschinenlesbare RO-/JSON-LD-Strukturen; Quelltext auf GitHub. [S21] | Informelles Profil, Entwicklung im `common-workflow-language/cwlprov`-Repo; keine feste Ontologie-Release-Kadenz. [S21, Spezifikation/Repo]. citeturn6search3turn6search19 |
| **CWL Specification** | Spezifikations- statt klassischem OWL-Namespace-Modell; Dokumente deklarieren etwa `cwlVersion: v1.2`. [S22] | Versionen v1.0, v1.1, v1.2 und Patch-Releases; keine `owl:versionIRI`-Semantik erforderlich. [S22] | Normative HTML-Spezifikation, Schema-/SALAD-Artefakte und GitHub-Quellen. [S22] | Unregelmäßige standardähnliche Releases, mit Changelog und Patch-Versionen. [S22, Spezifikation]. citeturn6search5turn6search11turn6search17 |
| **RO-Crate / Profiles** | Profil-IRIs typischerweise persistent via `w3id`; Profiles sollen nach Möglichkeit MAJOR.MINOR-versioniert sein. Die eigentlichen Daten verwenden überwiegend schema.org und andere Vokabulare. [S19] | Versionierte Profil-/Spezifikations-IRIs statt OWL-Versionierungsmetadaten; `owl:versionIRI` nicht das primäre Verfahren. [S19] | W3ID-resolvierbare Profile, HTML-Spezifikation, JSON-LD Contexts und GitHub. [S19] | Versionen mit Changelog; 1.3 wurde am 23.06.2026 angekündigt. [S20, Release Notes]. citeturn7search2turn7search4 |
| **schema.org** | `https://schema.org/Term`, **Slash/eigene Domain**, Terms ohne Versionsnummer. [S13] | Release-Version liegt außerhalb der Term-IRI; kein `owl:versionIRI`-Vertrag. `schemaVersion` kann die verwendete Version beschreiben. [S13] | HTML-Termseiten mit eingebetteten strukturierten Daten; zusätzlich komplette maschinenlesbare Vokabulardateien und alte Snapshots. [S13] | Mehrere substantielle Updates pro Jahr; 30.1 vom 16.09.2026. Source auf GitHub. [S13, Dokumentation/Release Notes]. citeturn8search2turn8search0 |
| **SOSA/SSN** | W3C-Domain, **Slash**: `http://www.w3.org/ns/sosa/`, `.../ssn/`; Term-IRIs bleiben stabil. [S26] | Die Ontologien besitzen stabile Ontologie-IRIs und versionsspezifische IRIs; die Ausgabe 2023 nutzt versionsbezogene Pfade, während die unversionierte Ontologie-IRI auf die empfohlene Ausgabe führt. [S26] | W3C-HTML plus RDF-Serialisierungen; alte Editionen bleiben unter permanenten IRIs verfügbar. [S26] | Langsamer Standardszyklus: 2017, danach 2023-Edition; aktualisierte Recommendation-Seite vom 12.10.2026. [S26, Spezifikation]. citeturn10search0 |
| **DCAT** | `http://www.w3.org/ns/dcat#`, **Hash**, stabile Term-IRIs. [S27] | DCAT 2/3 ändern die Spezifikation, nicht die Term-IRIs. `owl:versionIRI` ist nicht die zentrale Nutzer-API. [S27] | W3C Recommendation plus Turtle, RDF/XML, JSON-LD u. a. [S27] | DCAT 1 → 2 → 3 über mehrjährige W3C-Zyklen; DCAT 3 Recommendation vom 22.08.2024. [S27, Spezifikation]. citeturn10search1 |
| **SKOS** | `http://www.w3.org/2004/02/skos/core#`, **Hash**; stabile Term-IRIs. [S3] | Die W3C Recommendation von 2009 bildet den stabilen Referenzstand; keine termweise Release-Nummer. [S3] | Normative HTML-Dokumentation und RDF/OWL-Schema. [S3] | Sehr stabil; kein schneller Release-Zyklus. [S3, Spezifikation]. citeturn10search2 |
| **Dublin Core Terms** | `http://purl.org/dc/terms/`, **PURL + Slash**, Term-IRIs stabil. [S4] | Releases werden als Vokabularstände datiert; Term-IRIs bleiben gleich. Kein allgemeines `owl:versionIRI`-Muster als primäre DCMI-Schnittstelle. [S4–S5] | Browserzugriff liefert human-readable Dokumentation; programmatische Zugriffe können RDF-Schemas erhalten – explizite Content-Negotiation-Praxis. [S4] | Seltene Releases, u. a. 2006/2008/2010/2012/2020; aktueller dokumentierter Stand 20.01.2020. [S5, Spezifikation/Release History]. citeturn11search0turn11search2 |
| **OBO Foundry Ontologies** | `http://purl.obolibrary.org/obo/...`, **PURL**; einzelne Term-IRIs stabil und typischerweise opak/numerisch. [S31] | Offizielle Releases **müssen** eindeutige, resolvierbare `owl:versionIRI`s haben; datierte Pfade `.../releases/YYYY-MM-DD/...` sind bevorzugt; `owl:versionInfo` soll korrespondieren. Term-IRIs enthalten die Release-Version nicht. [S9] | PURLs für Artefakte; Human Browsing häufig über OLS/OntoBee/Projektseiten statt derselben Term-URL. [S31] | Frequenz je Ontologie unterschiedlich – von häufigen Releases bis sehr selten; GitHub/ODK verbreitet. [S9, S31, Richtlinie/Registry]. citeturn1search0turn23search7turn24search33 |
| **CIDOC-CRM und Extensions** | Eigene Domain, stabiler Namespace `http://www.cidoc-crm.org/cidoc-crm/`; Extensions analog unter eigenen Pfaden. [S28–S29] | Versionen 7.x werden als explizite Modellstände veröffentlicht; die Community hat versionsspezifische OWL-IRIs weiter operationalisiert. Historische Praxis war stärker dokument-/dateibasiert als OBO. [S28] | Human-readable Definitionen, RDFS/OWL/JSON-LD/XML und Übersetzungen über die offizielle Seite. [S28] | Konsens-/SIG-getriebene, unregelmäßige Releases; 7.1.3 Feb. 2024 offiziell, 7.3.2 und 7.4 im Jahr 2026 als neuere Drafts. [S28, Dokumentation/Release History]. citeturn13search0 |
| **FIBO** | `https://spec.edmcouncil.org/fibo/ontology/.../`, **eigene Domain + Slash/303-Design**. Definitionsterm-IRIs werden versionsunabhängig gehalten. [S30] | Ontologiedateien verwenden `owl:versionIRI` mit datiertem Pfad; `skos:changeNote` ist umfangreich im Einsatz. Historische Datei-Notes beschreiben explizit die Trennung versionsunabhängiger Definitions-IRIs von versionsspezifischen Ontologie-IRIs. [S30] | Production-/Development-Publikationen, Viewer und RDF/OWL-Artefakte; Source GitHub. [S30] | Formale Production-Releases quartalsweise; Development kontinuierlich. [S30, Ontologiedatei/Release Policy]. citeturn14search4turn14search5 |
| **PKO – Process Knowledge Ontology** | `https://w3id.org/pko#`, **w3id + Hash**. [S32] | Geprüfte Datei enthält `owl:versionIRI <https://w3id.org/pko/2.0.0>`, `owl:priorVersion <https://w3id.org/pko/1.0.0>` und `owl:versionInfo "2.0.0"`; Terms bleiben im unversionierten Hash-Namespace. [S32] | W3ID + GitHub/Ontologiedatei. [S32] | 2.0.0 mit Datierung 29.06.2026; für eine langfristige regelmäßige Kadenz reicht die Historie noch nicht. [S32, Ontologiedatei]. citeturn3search12 |

Über diese sehr unterschiedlichen Communities hinweg ist die **stärkste Konvergenz** somit: **keine Release-Nummer in normalen Term-IRIs; stattdessen stabile Term-IRIs plus eine identifizierbare Version des Gesamtartefakts**. OBO und FIBO realisieren dies explizit über `owl:versionIRI`; RO-Crate und CWL tun funktional Ähnliches auf Spezifikations-/Profilebene; schema.org hält stabile Terms und versioniert Snapshots. [S9, S13, S19, S22, S30, S32]. citeturn1search0turn8search2turn7search2turn6search5turn14search4turn3search12

`owl:priorVersion` ist dagegen **nicht annähernd so universell**. PKO zeigt eine klare Nutzung; viele große W3C- und Community-Vokabulare stützen sich stärker auf Release Notes, Change Histories und versionierte Spezifikationen. Ebenso sind `dcterms:replaces` und `dcterms:isReplacedBy` als generische DCMI-Relationen verfügbar, aber keineswegs das dominierende Deprecation-Protokoll aller untersuchten Ontologien. [S4, S32; Spezifikation/Ontologiedatei]. citeturn11search0turn3search12

Für ein w3id-basiertes Projekt folgt daraus: Ein Muster wie

```text
Term:
https://w3id.org/hisqu/dmw/process/WorkflowStep
    oder bei Hash-Namespace:
https://w3id.org/hisqu/dmw/process#WorkflowStep

Ontologie:
https://w3id.org/hisqu/dmw/process

Release:
https://w3id.org/hisqu/dmw/process/2.0.0
```

ist community-konform, **sofern die betreffenden IRIs dereferenzierbar sind und alte Release-IRIs dauerhaft auf unveränderliche Artefakte führen**. OBO verlangt für `owl:versionIRI` ausdrücklich Resolvierbarkeit; FAIR-Praxis betont ebenfalls persistent resolvierbare Identifikatoren. [S9, P8, Richtlinie/peer-reviewed]. citeturn1search0turn16search0 Ein `owl:versionIRI`, das lediglich wie eine URL aussieht, aber nicht dereferenziert, erreicht diesen Zweck deshalb nur teilweise.

## Breaking Changes, Deprecation und Zeitpunkt von Umbenennungen

**Frage 5 – Wie behandeln etablierte Projekte Brüche?**

| Projekt/Community | Deprecation-Signal | Old → New | Alte IRI bleibt erreichbar? | Dokumentierte Praxis / Reasoner-Effekt |
|---|---|---|---|---|
| **OWL allgemein** | `owl:deprecated true` | Kein eingebauter Ersatzmechanismus zwingend enthalten | Hängt vom Publisher ab | `owl:deprecated` markiert einen Term, ersetzt ihn aber nicht semantisch. Ein Reasoner erhält dadurch **keine** Gleichheit mit einem neuen Term. [S37, Spezifikation]. citeturn23search11 |
| **OBO** | `owl:deprecated true`; Ersatzrelationen wie `IAO:0100001`/„term replaced by“ im Ökosystem | Explizite Replacement-/Consider-Information für Migration | Normalerweise ID-Erhaltung als obsoleter Term | ROBOT prüft u. a., dass eine replaced-by-Annotation nicht auf einem nicht-deprecated Term verwendet wird. [S11, Tool-/Policy-Dokumentation]. citeturn24search29 |
| **schema.org** | Status „deprecated“ / Verschiebung in **attic** | `schema:supersededBy` | **Ja**; Attic wurde ausdrücklich geschaffen, um frühere Links weiter zu bedienen | Alte Terms bleiben adressierbar; Publisher werden vor weiterer Nutzung gewarnt. `supersededBy` ist eine Vokabularrelation, keine OWL-Äquivalenz. [S14, Dokumentation]. citeturn24search6turn24search2 |
| **Dublin Core** | Release-/Statusmetadaten; DCMI stellt `dcterms:isReplacedBy` und `dcterms:replaces` bereit | Generische Replacement-Relationen | Persistenz der etablierten PURLs ist Kernpraxis | 2020 wurden sogar manche starken `rdfs:domain`/`range`-Aussagen abgeschwächt, ohne die Term-IRIs umzubenennen. [S4–S5]. citeturn11search0turn11search2 |
| **FIBO** | `owl:deprecated` plus Change Notes | Change Notes und spätere Entfernung | Für Übergangszeit ja; anschließend kann deprecated Content aus Production entfernt werden | Q4-2025-Notes dokumentieren Entfernung bereits länger deprecated Concepts; Policy/Release Notes nennen Übergangszeiträume von mehreren Quartalen bzw. mindestens mehreren Monaten. [S30]. citeturn14search0turn14search3turn14search6 |
| **SOSA/SSN** | Neue Ausgabe markiert/isoliert deprecated Material; `dep/`-Module | Übergang über neue Module/Definitionen | Historische Editionen bleiben unter permanenten Version-IRIs erhalten | W3C 2023 Edition bewahrt 2017-Artefakte und stellt deprecated modules getrennt bereit. [S26]. citeturn10search0 |
| **DCAT** | Änderungsverlauf und Kompatibilitätsnotizen statt einer einheitlichen termweisen Deprecation-API | Änderungen werden im Changelog erläutert | Stabile Namespace-IRIs | DCAT 3 betont Rückwärtskompatibilität und lockert teilweise Beschränkungen statt Terms umzubenennen. [S27]. citeturn10search1 |
| **RO-Crate** | Versionierter Spec/Profile-Übergang | Changelog/Migrationshinweise | Alte Spezifikationsstände bleiben identifizierbar | 1.3 dokumentiert u. a. URI-Änderungen bei Bioschemas `input`/`output`, die RDF-Consumer über mehrere RO-Crate-Versionen berücksichtigen müssen. [S20]. citeturn7search4 |
| **CWL** | Versions-/Patch-Changelog | Spezifikationsmigration | Alte Spezifikationen bleiben veröffentlicht | v1.0/v1.1/v1.2 sind explizite Sprachstände; Patches ändern die Spezifikation, während Dokumente ihre `cwlVersion` deklarieren. [S22]. citeturn6search5turn6search17 |
| **CIDOC-CRM** | Versionsdokumente, SIG-Entscheidungen und neue Modellstände | Dokumentierter Modellwechsel; nicht ein universelles `owl:deprecated`-Protokoll | Historische Versionen bleiben als Dokumente/Artefakte verfügbar | Evolution ist community-/issue-getrieben; maschinenlesbare Artefakte werden je Version angeboten. [S28–S29]. citeturn13search0turn12search1 |
| **PKO** | Versionssprung und `owl:priorVersion` | Vorversion maschinenlesbar verknüpft | Versions-IRI bleibt eigenständig | 1.0.0 → 2.0.0 demonstriert eine softwareähnliche Major-Version plus OWL-Versionmetadaten. [S32]. citeturn3search12 |

Daraus ergibt sich ein wichtiges technisches Prinzip: **Deprecation und semantische Ersetzung sind zwei getrennte Aussagen.** `owl:deprecated true` sagt „nicht mehr verwenden“, aber nicht „dieser Term bedeutet jetzt exakt X“. `schema:supersededBy`, OBO replaced-by oder `dcterms:isReplacedBy` geben eine Migrationsrichtung an, haben jedoch nicht automatisch die gleiche modelltheoretische Wirkung wie `owl:equivalentClass` oder `owl:equivalentProperty`. [S4, S11, S14, S37]. citeturn11search0turn24search29turn24search2turn23search11

Das ist besonders wichtig bei **Split und Merge**. Wird `OldTerm` in `NewA` und `NewB` geteilt, ist eine Äquivalenz zu einem der beiden normalerweise falsch. Ebenso kann bei einem Merge zweier alter Klassen in eine neue Oberklasse nicht automatisch jeder historische Datensatz semantisch verlustfrei migriert werden. In solchen Fällen sollte der Deprecation-Eintrag erklären, dass manuelle oder kontextabhängige Migration nötig ist, statt eine mathematisch zu starke `owl:equivalentClass`-Aussage zu verwenden. [S37, OWL-Spezifikation; analytische Anwendung]. citeturn23search11

**Domain-/Range-Änderungen sind echte Breaking Changes, auch ohne IRI-Wechsel.** DCMI liefert einen besonders lehrreichen Fall: 2020 wurden mehrere `rdfs:domain`- und `rdfs:range`-Aussagen durch schwächere `dcam:domainIncludes`/`rangeIncludes`-artige Aussagen ersetzt, gerade weil die RDFS-Konstrukte inferenzielle Konsequenzen haben. [S5, Release History]. citeturn11search2 DCAT arbeitet ebenfalls mit Kompatibilität und Constraint-Lockerungen. [S27, Spezifikation]. citeturn10search1 Für ein Workflow-Vokabular ist daher eine Änderung von beispielsweise

```turtle
dmw:hasOutput rdfs:range dmw:Artifact .
```

zu einer wesentlich anderen Range nicht bloß „Dokumentation“: sie kann Klassifikationen und Reasoner-Ergebnisse verändern.

**Semantic Versioning.** Es gibt Ansätze, Semantic Versioning auf Ontologien zu übertragen, und einzelne Projekte wie PKO verwenden softwareartige `2.0.0`-Nummern. OBO erlaubt neben datierten Versionen auch numerische/semver-artige Versionierungsstrategien, bevorzugt für viele Foundry-Workflows jedoch datierte, resolvierbare Release-PURLs. [S9, S32]. citeturn1search0turn3search12 CWL nutzt ebenfalls Major/Minor/Patch-artige Sprachversionen. [S22]. citeturn6search11

**Es existiert aber kein von den untersuchten Communities gemeinsam angenommener semantischer Versionsstandard für OWL-Ontologien.** Insbesondere gibt es keine universelle Übereinkunft, ob eine neue logische Entailment, eine gelockerte Range, eine geänderte Definition ohne Axiomänderung oder eine hinzugefügte Klasse jeweils Major, Minor oder Patch sein muss. OBO, FIBO, W3C, schema.org und CIDOC demonstrieren unterschiedliche Modelle. [S9, S13, S26–S30, dokumentierte Praxis]. citeturn1search0turn8search2turn10search0turn10search1turn13search0turn14search5

Für ein neues Projekt wäre eine **eigene explizite Change Classification** daher wertvoll, zum Beispiel:

| Change | Sinnvolle Projektklassifikation |
|---|---|
| neues Label, Übersetzung, Definition präzisiert ohne Bedeutungswechsel | Patch |
| neue additive Klasse/Property | Minor |
| neue optionale Alignment-Axiome | Minor |
| bestehende Term-IRI entfernt oder Bedeutung inkompatibel geändert | Major |
| Klasse gesplittet/merged | Major |
| `domain`/`range`, Cardinality oder Disjointness so verändert, dass bisher gültige Daten/Inferenzen brechen | Major |
| rein interne Dokumentations-/Generatoränderung | Patch |

Diese Tabelle ist **eine vorgeschlagene Projektpolitik**, kein bestehender Standard.

**Frage 6 – Wann umbenennen?**

Für die intuitive Behauptung „vor dem ersten öffentlichen Release ist Umbenennen billiger“ fand sich **keine kontrollierte Ontologie-Studie, die die Migrationskosten quantitativ misst**. Das ist ein klarer Nullbefund. Die Praxis etablierter Vokabulare bietet aber starke indirekte Evidenz: Sobald IRIs extern zitiert werden, investieren schema.org, OBO, FIBO, W3C und DCMI erhebliche Mechanismen darin, alte Identifikatoren nicht einfach verschwinden zu lassen. [S5, S9, S14, S26, S30]. citeturn11search2turn1search0turn24search6turn10search0turn14search0

schema.orgs Attic ist dafür nahezu ein Lehrbuchbeispiel: deprecated Terms werden **gerade deshalb erhalten, damit frühere Links weiterhin funktionieren**. [S14, Dokumentation]. citeturn24search6 OBO hält obsolete IDs und Replacement-Informationen für bestehende Annotationen vor. [S11, Tool-/Community-Praxis]. citeturn24search29 FIBO lässt deprecated Elemente mehrere Releases lang bestehen, bevor sie aus Production entfernt werden. [S30, Release Notes]. citeturn14search0turn14search3

RO-Crate 1.3 liefert einen jüngeren konkreten Migrationsfall: Änderungen an Bioschemas-IRIs für Workflow-Input/-Output-Beziehungen erfordern, dass RDF-basierte Consumer alte und neue URIs berücksichtigen. Die Release Notes nennen dies ausdrücklich als Upgrade-Aspekt. [S20, Release Notes]. citeturn7search4 Das ist keine Kostenmessung in Personentagen, aber ein realer Beleg dafür, dass eine URI-Änderung nach Adoption Kompatibilitätscode erzeugt.

Daraus folgt als **evidenzgestützte, aber inferenzielle** Regel:

> Solange ein Term nur intern oder in einem nachweislich kontrollierten Pre-Release-Ökosystem verwendet wird, ist eine IRI-Umbenennung vergleichsweise billig. Sobald externe RDF-Daten, Queries, Shapes, Software, Publikationen oder Alignments die IRI verwenden, sollte eine rein kosmetische Umbenennung vermieden werden; bei notwendiger semantischer Korrektur sollte die alte IRI deprecated, weiterhin resolvierbar und explizit auf den Nachfolger beziehungsweise die Migrationsanweisung verweisen. [Synthese aus S11, S14, S20, S30]. citeturn24search29turn24search6turn7search4turn14search0

Für einen **zweiten öffentlichen Release** ist deshalb zuerst zwischen *IRI-Namen* und *Fachlabels* zu unterscheiden. Sind etwa `dmw:InputData` oder `dmw:Item` lediglich stilistisch unschön, aber semantisch bereits richtig und extern verwendet, spricht die Evidenz eher für stabile IRIs mit besseren `rdfs:label`-/Definitionstexten. Ist ein Term dagegen fachlich falsch geschnitten – etwa ein einziger Term mischt Portdefinition und konkreten Laufzeitwert –, ist der zweite Release noch ein relativ guter Zeitpunkt für einen **sauber dokumentierten semantischen Schnitt mit Deprecation**, bevor mehr Abhängigkeiten entstehen. [Analytische Anwendung der vorstehenden Befunde].

## Fachliche Interpretation versus Entstehungsprozess, zusätzliche Findings und offene Probleme

**Frage 7 – Prozessmodell versus interpretative/scholarly acts.**

PROV-O bietet die klarste generische Trennung zwischen **Dingen, Tätigkeiten und Akteuren**: Ein Claim, Dokument, Annotationsergebnis oder RDF-Graph kann als `prov:Entity` behandelt werden; eine Lektüre, Berechnung oder Kuratierung als `prov:Activity`; Mensch, Software oder Agent als `prov:Agent`; die Entity kann aus der Activity hervorgehen und auf Quellen zurückgeführt werden. PROV sagt damit viel über die *Herkunft* einer Aussage, aber wenig darüber, ob eine Proposition geglaubt, bestritten oder logisch aus anderen Propositionen erschlossen wurde. [S33, W3C-Spezifikation]. citeturn23search10

Diese Trennung ist für Digital Humanities zentral. Die Aussage

```text
„Person X ist der Autor dieses Briefes.“
```

sollte nicht mit dem Vorgang

```text
„Historikerin H untersuchte Handschrift und Archivkontext
und kam am 2026-10-01 zu dieser Zuschreibung.“
```

verschmolzen werden. Der erste Teil ist eine fachliche Proposition; der zweite ist Provenance/Interpretation. PROV modelliert den zweiten Teil sehr gut, aber die epistemische Struktur des ersten nur indirekt. [S33, Spezifikation; analytische Anwendung]. citeturn23search10

**CRMinf** geht deutlich weiter. Die aktuelle CIDOC-CRM-Erweiterung ist speziell auf Argumentation, Beliefs, Proposition Sets, Inference Making und Provenance wissenschaftlicher Erkenntnisse zugeschnitten und wird gemeinsam mit CIDOC-CRM/CRMsci weiterentwickelt. [S29, Spezifikation/Dokumentation]. citeturn12search0turn12search1 Damit eignet sie sich gerade für Fälle wie „Kuratorin akzeptiert Zuschreibung“, „Historiker revidiert frühere Interpretation“ oder „aus Beobachtungen wird eine Hypothese abgeleitet“. Der Preis ist ein erheblich reichhaltigeres und für Gelegenheitsnutzer schwierigeres Modell.

**Web Annotation** trennt eine Annotation von ihrem Target und ihrem Body; zusätzliche Motivation, Quelle und spezifische Selektoren erlauben sehr feingranulare Annotationen eines Ausschnitts eines Dokuments oder Bildes. Die W3C-Arbeit unterscheidet ausdrücklich Annotation, Body, Target und Specific Resources. [S35, Spezifikations-/WG-Dokumentation]. citeturn25search8turn25search12 Für eine Historiker-Annotation „dieses Wort bezeichnet vermutlich Ort X“ ist das sehr natürlich. Web Annotation ist jedoch kein Workflow-Orchestrierungsmodell: Ports, Softwareversionen, Artefakt-Releases oder komplexe Inferenzketten gehören nicht zu seinem Kern.

**Nanopublications** kapseln typischerweise eine Assertion, deren Provenance und Publication Information getrennt in Named Graphs. Das macht eine kleine wissenschaftliche Behauptung zitierbar und provenance-aware, ohne den Claim selbst mit seiner Entstehungsgeschichte zu vermischen. [P12, preprint/Scholarly Model; aktuelle Nanopublication-Praxis]. citeturn25search2turn25search10 Der Vorteil ist extrem feine Zitier- und Provenance-Granularität; der Preis sind zusätzliche Graph-Strukturen, Identifikatoren und Publishing-Konventionen.

**Micropublications** verschieben den Schwerpunkt von bloßer Provenance auf **Claim, Evidence und Argumentationsstruktur**, einschließlich unterstützender beziehungsweise opponierender Evidenz. [P13, peer-reviewed]. citeturn25search32 Für historische Interpretationen kann das semantisch passender sein als ein bloßes Workflowmodell, aber es ist komplexer und weniger verbreitet als PROV/Web Annotation.

Damit lassen sich die Ansätze funktional auseinanderhalten:

| Bedarf | Geeigneter Ausgangspunkt | Haupttrade-off |
|---|---|---|
| „Wer/was erzeugte dieses Artefakt wann aus welcher Quelle?“ | PROV-O | Sehr interoperabel, aber epistemisch neutral. [S33] |
| „Welcher Workflow-Schritt/Port/Run produzierte es?“ | P-Plan, wfdesc/wfprov, CWL/CWLProv bzw. Workflow-RO-Crate | Workflow-spezifisch, aber nicht automatisch Modell wissenschaftlicher Geltung. [S21–S25] |
| „Welche Text-/Bildstelle wird kommentiert?“ | Web Annotation | Sehr gute Target-/Selector-Semantik; kein vollständiges Prozessmodell. [S35] |
| „Welche Proposition wird geglaubt und aus welchen Prämissen erschlossen?“ | CRMinf | Ausdrucksstark, aber konzeptionell schwerer. [S29] |
| „Welche kleine Behauptung samt Provenance soll separat zitierbar sein?“ | Nanopublication | Saubere Claim/Provenance-Trennung, zusätzlicher Packaging-Aufwand. [P12] |
| „Welche Evidenz unterstützt oder widerlegt einen Claim?“ | Micropublication / CRMinf | Reiches Argumentmodell, höhere Modellierungs- und UI-Komplexität. [P13, S29] |

Für zwei parallel entwickelte Geschwisterontologien – eine für Workflows, eine für historische Interpretation – spricht diese Evidenz gegen starke semantische Vermischung. Ein sinnvoller Schnitt wäre:

```text
Interpretationsontologie:
    Claim / Proposition / Interpretation / Attribution / Belief / Annotation

Prozessvokabular:
    Plan / Step / Run / Agent / Tool / Port / Artifact / ChangeSet / Release

gemeinsame Verknüpfung:
    PROV-O und gegebenenfalls CRMinf / Web Annotation
```

Dann kann etwa ein interpretativer Claim eine eigene Ressource sein, während der Prozess beschreibt, durch welche Lektüre-, AI-, Review- oder Softwareaktivität er entstanden ist. Das ist eine Architektur-Empfehlung aus den verglichenen Modellen, nicht eine W3C-Pflicht. [Synthese aus S29, S33, S35, P13]. citeturn12search0turn23search10turn25search8turn25search32

**Frage 8 – Findings außerhalb des Fragenkatalogs.**

**Erstens: Die stärkste Usability-Entscheidung kann die Wahl des Abstraktionsniveaus sein, nicht der Name eines Terms.** schema.org erzielt sehr breite Verwendung mit relativ lockerer Semantik und advisory `domainIncludes`/`rangeIncludes`; DCMI hat starke RDFS-Domain-/Range-Aussagen später teilweise gelockert. Das zeigt, dass ein formal eleganteres Modell nicht automatisch das interoperablere Anwendungsmodell ist. [S5, S13]. citeturn11search2turn8search2 Gerade bei „offenen Datentypen“ und heterogenen historischen Workflows sollte jedes harte OWL-Axiom darauf geprüft werden, ob seine inferenziellen Folgen tatsächlich gewollt sind.

**Zweitens: Ein Vokabular braucht zwei Dokumentationsschichten.** Ontologieingenieur:innen benötigen Axiome, Imports, Mappings und Versionsinformationen; Historiker:innen und Entwickler:innen benötigen Rezepte wie „So beschreibe ich einen manuellen Arbeitsschritt“, „So beschreibe ich einen LLM-Aufruf“, „So verknüpfe ich zwei Artefaktversionen“. W3C-, OBO-, CIDOC- und schema.org-Praxis stützt die Notwendigkeit reichhaltiger Human Documentation, während WIDOCO/LODE/pyLODE hauptsächlich die technische Referenz automatisieren. [S1, S7, S13, S15, S28]. citeturn0search4turn21search20turn8search3turn15search28turn13search1

**Drittens: Persistenz ist wichtiger als kosmetisch schöne IRIs.** OBO demonstriert dies besonders klar: opake Term-IDs entkoppeln fachliche Labeländerungen von Identitätsänderungen. schema.org zeigt die entgegengesetzte Kostenstruktur: lesbare Term-IRIs sind angenehm, verlangen bei einer echten Umbenennung aber explizite Supersession. [S6, S14, S31]. citeturn19search2turn24search2turn24search33 Das stellt die verbreitete Annahme infrage, dass eine öffentlich lesbare IRI den fachlichen Begriffsnamen dauerhaft „richtig“ kodieren müsse.

**Viertens: Resolvability sollte Teil der Release-Abnahme sein.** Ein `owl:versionIRI`, das nicht dereferenziert, verliert einen wesentlichen Vorteil von Web-identifizierten Releases. OBO macht dies zur expliziten Release-Anforderung; Cox et al. nennen global eindeutige, persistente und resolvierbare Identifikatoren als zentrales FAIR-Vocabulary-Merkmal. [S9, P8]. citeturn1search0turn16search0 Für w3id-basierte Projekte sollte daher ein CI-Test jede Ontologie-IRI, Version-IRI und gegebenenfalls zentrale Term-IRI per HTTP prüfen.

**Fünftens: Eine projektinterne Ontologie sollte nicht automatisch alles importieren, was sie wiederverwendet.** MIREOT entstand gerade aus den Problemen vollständiger Imports. Ein lokales Vokabular kann also externe IRIs verwenden, ohne sämtliche externen Axiome zu seinem eigenen normativen Vertrag zu machen. [P4]. citeturn22search2 Das ist besonders wichtig, wenn PROV, P-Plan, schema.org, CIDOC und andere gleichzeitig beteiligt sind.

**Sechstens – und dies stellt die Existenz eines projekt-spezifischen Prozessvokabulars teilweise infrage:** RO-Crate empfiehlt ausdrücklich die Wiederverwendung vorhandener Profile; CWLProv zeigt, wie ein Workflow-Provenance-Profil aus bestehenden Standards zusammengesetzt werden kann. [S21, S39]. citeturn6search19turn7search0 Wenn die wirklichen Anforderungen des Projekts im Wesentlichen „Workflow-Run + Inputs/Outputs + Agent/Tool + Resultate + Packaging + Provenance“ lauten, sollte ernsthaft geprüft werden, ob ein **Workflow Run RO-Crate/CWLProv/PROV-Profil plus kleine lokale Extension** weniger langfristige Wartung erzeugt als eine eigenständige Prozessontologie.

Dieser Befund **eliminiert** ein eigenes Vokabular allerdings nicht. Ein lokales Modell ist stärker gerechtfertigt, wenn es stabile, projektübergreifend nützliche Semantik für Dinge enthält, die die Profile nicht modellieren – etwa eine spezifische Trennung von Portdefinition und Portbelegung, nachvollziehbare Change Sets, Review-Zustände oder eine Versions-/Release-Struktur, die in vorhandenen Standards nur unzureichend beschrieben wird. Die richtige Frage ist daher nicht „Können wir einen eigenen Term modellieren?“, sondern „Welche externe Interoperabilität verlieren oder gewinnen wir durch ihn?“. [Synthese aus S21, S23–S25, S39]. citeturn6search19turn23search3turn23search9turn23search24turn7search0

**Siebtens: Für eine zweite öffentliche Version ist ein „term-by-term semantic audit“ sinnvoller als ein globales Renaming.** Für jeden lokalen Term sollte festgehalten werden: Definition; Beispiel; Gegenbeispiel; existierender externer Kandidat; Beziehung dazu (`same`, `narrower`, `broader`, `overlap`); externe Verwendung der bisherigen IRI; und Konsequenz einer Änderung. Diese Empfehlung folgt direkt aus den dokumentierten Reuse-Problemen zu Granularität und ontologischer Verpflichtung. [P5, P16]. citeturn22search5turn24search35

**Offene Probleme.** Die Literatur beantwortet mehrere für dieses Projekt entscheidende Fragen noch nicht überzeugend. Ungeklärt ist, wie stark reale nicht-ontologische Nutzergruppen zwischen verschiedenen IRI-/Naming-Stilen unterscheiden; wie hoch konkrete Migrationskosten einer verbreiteten RDF-IRI-Umbenennung in Personentagen sind; wann optionale Upper-Ontology-Alignments tatsächlich zu mehr interprojektischer Wiederverwendung führen; und welche Kombination aus automatisch generierter Referenz und task-orientierten Tutorials für Historiker:innen am besten funktioniert. Ebenfalls offen bleibt ohne Zugriff auf Nutzungsdaten, ob die bereits veröffentlichte Release-1-IRI des Beispielprojekts außerhalb des eigenen Repositories überhaupt verwendet wird.

Aus der vorhandenen Evidenz ergibt sich deshalb für den unmittelbar anstehenden Designentscheid eine relativ klare Priorisierung:

1. **Semantik vor Stil:** fachlich falsche Schnitte jetzt korrigieren; rein kosmetische IRI-Renames vermeiden, wenn die IRI bereits benutzt wird. [S14, S30].
2. **Stabile Terms, versionierte Releases:** Release-Nummer in `owl:versionIRI`, nicht in jede Term-IRI; jede Version-IRI resolvierbar und immutable machen. [S9, S26, S30, S32].
3. **Reuse by identity where truly identical:** PROV-/P-Plan-/sonstige Terms direkt verwenden, statt namensgleiche lokale Klassen zu spiegeln. [S8, P4–P5].
4. **Keine erzwungene Upper Ontology ohne Use Case:** erforderliche BFO/DOLCE-Ausrichtungen gegebenenfalls als separates Alignment veröffentlichen. [P4, P7].
5. **Deprecate, don’t erase:** alte IRIs erhalten, `owl:deprecated true` plus klare Ersatz-/Migrationsinformation und Release Notes veröffentlichen. [S11, S14, S30].
6. **Fachclaim und Produktionsprozess getrennt halten:** Prozessvokabular für Entstehung; Interpretations-/Claim-Modell für die Aussage; PROV/CRMinf/Web Annotation als Brücken. [S29, S33, S35].
7. **Profile-first prüfen:** für jeden lokalen Prozessbegriff begründen, weshalb ein bestehendes PROV/CWL/RO-Crate/P-Plan-Profil plus Extension nicht ausreicht. [S21, S39].

Diese sieben Punkte sind eine **Synthese** der untersuchten Evidenz, nicht der Anspruch auf einen neuen Standard. citeturn24search6turn14search4turn1search0turn23search16turn22search2turn24search29turn12search0turn23search10turn7search0

## Quellenverzeichnis und BibTeX

**Abrufdatum für sämtliche Webquellen: 27.10.2026.** Bei Seiten ohne belastbar ausgewiesenes Änderungsdatum ist „o. D.“ angegeben. `[S]` bezeichnet Spezifikation, Dokumentation, Ontologiedatei, Release Note oder Practitioner-Quelle; `[P]` bezeichnet wissenschaftliche Publikationen.

**[S1]** W3C. *Best Practices for Publishing Linked Data*. W3C Working Group Note, 9 January 2014. URL: https://www.w3.org/TR/ld-bp/ . [Best Practice/Spezifikation]. citeturn0search4

**[S2]** W3C. *Data on the Web Best Practices*. W3C Recommendation, 31 January 2017. URL: https://www.w3.org/TR/dwbp/ . [Spezifikation]. citeturn0search32

**[S3]** W3C, Miles, A.; Bechhofer, S. (eds.). *SKOS Simple Knowledge Organization System Reference*. W3C Recommendation, 18 August 2009. URL: https://www.w3.org/TR/skos-reference/ . [Spezifikation]. citeturn10search2

**[S4]** Dublin Core Metadata Initiative. *DCMI Metadata Terms*. Current authoritative vocabulary documentation, 20 January 2020. URL: https://www.dublincore.org/specifications/dublin-core/dcmi-terms/ . [Spezifikation]. citeturn11search0

**[S5]** Dublin Core Metadata Initiative. *DCMI Metadata Terms – Release History*. Latest documented vocabulary release 20 January 2020. URL: https://www.dublincore.org/specifications/dublin-core/dcmi-terms/release_history/ . [Release History]. citeturn11search2

**[S6]** OBO Foundry. *Naming Conventions (Principle 12)*. o. D.; current page accessed 27 October 2026. URL: https://obofoundry.org/principles/fp-012-naming-conventions.html . [Community Guideline]. citeturn19search2

**[S7]** OBO Foundry. *OBO Foundry Principles – Summary*, including Textual Definitions, Relations, Documentation, Naming and Change Notification. o. D.; accessed 27 October 2026. URL: https://obofoundry.org/principles/fp-000-summary.html . [Community Standard]. citeturn21search20turn19search5

**[S8]** Overton, J. et al. *OBO Tutorial: Using and Reusing Ontology Terms*. GitHub/OBO tutorial, o. D.; accessed 27 October 2026. URL: https://github.com/jamesaoverton/obo-tutorial/blob/master/docs/using-and-reusing.md . [Practitioner Documentation]. citeturn23search16

**[S9]** OBO Foundry. *Versioning Principle / Versioning Automated Check*. Current documentation accessed 27 October 2026. URL: https://obofoundry.org/principles/fp-004-versioning.html and https://obofoundry.org/principles/checks/fp_004 . [Community Standard/Test]. citeturn1search0turn23search7

**[S10]** OBO Foundry. *Documented Plurality of Users (Principle 9)*. o. D.; accessed 27 October 2026. URL: https://obofoundry.org/principles/fp-009-users.html . [Community Guideline]. citeturn21search8

**[S11]** ROBOT/OBO. *Misused Replaced-by Annotation*. Current report-query documentation, accessed 27 October 2026. URL: https://robot.obolibrary.org/report_queries/misused_replaced_by.html . [Tool/Policy Documentation]. citeturn24search29

**[S12]** Schema.org Community Group. *Schema.org Style Guide*. o. D.; accessed 27 October 2026. URL: https://schema.org/docs/styleguide.html . [Style Guide]. citeturn9search0

**[S13]** Schema.org Community Group. *How We Work; Release Listing; Developer Documentation*. Current documentation, including release 30.1 of 16 September 2026. URLs: https://schema.org/docs/howwework.html ; https://schema.org/docs/releases.html ; https://schema.org/docs/developers.html . [Documentation/Release History]. citeturn8search2turn8search0turn8search3

**[S14]** Schema.org Community Group. *Attic; supersededBy*. Current documentation, accessed 27 October 2026. URLs: https://schema.org/docs/attic.home.html ; https://schema.org/supersededBy . [Deprecation Documentation]. citeturn24search6turn24search2

**[S15]** Garijo, D. *WIDOCO Documentation and Reported Usages*. Current project documentation, accessed 27 October 2026. URL: https://dgarijo.github.io/Widoco/ . [Software Documentation/Practitioner Report]. citeturn15search28

**[S16]** RDFLib project. *pyLODE*. GitHub project and issue tracker, current access 27 October 2026. URL: https://github.com/RDFLib/pyLODE . [Software Documentation]. citeturn15search10

**[S17]** Ontology Design Patterns community. *Ontology Design Patterns Repository*. o. D.; accessed 27 October 2026. URL: https://ontologydesignpatterns.org/registry/navigation.php . [Community Repository]. citeturn17search4

**[S18]** FAIRsFAIR. *D2.5 FAIR Semantics Recommendations – Second Iteration*. 21 December 2020. Zenodo. URL: https://zenodo.org/records/5362010 . [Project Recommendation]. citeturn16search14

**[S19]** RO-Crate Community. *RO-Crate 1.2 – Profiles*. Version 1.2 documentation, accessed 27 October 2026. URL: https://www.researchobject.org/ro-crate/1.2/profiles.html . [Specification]. citeturn7search2

**[S20]** RO-Crate Community. *RO-Crate 1.3 released*. 23 June 2026. URL: https://www.researchobject.org/2026/06/23/ro-crate-1.3.html . [Release Notes]. citeturn7search4

**[S21]** Common Workflow Language project. *CWLProv*. Official repository and Research Object model documentation, accessed 27 October 2026. URL: https://github.com/common-workflow-language/cwlprov . [Profile Specification/Repository]. citeturn6search3turn6search19

**[S22]** Common Workflow Language project. *Common Workflow Language v1.2 / v1.2.1 Specification and Changelog*. v1.2, 2020 and subsequent patch documentation. URL: https://www.commonwl.org/v1.2/ . [Specification]. citeturn6search5turn6search11turn6search17

**[S23]** Garijo, D.; Gil, Y. et al. *The P-Plan Ontology*. Versioned documentation, including v1.3/historical 2013–2014 material. URL: http://purl.org/net/p-plan . [Ontology Documentation]. citeturn3search0turn23search3

**[S24]** Knowledge Capture and Discovery group. *OPMW-PROV: The Open Provenance Model for Workflows*. Project page, 9 May 2022. URL: https://knowledgecaptureanddiscovery.github.io/project/opmw/ . [Ontology Documentation]. citeturn23search9

**[S25]** Wf4Ever project. *Research Object Ontologies and Vocabularies Primer*. 13 April 2012; repository subsequently maintained historically. URL: https://wf4ever.github.io/ro-primer/ . [Ontology Documentation]. citeturn23search24turn23search17

**[S26]** W3C. *Semantic Sensor Network Ontology – 2023 Edition / SOSA-SSN*. Current Recommendation material, page published/updated 12 October 2026. URL: https://www.w3.org/TR/vocab-ssn/ . [Specification/Ontology]. citeturn10search0

**[S27]** W3C. *Data Catalog Vocabulary (DCAT) – Version 3*. W3C Recommendation, 22 August 2024. URL: https://www.w3.org/TR/vocab-dcat-3/ . [Specification/Ontology]. citeturn10search1

**[S28]** CIDOC CRM Special Interest Group. *CIDOC CRM Versions / Definition of CIDOC CRM*. Current version page, including 7.1.3 (February 2024), 7.3.2 and 7.4 drafts (2026). URL: https://cidoc-crm.org/versions-of-the-cidoc-crm . [Specification/Release History]. citeturn13search0turn13search1

**[S29]** CIDOC CRM SIG. *CRMinf – Argumentation Model: current version and version history*. Version 1.2.1, April 2026. URL: https://cidoc-crm.org/crminf . [Specification/Extension]. citeturn12search0turn12search1

**[S30]** EDM Council / OMG. *Financial Industry Business Ontology (FIBO): ontology files, release policy and releases*. Current repository and 2025 release material, accessed 27 October 2026. URLs: https://github.com/edmcouncil/fibo ; https://spec.edmcouncil.org/fibo/ . [Ontology Files/Release Policy]. citeturn14search4turn14search5turn14search0turn14search2

**[S31]** OBO Foundry. *OBO Registry and PURL Infrastructure*. Current registry, accessed 27 October 2026. URL: https://obofoundry.org/registry/ . [Registry/Infrastructure]. citeturn24search33

**[S32]** Process Knowledge Ontology project. *PKO ontology file, version 2.0.0*. Issued/modified 29 June 2026. URL: https://github.com/pk-ontology/ontology/ . [Ontology File]. citeturn3search12

**[S33]** W3C Provenance Working Group. *PROV-O: The PROV Ontology* and source repository. W3C Recommendation, 30 April 2013. URLs: https://www.w3.org/TR/prov-o/ ; https://github.com/w3c/prov . [Specification/Ontology]. citeturn23search10

**[S34]** HisQu. *datamodel-workflow, dmw-process.ttl*, URL supplied in the research task. Intended URL: https://github.com/HisQu/datamodel-workflow/blob/v2/server/src/dmw/content/process/graph/dmw-process.ttl . Access attempt 27 October 2026 returned 404; ontology contents therefore not independently verified. [Repository access result]. citeturn4view0

**[S35]** W3C Web Annotation Working Group. *Web Annotation Data Model*. W3C Recommendation, 23 February 2017. URL: https://www.w3.org/TR/annotation-model/ . [Specification]. Supporting W3C issue/use-case material documents Body/Target/SpecificResource distinctions. citeturn25search8turn25search12

**[S36]** Schema.org Community Group. *Schema.org Usage Statistics*. Google public-web aggregate data, August 2026. URL: https://schema.org/docs/usage.html . [Empirical web-use dataset/documentation]. citeturn8search9

**[S37]** W3C. *OWL Web Ontology Language Reference*. W3C Recommendation, 10 February 2004; complemented by OWL 2 Recommendations. URL: https://www.w3.org/TR/owl-ref/ . [Specification]. citeturn23search11

**[S38]** OBI Consortium. *OBI Term Guidelines*. Current practitioner guidelines, accessed 27 October 2026. URL: https://ddooley.github.io/obi-term-guidelines/ . [Practitioner Guideline]. citeturn19search13

**[S39]** RO-Crate Community. *RO-Crate Profiles Registry*. Current registry, accessed 27 October 2026. URL: https://www.researchobject.org/ro-crate/profiles . [Registry/Community Documentation]. citeturn7search0

**[P1]** Schober, D.; Smith, B.; Lewis, S. E.; Kusnierczyk, W.; Lomax, J.; Mungall, C.; Taylor, C. F.; Rocca-Serra, P.; Sansone, S.-A. *Survey-based naming conventions for use in OBO Foundry ontology development*. BMC Bioinformatics 10, 125, 2009. DOI: 10.1186/1471-2105-10-125. [Peer-reviewed]. citeturn19search3

**[P2]** Norris, E. et al. *Why and how to engage expert stakeholders in ontology development: insights from social and behavioural sciences*. 2021. PubMed Central full text. URL: https://pmc.ncbi.nlm.nih.gov/ . [Peer-reviewed]. citeturn1search1

**[P3]** Wright, A. J. et al. *Ontologies relevant to behaviour change interventions: a method for their development*. 2020. PubMed Central full text. [Peer-reviewed]. citeturn1search8

**[P4]** Courtot, M.; Gibson, F.; Lister, A. L.; Malone, J.; Schober, D.; Brinkman, R. R.; Ruttenberg, A. *MIREOT: The Minimum Information to Reference an External Ontology Term*. Applied Ontology 6(1), 23–33, 2011. DOI: 10.3233/AO-2011-0087. [Peer-reviewed]. citeturn22search2turn22search4

**[P5]** Halper, M.; Soldatova, L.; Brochhausen, M.; Maikore, F. S. et al. *Guidelines for the reuse of ontology content*. Applied Ontology 18(1), 5–29, 2023. DOI: 10.3233/AO-230275. [Peer-reviewed; guidelines partly based on practitioner experience]. citeturn22search5

**[P6]** Ghazvinian, A. et al. *How orthogonal are the OBO Foundry ontologies?* 2011. PubMed Central. [Peer-reviewed empirical ontology analysis]. citeturn21search2

**[P7]** Jackson, R. et al. *OBO Foundry in 2021: operationalizing open data principles to evaluate ontologies*. Database, 2021. PubMed Central. [Peer-reviewed/practitioner-community analysis]. citeturn19search8

**[P8]** Cox, S. J. D.; Gonzalez-Beltran, A. N.; Magagna, B.; Marinescu, M.-C. *Ten simple rules for making a vocabulary FAIR*. PLOS Computational Biology 17(6), e1009041, 2021. DOI: 10.1371/journal.pcbi.1009041. [Peer-reviewed]. citeturn16search0

**[P9]** Wilkinson, M. D. et al. *The FAIR Guiding Principles for scientific data management and stewardship*. Scientific Data 3, 160018, 2016. DOI: 10.1038/sdata.2016.18. [Peer-reviewed/comment]. citeturn18search0

**[P10]** Garijo, D. *WIDOCO: A Wizard for Documenting Ontologies*. 2017. Universidad Politécnica de Madrid publication record. URL: https://portalcientifico.upm.es/en/ipublic/item/9812315 . [Peer-reviewed conference contribution/tool paper]. citeturn15search7

**[P11]** Khan, F. Z. et al. *Sharing interoperable workflow provenance: A review of best practices and their practical application in CWLProv*. GigaScience, 2019. DOI: 10.1093/gigascience/giz095. [Peer-reviewed]. citeturn6search2

**[P12]** Kuhn, T. et al. *Nanopublications: A Growing Resource of Provenance-Centric Scientific Linked Data*. 2018. arXiv:1809.06532; corresponding scholarly publication. URL: https://arxiv.org/abs/1809.06532 . [Preprint / scholarly model]. citeturn25search2

**[P13]** Clark, T.; Ciccarese, P. N.; Goble, C. A. *Micropublications: a semantic model for claims, evidence, arguments and annotations in biomedical communications*. Journal of Biomedical Semantics 5, 28, 2014. DOI: 10.1186/2041-1480-5-28. [Peer-reviewed]. citeturn25search32

**[P14]** Dooley, D. M. et al. *FoodOn: a harmonized food ontology to increase global food traceability, quality control and data integration*. npj Science of Food 2, 23, 2018. DOI: 10.1038/s41538-018-0032-6. [Peer-reviewed]. citeturn1search11

**[P15]** Kamdar, M. R. et al. *Investigating Term Reuse and Overlap in Biomedical Ontologies*. 2015. PubMed Central. [Peer-reviewed/conference research]. citeturn21search12

**[P16]** *The Landscape of Ontology Reuse Approaches*. arXiv:2011.12599, 2020. URL: https://arxiv.org/abs/2011.12599 . [Preprint]. citeturn24search35

**[P17]** Xu, F. et al. *Features of a FAIR Vocabulary*. 2023. PubMed Central. [Peer-reviewed]. citeturn16search19

### BibTeX

```bibtex
@techreport{S1_W3C_LDBP_2014,
  author       = {{World Wide Web Consortium}},
  title        = {Best Practices for Publishing Linked Data},
  institution  = {W3C},
  year         = {2014},
  month        = jan,
  url          = {https://www.w3.org/TR/ld-bp/},
  note         = {W3C Working Group Note, accessed 2026-10-27}
}

@techreport{S2_W3C_DWBP_2017,
  author       = {{World Wide Web Consortium}},
  title        = {Data on the Web Best Practices},
  institution  = {W3C},
  year         = {2017},
  month        = jan,
  url          = {https://www.w3.org/TR/dwbp/},
  note         = {W3C Recommendation, accessed 2026-10-27}
}

@techreport{S3_SKOS_2009,
  author       = {Miles, Alistair and Bechhofer, Sean},
  title        = {SKOS Simple Knowledge Organization System Reference},
  institution  = {W3C},
  year         = {2009},
  month        = aug,
  url          = {https://www.w3.org/TR/skos-reference/},
  note         = {W3C Recommendation, accessed 2026-10-27}
}

@misc{S4_DCMI_Terms_2020,
  author       = {{Dublin Core Metadata Initiative}},
  title        = {DCMI Metadata Terms},
  year         = {2020},
  month        = jan,
  url          = {https://www.dublincore.org/specifications/dublin-core/dcmi-terms/},
  note         = {Current authoritative vocabulary documentation; accessed 2026-10-27}
}

@misc{S5_DCMI_ReleaseHistory,
  author       = {{Dublin Core Metadata Initiative}},
  title        = {DCMI Metadata Terms: Release History},
  year         = {2020},
  url          = {https://www.dublincore.org/specifications/dublin-core/dcmi-terms/release_history/},
  note         = {Accessed 2026-10-27}
}

@misc{S6_OBO_Naming,
  author       = {{OBO Foundry}},
  title        = {Naming Conventions (Principle 12)},
  url          = {https://obofoundry.org/principles/fp-012-naming-conventions.html},
  note         = {Community guideline; accessed 2026-10-27}
}

@misc{S7_OBO_Principles,
  author       = {{OBO Foundry}},
  title        = {OBO Foundry Principles: Summary},
  url          = {https://obofoundry.org/principles/fp-000-summary.html},
  note         = {Accessed 2026-10-27}
}

@misc{S8_OBO_Reuse_Tutorial,
  author       = {Overton, James and others},
  title        = {OBO Tutorial: Using and Reusing Ontology Terms},
  url          = {https://github.com/jamesaoverton/obo-tutorial/blob/master/docs/using-and-reusing.md},
  note         = {Accessed 2026-10-27}
}

@misc{S9_OBO_Versioning,
  author       = {{OBO Foundry}},
  title        = {Versioning Principle and Automated Check},
  url          = {https://obofoundry.org/principles/checks/fp_004},
  note         = {Accessed 2026-10-27}
}

@misc{S10_OBO_Users,
  author       = {{OBO Foundry}},
  title        = {Documented Plurality of Users (Principle 9)},
  url          = {https://obofoundry.org/principles/fp-009-users.html},
  note         = {Accessed 2026-10-27}
}

@misc{S11_ROBOT_ReplacedBy,
  author       = {{ROBOT / OBO}},
  title        = {Misused Replaced-by Annotation},
  url          = {https://robot.obolibrary.org/report_queries/misused_replaced_by.html},
  note         = {Accessed 2026-10-27}
}

@misc{S12_Schema_Style,
  author       = {{Schema.org Community Group}},
  title        = {Schema.org Style Guide},
  url          = {https://schema.org/docs/styleguide.html},
  note         = {Accessed 2026-10-27}
}

@misc{S13_Schema_Work,
  author       = {{Schema.org Community Group}},
  title        = {How We Work and Release Listing},
  year         = {2026},
  url          = {https://schema.org/docs/howwework.html},
  note         = {Includes release 30.1, 2026-09-16; accessed 2026-10-27}
}

@misc{S14_Schema_Deprecation,
  author       = {{Schema.org Community Group}},
  title        = {Schema.org Attic and supersededBy},
  url          = {https://schema.org/docs/attic.home.html},
  note         = {Accessed 2026-10-27}
}

@misc{S15_WIDOCO,
  author       = {Garijo, Daniel},
  title        = {WIDOCO Documentation and Reported Usages},
  url          = {https://dgarijo.github.io/Widoco/},
  note         = {Accessed 2026-10-27}
}

@misc{S16_pyLODE,
  author       = {{RDFLib Project}},
  title        = {pyLODE},
  url          = {https://github.com/RDFLib/pyLODE},
  note         = {Software repository; accessed 2026-10-27}
}

@misc{S17_ODP,
  author       = {{Ontology Design Patterns Community}},
  title        = {Ontology Design Patterns Repository},
  url          = {https://ontologydesignpatterns.org/registry/navigation.php},
  note         = {Accessed 2026-10-27}
}

@misc{S18_FAIRsFAIR,
  author       = {{FAIRsFAIR}},
  title        = {D2.5 FAIR Semantics Recommendations: Second Iteration},
  year         = {2020},
  month        = dec,
  url          = {https://zenodo.org/records/5362010},
  note         = {Accessed 2026-10-27}
}

@misc{S19_ROCrate_Profiles,
  author       = {{RO-Crate Community}},
  title        = {RO-Crate 1.2: Profiles},
  url          = {https://www.researchobject.org/ro-crate/1.2/profiles.html},
  note         = {Accessed 2026-10-27}
}

@misc{S20_ROCrate_13,
  author       = {{RO-Crate Community}},
  title        = {RO-Crate 1.3 Released},
  year         = {2026},
  month        = jun,
  day          = {23},
  url          = {https://www.researchobject.org/2026/06/23/ro-crate-1.3.html},
  note         = {Release notes; accessed 2026-10-27}
}

@misc{S21_CWLProv,
  author       = {{Common Workflow Language Project}},
  title        = {CWLProv},
  url          = {https://github.com/common-workflow-language/cwlprov},
  note         = {Official repository; accessed 2026-10-27}
}

@misc{S22_CWL12,
  author       = {{Common Workflow Language Project}},
  title        = {Common Workflow Language v1.2 Specification},
  year         = {2020},
  url          = {https://www.commonwl.org/v1.2/},
  note         = {Including subsequent patch documentation; accessed 2026-10-27}
}

@misc{S23_PPlan,
  author       = {Garijo, Daniel and Gil, Yolanda and others},
  title        = {The P-Plan Ontology},
  url          = {http://purl.org/net/p-plan},
  note         = {Ontology and versioned documentation; accessed 2026-10-27}
}

@misc{S24_OPMW,
  author       = {{Knowledge Capture and Discovery Group}},
  title        = {OPMW-PROV: The Open Provenance Model for Workflows},
  year         = {2022},
  month        = may,
  day          = {9},
  url          = {https://knowledgecaptureanddiscovery.github.io/project/opmw/},
  note         = {Accessed 2026-10-27}
}

@misc{S25_Wf4Ever,
  author       = {{Wf4Ever Project}},
  title        = {Research Object Ontologies and Vocabularies Primer},
  year         = {2012},
  month        = apr,
  url          = {https://wf4ever.github.io/ro-primer/},
  note         = {Accessed 2026-10-27}
}

@techreport{S26_SOSA_SSN,
  author       = {{World Wide Web Consortium}},
  title        = {Semantic Sensor Network Ontology},
  institution  = {W3C},
  year         = {2026},
  url          = {https://www.w3.org/TR/vocab-ssn/},
  note         = {2023 Edition/current Recommendation material; accessed 2026-10-27}
}

@techreport{S27_DCAT3,
  author       = {{World Wide Web Consortium}},
  title        = {Data Catalog Vocabulary (DCAT) -- Version 3},
  institution  = {W3C},
  year         = {2024},
  month        = aug,
  day          = {22},
  url          = {https://www.w3.org/TR/vocab-dcat-3/},
  note         = {W3C Recommendation; accessed 2026-10-27}
}

@misc{S28_CIDOC_CRM,
  author       = {{CIDOC CRM Special Interest Group}},
  title        = {CIDOC CRM Versions and Definition},
  year         = {2026},
  url          = {https://cidoc-crm.org/versions-of-the-cidoc-crm},
  note         = {Current version history; accessed 2026-10-27}
}

@misc{S29_CRMinf,
  author       = {{CIDOC CRM Special Interest Group}},
  title        = {CRMinf: Argumentation Model},
  year         = {2026},
  url          = {https://cidoc-crm.org/crminf},
  note         = {Version 1.2.1, April 2026; accessed 2026-10-27}
}

@misc{S30_FIBO,
  author       = {{EDM Council and Object Management Group}},
  title        = {Financial Industry Business Ontology (FIBO)},
  url          = {https://github.com/edmcouncil/fibo},
  note         = {Ontology files, release policy and releases; accessed 2026-10-27}
}

@misc{S31_OBO_Registry,
  author       = {{OBO Foundry}},
  title        = {OBO Registry and PURL Infrastructure},
  url          = {https://obofoundry.org/registry/},
  note         = {Accessed 2026-10-27}
}

@misc{S32_PKO,
  author       = {{Process Knowledge Ontology Project}},
  title        = {Process Knowledge Ontology, Version 2.0.0},
  year         = {2026},
  month        = jun,
  day          = {29},
  url          = {https://github.com/pk-ontology/ontology/},
  note         = {Ontology file; accessed 2026-10-27}
}

@techreport{S33_PROVO,
  author       = {{W3C Provenance Working Group}},
  title        = {PROV-O: The PROV Ontology},
  institution  = {W3C},
  year         = {2013},
  month        = apr,
  day          = {30},
  url          = {https://www.w3.org/TR/prov-o/},
  note         = {W3C Recommendation; source repository https://github.com/w3c/prov; accessed 2026-10-27}
}

@misc{S34_DMW,
  author       = {{HisQu}},
  title        = {datamodel-workflow: dmw-process.ttl},
  year         = {2026},
  url          = {https://github.com/HisQu/datamodel-workflow/blob/v2/server/src/dmw/content/process/graph/dmw-process.ttl},
  note         = {URL supplied by research task; returned 404 on 2026-10-27}
}

@techreport{S35_WebAnnotation,
  author       = {{W3C Web Annotation Working Group}},
  title        = {Web Annotation Data Model},
  institution  = {W3C},
  year         = {2017},
  month        = feb,
  day          = {23},
  url          = {https://www.w3.org/TR/annotation-model/},
  note         = {W3C Recommendation; accessed 2026-10-27}
}

@misc{S36_SchemaUsage,
  author       = {{Schema.org Community Group}},
  title        = {Schema.org Usage Statistics},
  year         = {2026},
  month        = aug,
  url          = {https://schema.org/docs/usage.html},
  note         = {Public-web aggregate statistics; accessed 2026-10-27}
}

@techreport{S37_OWLRef,
  author       = {{World Wide Web Consortium}},
  title        = {OWL Web Ontology Language Reference},
  institution  = {W3C},
  year         = {2004},
  month        = feb,
  day          = {10},
  url          = {https://www.w3.org/TR/owl-ref/},
  note         = {W3C Recommendation; accessed 2026-10-27}
}

@misc{S38_OBI_TermGuidelines,
  author       = {{OBI Consortium}},
  title        = {OBI Term Guidelines},
  url          = {https://ddooley.github.io/obi-term-guidelines/},
  note         = {Accessed 2026-10-27}
}

@misc{S39_ROCrate_Registry,
  author       = {{RO-Crate Community}},
  title        = {RO-Crate Profiles Registry},
  url          = {https://www.researchobject.org/ro-crate/profiles},
  note         = {Accessed 2026-10-27}
}

@article{P1_Schober2009,
  author       = {Schober, Daniel and Smith, Barry and Lewis, Suzanna E. and Kusnierczyk, Waclaw and Lomax, Jane and Mungall, Chris and Taylor, Chris F. and Rocca-Serra, Philippe and Sansone, Susanna-Assunta},
  title        = {Survey-based naming conventions for use in OBO Foundry ontology development},
  journal      = {BMC Bioinformatics},
  volume       = {10},
  pages        = {125},
  year         = {2009},
  doi          = {10.1186/1471-2105-10-125}
}

@article{P2_Norris2021,
  author       = {Norris, Emma and others},
  title        = {Why and how to engage expert stakeholders in ontology development: insights from social and behavioural sciences},
  year         = {2021},
  note         = {Peer-reviewed; PubMed Central full text; accessed 2026-10-27}
}

@article{P3_Wright2020,
  author       = {Wright, Alison J. and others},
  title        = {Ontologies relevant to behaviour change interventions: a method for their development},
  year         = {2020},
  note         = {Peer-reviewed; PubMed Central full text; accessed 2026-10-27}
}

@article{P4_Courtot2011,
  author       = {Courtot, M{\'e}lanie and Gibson, Frank and Lister, Allyson L. and Malone, James and Schober, Daniel and Brinkman, Ryan R. and Ruttenberg, Alan},
  title        = {MIREOT: The Minimum Information to Reference an External Ontology Term},
  journal      = {Applied Ontology},
  volume       = {6},
  number       = {1},
  pages        = {23--33},
  year         = {2011},
  doi          = {10.3233/AO-2011-0087}
}

@article{P5_Halper2023,
  author       = {Halper, Michael and Soldatova, Larisa and Brochhausen, Mathias and Maikore, Fatima Sabiu and others},
  title        = {Guidelines for the reuse of ontology content},
  journal      = {Applied Ontology},
  volume       = {18},
  number       = {1},
  pages        = {5--29},
  year         = {2023},
  doi          = {10.3233/AO-230275}
}

@article{P6_Ghazvinian2011,
  author       = {Ghazvinian, Amir and others},
  title        = {How orthogonal are the OBO Foundry ontologies?},
  year         = {2011},
  note         = {Peer-reviewed; PubMed Central full text}
}

@article{P7_OBOFoundry2021,
  author       = {Jackson, Rebecca and others},
  title        = {OBO Foundry in 2021: operationalizing open data principles to evaluate ontologies},
  journal      = {Database},
  year         = {2021},
  note         = {Peer-reviewed; PubMed Central full text}
}

@article{P8_Cox2021,
  author       = {Cox, Simon J. D. and Gonzalez-Beltran, Alejandra N. and Magagna, Barbara and Marinescu, Maria-Cristina},
  title        = {Ten simple rules for making a vocabulary FAIR},
  journal      = {PLOS Computational Biology},
  volume       = {17},
  number       = {6},
  pages        = {e1009041},
  year         = {2021},
  doi          = {10.1371/journal.pcbi.1009041}
}

@article{P9_Wilkinson2016,
  author       = {Wilkinson, Mark D. and others},
  title        = {The FAIR Guiding Principles for scientific data management and stewardship},
  journal      = {Scientific Data},
  volume       = {3},
  pages        = {160018},
  year         = {2016},
  doi          = {10.1038/sdata.2016.18}
}

@inproceedings{P10_Garijo2017,
  author       = {Garijo, Daniel},
  title        = {WIDOCO: A Wizard for Documenting Ontologies},
  year         = {2017},
  url          = {https://portalcientifico.upm.es/en/ipublic/item/9812315},
  note         = {Conference/tool paper; accessed 2026-10-27}
}

@article{P11_Khan2019,
  author       = {Khan, Farah Zaib and others},
  title        = {Sharing interoperable workflow provenance: A review of best practices and their practical application in CWLProv},
  journal      = {GigaScience},
  year         = {2019},
  doi          = {10.1093/gigascience/giz095}
}

@misc{P12_Kuhn2018,
  author       = {Kuhn, Tobias and Mero{\~n}o-Pe{\~n}uela, Albert and Malic, Alexander and Poelen, Jorrit H. and Hurlbert, Allen H. and others},
  title        = {Nanopublications: A Growing Resource of Provenance-Centric Scientific Linked Data},
  year         = {2018},
  eprint       = {1809.06532},
  archivePrefix= {arXiv},
  url          = {https://arxiv.org/abs/1809.06532}
}

@article{P13_Clark2014,
  author       = {Clark, Tim and Ciccarese, Paolo N. and Goble, Carole A.},
  title        = {Micropublications: a semantic model for claims, evidence, arguments and annotations in biomedical communications},
  journal      = {Journal of Biomedical Semantics},
  volume       = {5},
  pages        = {28},
  year         = {2014},
  doi          = {10.1186/2041-1480-5-28}
}

@article{P14_FoodOn2018,
  author       = {Dooley, Damion M. and others},
  title        = {FoodOn: a harmonized food ontology to increase global food traceability, quality control and data integration},
  journal      = {npj Science of Food},
  volume       = {2},
  pages        = {23},
  year         = {2018},
  doi          = {10.1038/s41538-018-0032-6}
}

@article{P15_Kamdar2015,
  author       = {Kamdar, Maulik R. and others},
  title        = {Investigating Term Reuse and Overlap in Biomedical Ontologies},
  year         = {2015},
  note         = {Peer-reviewed research; PubMed Central full text}
}

@misc{P16_OntologyReuseLandscape2020,
  title        = {The Landscape of Ontology Reuse Approaches},
  year         = {2020},
  eprint       = {2011.12599},
  archivePrefix= {arXiv},
  url          = {https://arxiv.org/abs/2011.12599},
  note         = {Preprint}
}

@article{P17_Xu2023,
  author       = {Xu, F. and others},
  title        = {Features of a FAIR Vocabulary},
  year         = {2023},
  note         = {Peer-reviewed; PubMed Central full text; accessed 2026-10-27}
}
```