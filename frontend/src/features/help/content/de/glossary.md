# Glossar

Die Begriffe von DMW, jeder mit einer Bedeutung.

## Abzweigung {#fork}

Eine Kopie eines Durchlaufes ab einem bestimmten Arbeitsschritt, die für sich weitergeführt wird. Das
Original bleibt, wie es ist. Abzweigungen können an andere Nutzende übergeben werden.

## Agent {#agent}

Ein KI-Agent wie Claude Code oder Codex ist ein Large Language Modell, das selbstständig
ausgewählte Werkzeuge, wie zum Beispiel Websuchen oder das Ausführen von Befehlen im Terminal
durchführen kann.

Im DMW werden Agenten innerhalb von Durchläufen genutzt. Sie lesen Dokumente und
das Datenmodell über die Werkzeuge von DMW ein und schlagen Änderungen am Datenmodell vor.
Sie sind nicht befähigt diese Änderungen selbst durchzuführen.

## Änderungssatz {#change-set}

Im Änderungssatz eines Durchlaufes werden alle Änderungen am Datenmodell, am Datenkorpus oder
an Prozessschemata die im Durchlauf erarbeitet werden gesammelt. Die Änderungen werden erst
ins Projekt übernommen, wenn sie in einem Review-Schritt von einem Kurator oder einer Kuratorin
geprüft und genehmigt werden.

## Annotation {#annotation}

Ein markiertes Textstück mit einem Label, zum Beispiel „Mara Velt“ als Person markiert.

## Artefakt {#artifact}

Eine kuratierte, versionierte Datei wie eine Annotationsrichtlinie oder eine
Abkürzungstabelle, geprüft wie jedes Element.

## Connector {#connector}

Ein kleines Programm auf Ihrem PC, das den Agenten mit Ihrem eigenen Abonnement ausführt. Sie
koppeln es bei der Einrichtung des DMW einmal mit Ihrem Konto.

## Datenmodell {#data-model}

Wie das Projekt seine Welt beschreibt: Klassen, Eigenschaften, Shapes und Kompetenzfragen,
in Modulen abgelegt. Das Datenmodell beinhaltet eine Ontologie, Aussagen die innerhalb der
Ontologie getroffen werden können, sowie die Dokumentation darüber wie das Datenmodell
erstellt wurde.

## Dokument {#document}

Eine Arbeitseinheit im Korpus, etwa ein Brief oder ein Registereintrag.

## Element {#item}

Alles, was ein Projekt kuratiert und versioniert, etwa ein Prozessschema, ein Skill oder ein Modul
des Datenmodells, über alle seine Versionen, mit seinen Kuratorinnen und Kuratoren und seinem
Lebenszyklus.

## Erinnerung {#memory}

Eine kurze Notiz, die Agenten in späteren Durchlaufes lesen, für das Projekt oder eine Person
behalten, mit den Stellen, aus denen sie stammt.

## Export {#export}

Eine Veröffentlichung mit ihrer Provenienz herunterladen, als N-Quads oder TriG, oder sie in
ResearchSpace veröffentlichen.

## Host, live schalten {#host}

Die Person, deren Connector den Agenten für einen Durchlauf ausführt. Wer einen Durchlauf live
schaltet, hängt den eigenen Connector an.

## Inhaltsversion {#content-version}

Die Versionen aller Elemente eines Projekts bei einem gespeicherten Stand: Datenmodell,
Workflows, Skills, Werkzeuge und der Rest. Ein übernommener Änderungssatz ergibt eine neue
Inhaltsversion. Alte Versionen werde nicht gelöscht.

## Kompetenzfrage {#competency-question}

Natürlich sprachliche Anforderung in Frageform deren Beantwortung Sachverstand vorraussetzt.
Kompetenzfragen werden vom DMW in SPARGL Queries umgewandelt.

## Konflikt {#conflict}

Ein Befund, dass etwas, worauf andere Elemente sich verlassen, entfernt wurde oder ihnen nun
widerspricht.

## Korpus {#corpus}

Eine Sammlung an Dokumenten an denen ein Projekt arbeitet. Ein Projekt kann mehrere haben.

## Kuratorin, Kurator {#curator}

Eine Person, die Änderungssätze einer Art freigeben und übernehmen darf, etwa für das
Datenmodell.

## Labelliste {#label-list}

Die Labels, die beim Annotieren benutzt werden dürfen, jedes mit Beschreibung und Richtlinien.

## Stappellauf {#batch}

Initiiert zu einem Prozessschema Durchläufe für viele Dokumente. Für jedes Dokument wird ein
eigener Durchlauf erstellt.

## Projekt {#project}

Ein Korpus, sein Datenmodell und die Prozessschemata, die ein Team darauf anwendet.

## Provenienz {#provenance}

Der Nachweis, woher ein Ergebnis stammt: welche Dokumentversion, welcher Schritt, welche
Prozessschema-Version und welches LLM, und wer es geprüft hat.

## Prüfungen {#checks}

Prüfungen werden vom DMW nach jedem Schritt automatisch durchgeführt. Hierbei wird
geprüft, ob vorgeschlagene Änderungen zu Konflikten im Datenmodell führen würden.

## Review, übernehmen {#review}

Über einen Änderungssatz in seinem Durchlauf entscheiden: ihn als neue Version übernehmen,
Änderungen erbitten oder ihn verwerfen. Jede Entscheidung hält fest, wer, wann und warum.

## Schritt {#step}

Ein Schritt in einem Prozessschema oder in einem Durchlauf ist ein klar definierter, eigenständiger
Abschnitt oder eine einzelne Aktivität. Mehrere solcher Schritte hintereinander können als
Prozessschema gespeichert werden. In einem Durchlauf werden diese Arbeitsschritte dann nacheinander
auf ein Dokument angewendet.

## Segment {#segment}

Ein Teil eines Dokuments, auf den Annotationen und Ergebnisse verweisen, etwa die Anschrift
eines Briefs oder ein Absatz.

## Shape {#shape}

Eine Regel, der Daten folgen müssen, etwa „eine Pfründe gehört zu genau einer Diözese“,
geschrieben in SHACL.

## Skill {#skill}

Eine versionierte Anweisungsdatei für den Agenten, mit einer Beschreibung in einem Satz, die
Werkzeuge und Artefakte bündeln kann.

## Durchlauf {#thread}

Ein Stück Arbeit, gezeigt als Chat: Nachrichten, die Antworten des Agenten, die Schritte, die
er ausführte, und was sie erzeugten. Mehrere Menschen können in einem Durchlauf schreiben.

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

## Prozessschema {#workflow}

Eine gespeicherte, versionierte Folge von Schritten für eine Aufgabe. Er kann als Durchlauf
instanziiert werden, um eine Aufgabe zu bearbeiten.
