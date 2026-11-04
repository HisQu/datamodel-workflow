# Glossar

Die Begriffe von DMW, jeder mit einer Bedeutung.

## Agent {#agent}

Ein KI-Agent wie Claude Code oder Codex ist ein Programm, das mit einem LLM selbstständig
ausgewählte Werkzeuge, wie zum Beispiel Websuchen oder das Ausführen von Befehlen im Terminal,
durchführen kann.

Im DMW werden Agenten innerhalb von Durchläufen genutzt. Sie lesen Dokumente und
das Datenmodell über die Werkzeuge von DMW ein und schlagen Änderungen am Datenmodell vor.
Sie sind nicht befähigt, diese Änderungen selbst durchzuführen.

## Änderungssatz {#change-set}

Im Änderungssatz eines Durchlaufes werden alle Änderungen am Datenmodell, am Datenkorpus oder
an Prozessschemata, die im Durchlauf erarbeitet werden, gesammelt. Die Änderungen werden erst
ins Projekt übernommen, wenn sie in einem Review-Schritt von einem Kurator oder einer Kuratorin
durchgesehen und freigegeben werden.

## Annotation {#annotation}

Ein markiertes Textstück mit einem Label, zum Beispiel „Mara Velt“ als Person markiert.

## Artefakt {#artifact}

Eine kuratierte, versionierte Datei wie eine Annotationsrichtlinie oder eine
Abkürzungstabelle, die wie jedes Element ins Review geht.

## Datenmodell {#data-model}

Wie das Projekt seine Welt beschreibt: Klassen, Eigenschaften, Shapes und Kompetenzfragen,
in Ontologiemodulen abgelegt. Das Datenmodell beinhaltet eine Ontologie, Aussagen, die innerhalb der
Ontologie getroffen werden können, sowie die Dokumentation darüber, wie das Datenmodell
erstellt wurde.

## Datenveröffentlichung {#release}

Angenommene Aussagen, eingefroren als geprüfte, lizenzierte Menge, die sich nie ändert,
geprüft gegen das Datenmodell einer Inhaltsversion.

## DMW Connector {#connector}

Ein kleines Programm auf Ihrem PC, das den Agenten mit Ihrem eigenen Abonnement ausführt. Sie
koppeln es bei der Einrichtung des DMW einmal mit Ihrem Konto.

## Dokument {#document}

Eine Arbeitseinheit im Korpus, etwa ein Brief oder ein Registereintrag.

## Durchlauf {#thread}

Ein Stück Arbeit, gezeigt als Chat: Nachrichten, die Antworten des Agenten, die Schritte, die
er ausführte, und was sie erzeugten. Mehrere Menschen können in einem Durchlauf schreiben.

## Element {#item}

Alles, was ein Projekt kuratiert und versioniert, etwa ein Prozessschema, ein Skill oder ein
Ontologiemodul des Datenmodells, über alle seine Versionen, mit seinen Kuratorinnen und
Kuratoren und seinem Lebenszyklus.

## Erinnerung {#memory}

Eine persönliche Notiz, die nur Sie und Ihre Agenten in späteren Durchläufen lesen können, mit
Links zu den Stellen, aus denen sie stammt.

## Fork {#fork}

Eine Kopie eines Durchlaufes bis zu einem bestimmten Arbeitsschritt, die für sich weitergeführt wird. Das
Original bleibt, wie es ist. Forks können an andere Nutzende übergeben werden.

## Herkunft {#provenance}

Der Nachweis, woher ein Ergebnis stammt: welche Dokumentversion, welcher Schritt, welche
Prozessschema-Version und welches LLM, und wer es im Review gesehen hat.

## Herunterladen, veröffentlichen {#export}

Eine Datenveröffentlichung mit ihrer Herkunft herunterladen, als N-Quads oder TriG, oder sie in
ResearchSpace veröffentlichen.

## Inhaltsversion {#content-version}

Die Versionen aller Elemente eines Projekts bei einem gespeicherten Stand: Datenmodell,
Prozessschemata, Skills, Werkzeuge und der Rest. Ein übernommener Änderungssatz ergibt eine neue
Inhaltsversion. Alte Versionen werden nicht gelöscht.

## Kompetenzfrage {#competency-question}

