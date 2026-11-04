# Glossar

Die Begriffe von DMW, jeder mit einer Bedeutung.

## Abzweigung {#fork}

Eine Kopie eines Threads bis zu einem gewählten Eintrag, die für sich weitergeführt wird. Das
Original bleibt, wie es ist.

## Agent {#agent}

Ein KI-Agent wie Claude Code oder Codex ist ein Large Language Modell, das selbstständig
ausgewählte Werkzeuge, wie zum Beispiel Websuchen oder das Ausführen von Befehlen im Terminal
durchführen kann.

Im DMW werden Agenten innerhalb von Durchläufen genutzt. Sie lesen Dokumente und
das Datenmodell über die Werkzeuge von DMW ein und schlagen Änderungen am Datenmodell vor.
Sie sind nicht befähigt diese Änderungen selbst durchzuführen.

## Änderungssatz {#change-set}

Ein Vorschlag, ein oder mehrere Elemente gemeinsam zu ändern. Nichts darin zählt, bevor er
übernommen ist. Was zusammengehört, wird gemeinsam übernommen oder gar nicht.

## Annotation {#annotation}

Ein markiertes Textstück mit einem Label, etwa „Mara Velt“ als Person markiert.

## Artefakt {#artifact}

Eine kuratierte, versionierte Datei wie eine Annotationsrichtlinie oder eine
Abkürzungstabelle, geprüft wie jedes Element.

## Connector {#connector}

Ein kleines Programm auf Ihrem PC, das den Agenten mit Ihrem eigenen Abonnement ausführt. Sie
koppeln es einmal mit Ihrem Konto.

## Datenmodell {#data-model}

Wie das Projekt seine Welt beschreibt: Klassen, Eigenschaften, Shapes und Kompetenzfragen,
in Modulen abgelegt. Auch Ontologie genannt.

## Dokument {#document}

Eine Arbeitseinheit im Korpus, etwa ein Brief oder ein Registereintrag.

## Element {#item}

Alles, was ein Projekt kuratiert und versioniert, etwa ein Workflow, ein Skill oder ein Modul
des Datenmodells, über alle seine Versionen, mit seinen Kuratorinnen und Kuratoren und seinem
Lebenszyklus.

## Erinnerung {#memory}

Eine kurze Notiz, die Agenten in späteren Threads lesen, für das Projekt oder eine Person
behalten, mit den Stellen, aus denen sie stammt.

## Export {#export}

Eine Veröffentlichung mit ihrer Provenienz herunterladen, als N-Quads oder TriG, oder sie in
ResearchSpace veröffentlichen.

## Host, live schalten {#host}

Die Person, deren Connector den Agenten für einen Thread ausführt. Wer einen Thread live
schaltet, hängt den eigenen Connector an.

## Inhaltsversion {#content-version}

Die Versionen aller Elemente eines Projekts bei einem gespeicherten Stand: Datenmodell,
Workflows, Skills, Werkzeuge und der Rest. Ein übernommener Änderungssatz ergibt eine neue
Inhaltsversion.

## Kompetenzfrage {#competency-question}

Eine Frage, die die fertigen Daten beantworten müssen, etwa „Welche Pfründen hatte ein
Bittsteller inne?“, mit einer Abfrage (in SPARQL), die das prüft.

## Konflikt {#conflict}

Ein Befund, dass etwas, worauf andere Elemente sich verlassen, entfernt wurde oder ihnen nun
widerspricht. Befunde werden in conflict, check und info sortiert.

## Korpus {#corpus}

Die Menge der Dokumente, an denen ein Projekt arbeitet. Ein Projekt kann mehrere haben.

## Kuratorin, Kurator {#curator}

Eine Person, die Änderungssätze einer Art freigeben und übernehmen darf, etwa für das
Datenmodell.

## Labelliste {#label-list}

Die Labels, die beim Annotieren benutzt werden dürfen, jedes mit Beschreibung und Richtlinien.

## Lauf {#batch}

Ein Workflow, angewendet auf viele Dokumente; jedes Dokument wird ein gewöhnlicher Thread.

## Projekt {#project}

Ein Korpus, sein Datenmodell und die Workflows, die ein Team darauf anwendet.

## Provenienz {#provenance}

Der Nachweis, woher ein Ergebnis stammt: welche Dokumentversion, welcher Schritt, welche
Workflow-Version und welches LLM, und wer es geprüft hat. DMW hält ihn fest; der Agent
schreibt ihn nie.

## Prüfungen {#checks}

Was DMW an jedem Änderungssatz prüft: ob sich das Datenmodell widerspricht, ob eine Klasse
keine Mitglieder haben kann, ob Daten zu den Shapes passen und ob die Kompetenzfragen noch
Antworten bekommen.

## Review, übernehmen {#review}

Über einen Änderungssatz in seinem Thread entscheiden: ihn als neue Version übernehmen,
Änderungen erbitten oder ihn verwerfen. Jede Entscheidung hält fest, wer, wann und warum.

## Schritt {#step}

Ein Schritt in einem Workflow oder in einem Durchlauf ist ein klar definierter, eigenständiger
Abschnitt oder eine einzelne Aktivität. Mehrere solcher Schritte hintereinander bilden einen
Workflow. In einem Durchlauf werden diese Arbeitsschritte dann nacheinander auf ein oder
mehrere Dokumente angewendet.

### Agentenschritt {#step-agent}

Gibt dem Agenten eine Aufgabe.

### Personenschritt {#step-human}

Bittet jemanden, zu antworten, zu prüfen oder zu entscheiden.

### Werkzeugschritt {#step-tool}

Führt ein geprüftes Programm aus.

### Gesprächsschritt {#step-talk}

Schickt die Änderungen einer Prüfung an den Agenten des geprüften Schritts zurück.

## Segment {#segment}

Ein Teil eines Dokuments, auf den Annotationen und Ergebnisse verweisen, etwa die Anschrift
eines Briefs oder ein Absatz.

## Shape {#shape}

Eine Regel, der Daten folgen müssen, etwa „eine Pfründe gehört zu genau einer Diözese“,
geschrieben in SHACL.

## Skill {#skill}

Eine versionierte Anweisungsdatei für den Agenten, mit einer Beschreibung in einem Satz, die
Werkzeuge und Artefakte bündeln kann.

## Thread {#thread}

Ein Stück Arbeit, gezeigt als Chat: Nachrichten, die Antworten des Agenten, die Schritte, die
er ausführte, und was sie erzeugten. Mehrere Menschen können in einem Thread schreiben.

## Veröffentlichung {#release}

Angenommene Ergebnisse, eingefroren als geprüfte, lizenzierte Menge, die sich nie ändert,
geprüft gegen das Datenmodell einer Inhaltsversion.

## Version {#version}

Ein fester Stand von etwas: einem Dokument, dem Datenmodell, einer Labelliste, einem Workflow.
Eine Version ändert sich nie; eine Änderung erzeugt eine neue.

## Werkzeug {#tool}

Ein geprüftes, versioniertes Programm mit festgelegter Schnittstelle, das ein Schritt auf dem
PC des Hosts ausführt oder das mit DMW kommt. Werkzeuge und die Skills, die sie bündeln, sind
die Elemente, die Code ausführen können. Läuft eine Werkzeugversion zum ersten Mal auf einem
PC, erlaubt die Person, der er gehört, das dort.

## Workflow {#workflow}

Eine gespeicherte, versionierte Folge von Schritten für eine Aufgabe. Ein Thread mit ihm führt
Sie durch seine Schritte.
