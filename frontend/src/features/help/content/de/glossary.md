# Glossar

Die Begriffe von DMW, jeder mit einer Bedeutung.

## Agent {#agent}

Ein KI-Agent wie Claude Code oder Codex, der in einem Durchlauf arbeitet. Er liest Dokumente und
das Datenmodell über die Werkzeuge von DMW und schlägt Ergebnisse vor. Er ändert das Projekt
nie von selbst.

## Änderungssatz {#change-set}

Ein Vorschlag, ein oder mehrere Elemente gemeinsam zu ändern. Nichts darin zählt, bevor er
übernommen ist. Was zusammengehört, wird gemeinsam übernommen oder gar nicht.

## Annotation {#annotation}

Ein markiertes Textstück mit einem Label, etwa „Mara Velt“ als Person markiert.

## Artefakt {#artifact}

Eine kuratierte, versionierte Datei wie eine Annotationsrichtlinie oder eine
Abkürzungstabelle, die wie jedes Element ins Review geht.

## Datenmodell {#data-model}

Wie das Projekt seine Welt beschreibt: Klassen, Eigenschaften, Shapes und Kompetenzfragen,
in Ontologiemodulen abgelegt. Auch Ontologie genannt.

## Datenveröffentlichung {#release}

Angenommene Aussagen, eingefroren als geprüfte, lizenzierte Menge, die sich nie ändert,
geprüft gegen das Datenmodell einer Inhaltsversion.

## DMW Connector {#connector}

Ein kleines Programm auf Ihrem PC, das den Agenten mit Ihrem eigenen Abonnement ausführt. Sie
koppeln es einmal mit Ihrem Konto.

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

Eine Kopie eines Durchlaufs bis zu einem gewählten Durchlauf-Eintrag, die für sich
weitergeführt wird. Das Original bleibt, wie es ist.

## Herkunft {#provenance}

Der Nachweis, woher ein Ergebnis stammt: welche Dokumentversion, welcher Schritt, welche
Version des Prozessschemas und welches LLM, und wer es im Review gesehen hat. DMW hält ihn
fest; der Agent schreibt ihn nie.

## Herunterladen, veröffentlichen {#export}

Eine Datenveröffentlichung mit ihrer Herkunft herunterladen, als N-Quads oder TriG, oder sie in
ResearchSpace veröffentlichen.

## Inhaltsversion {#content-version}

Die Versionen aller Elemente eines Projekts bei einem gespeicherten Stand: Datenmodell,
Prozessschemata, Skills, Werkzeuge und der Rest. Ein übernommener Änderungssatz ergibt eine neue
Inhaltsversion.

## Kompetenzfrage {#competency-question}

Eine Frage, die die fertigen Daten beantworten müssen, etwa „Welche Pfründen hatte ein
Bittsteller inne?“, mit einer Abfrage (in SPARQL), die das prüft.

## Konflikt {#conflict}

Ein Befund, dass etwas, worauf andere Elemente sich verlassen, entfernt wurde oder ihnen nun
widerspricht. Befunde werden in Konflikt, Bitte ansehen und Info sortiert.

## Korpus {#corpus}

Die Menge der Dokumente, an denen ein Projekt arbeitet. Ein Projekt kann mehrere haben.

## Kuratorin, Kurator {#curator}

Eine Person, die Änderungssätze einer Art freigeben und übernehmen darf, etwa für das
Datenmodell.

## Labelliste {#label-list}

Die Labels, die beim Annotieren benutzt werden dürfen, jedes mit Beschreibung und Richtlinien.

## Projekt {#project}

Ein Korpus, sein Datenmodell und die Prozessschemata, die ein Team darauf anwendet.

## Prozessschema {#workflow}

Eine gespeicherte, versionierte Folge von Schritten für eine Aufgabe. Was läuft, ist ein
Durchlauf: Ein Durchlauf mit einem Prozessschema führt Sie durch dessen Schritte.

## Prüfungen {#checks}

Was DMW an jedem Änderungssatz automatisch prüft: ob sich das Datenmodell widerspricht, ob eine
Klasse keine Mitglieder haben kann, ob Daten zu den Shapes passen und ob die Kompetenzfragen
noch Antworten bekommen. Ein Review machen Menschen; eine Prüfung führt DMW aus.

## Review, freigeben, übernehmen {#review}

Was Menschen in seinem Durchlauf mit einem Änderungssatz tun: jeden Abschnitt als gesichtet
markieren, den Änderungssatz freigeben und ihn dann als neue Version übernehmen; oder ihn
zurücksenden oder verwerfen. Jede Entscheidung hält fest, wer, wann und warum.

## Schritt {#step}

Eine Stufe eines Prozessschemas.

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

Ein Prozessschema, angewendet auf viele Dokumente; jedes Dokument wird ein gewöhnlicher
Durchlauf.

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