Natürlichsprachliche Anforderung in Frageform, deren Beantwortung Sachverstand voraussetzt.
Kompetenzfragen werden vom DMW in SPARQL-Abfragen umgewandelt.

## Konflikt {#conflict}

Ein Befund, dass etwas, worauf andere Elemente sich verlassen, entfernt wurde oder ihnen nun
widerspricht. Befunde werden in Konflikt, Bitte ansehen und Info sortiert.

## Korpus {#corpus}

Eine Sammlung an Dokumenten, an denen ein Projekt arbeitet. Ein Projekt kann mehrere haben.

## Kuratorin, Kurator {#curator}

Eine Person, die Änderungssätze einer Art freigeben und übernehmen darf, etwa für das
Datenmodell.

## Labelliste {#label-list}

Die Labels, die beim Annotieren benutzt werden dürfen, jedes mit Beschreibung und Richtlinien.

## Projekt {#project}

Ein Korpus, sein Datenmodell und die Prozessschemata, die ein Team darauf anwendet.

## Prozessschema {#workflow}

Eine gespeicherte, versionierte Folge von Schritten für eine Aufgabe. Es kann als Durchlauf
instanziiert werden, um eine Aufgabe zu bearbeiten.

## Prüfungen {#checks}

Prüfungen werden vom DMW nach jedem Schritt automatisch durchgeführt. Hierbei wird
geprüft, ob vorgeschlagene Änderungen zu Konflikten im Datenmodell führen würden. Ein Review
machen Menschen; eine Prüfung führt DMW aus.

## Review, freigeben, übernehmen {#review}

Was Menschen in seinem Durchlauf mit einem Änderungssatz tun: jeden Abschnitt als gesichtet
markieren, den Änderungssatz freigeben und ihn dann als neue Version übernehmen; oder ihn
zurücksenden oder verwerfen. Jede Entscheidung hält fest, wer, wann und warum.

## Schritt {#step}

Ein Schritt in einem Prozessschema oder in einem Durchlauf ist ein klar definierter, eigenständiger
Abschnitt oder eine einzelne Aktivität. Mehrere solcher Schritte hintereinander können als
Prozessschema gespeichert werden. In einem Durchlauf werden diese Arbeitsschritte dann nacheinander
auf ein Dokument angewendet.

### Agentenschritt {#step-agent}

Gibt dem Agenten eine Aufgabe.

### Personenschritt {#step-human}

Bittet jemanden, zu antworten, etwas im Review anzusehen oder zu entscheiden.

### Werkzeugschritt {#step-tool}

Führt ein freigegebenes Programm aus.

### Gesprächsschritt {#step-talk}

Schickt die Änderungen eines Reviews an den Agenten des Schritts im Review zurück.

## Segment {#segment}

Ein Teil eines Dokuments, auf den Annotationen und Ergebnisse verweisen, etwa die Anschrift
eines Briefs oder ein Absatz.

## Shape {#shape}

Eine Regel, der Daten folgen müssen, etwa „eine Pfründe gehört zu genau einer Diözese“,
geschrieben in SHACL.

## Skill {#skill}

Eine versionierte Anweisungsdatei für den Agenten, mit einer Beschreibung in einem Satz, die
Werkzeuge und Artefakte bündeln kann.

## Stapelverarbeitung {#batch}

Initiiert zu einem Prozessschema Durchläufe für viele Dokumente. Für jedes Dokument wird ein
eigener Durchlauf erstellt.

## Version {#version}

Ein fester Stand von etwas: einem Dokument, dem Datenmodell, einer Labelliste, einem
Prozessschema. Eine Version ändert sich nie; eine Änderung erzeugt eine neue.

## Werkzeug {#tool}

Ein freigegebenes, versioniertes Programm mit festgelegter Schnittstelle, das ein Schritt auf dem
PC ausführt, auf dem der Durchlauf läuft, oder das mit DMW kommt. Werkzeuge und die Skills, die
sie bündeln, sind die Elemente, die Code ausführen können. Läuft eine Werkzeugversion zum ersten
Mal auf einem PC, erlaubt die Person, der er gehört, das dort.

## Wo ein Durchlauf läuft {#host}

Der Agent eines Durchlaufs läuft auf dem PC einer Person, über deren DMW Connector. Ein Durchlauf
ist verbunden, solange dieser DMW Connector online ist. **Auf Ihrem PC ausführen** holt ihn auf
Ihren.
