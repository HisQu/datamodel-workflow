# Workflows

Ein **Workflow** ist eine gespeicherte, versionierte Folge von Schritten für eine Aufgabe,
etwa „ein Dokument annotieren, dann eine Person die Markierungen prüfen lassen“. **Workflows**
listet die Workflows des Projekts und die Elemente, aus denen sie bestehen: Schritte, Prompts,
Werkzeuge, Skills, Artefakte und Labellisten.

## Einen Workflow lesen {#read}

Öffnen Sie einen Workflow, um ihn als Graph zu sehen. Die Schritte laufen von links nach
rechts; gestrichelte Linien bringen Eingaben herein, etwa eine Annotationsrichtlinie oder eine
Labelliste.

Jede Karte ist ein Schritt, seine Art steht über seinem Namen:

- ein **Agentenschritt** gibt dem Agenten eine Aufgabe;
- ein **Personenschritt** bittet jemanden, zu antworten, zu prüfen oder zu entscheiden;
- ein **Werkzeugschritt** führt ein geprüftes Programm aus, ohne Agenten.

**Alle Eingaben aufklappen** öffnet die Eingaben; **Liste** zeigt dasselbe als Text. Wie viel
jede Karte zeigt, wählen Sie in der Werkzeugleiste des Graphen oder in den
[Persönlichen Einstellungen](/help/profile#preferences).

## Einen Workflow ausführen {#run}

**Diesen Workflow ausführen…** öffnet die Thread-Ansicht in Vorbereitung, mit diesem Workflow
gewählt. Siehe [Einen Thread starten](/help/threads#start).

## Ein Element ändern oder neu anlegen {#edit}

**Bearbeiten** an einem Schritt, Prompt, Artefakt, Skill, einer Labelliste oder einem Workflow
öffnet einen kleinen Thread, dessen erster Schritt der Editor ist. Speichern beantwortet
diesen Schritt; danach wird die Änderung im selben Thread geprüft.

**Neu …** öffnet die Thread-Ansicht in Vorbereitung mit den Workflows, die diese Art von
Element erzeugen, durch den Agenten oder von Hand.

Threads, die schon laufen, behalten die Versionen, mit denen sie begannen. Neue Threads und
Abzweigungen nutzen die neue Version.

Ein neuer Schritt läuft erst, wenn ein Workflow ihn einsetzt, im Bearbeitungsmodus des
Graphen; diese Änderung kann in denselben Änderungssatz. Ein Workflow oder Schritt, der eine
Version eines Elements fixiert, behält sie, bis er die neue fixiert; ein gleitender liest die
neue Version, sobald sie übernommen ist. Die Kuratoren eines Artefakts prüfen es wie
jedes andere Element.

## Kompetenzfragen schreiben {#competency-questions}

Eine Kompetenzfrage sagt, was die fertigen Daten beantworten müssen, mit einer Abfrage, die
das prüft. Starten Sie einen Thread mit „Draft competency questions“ und sagen Sie mit eigenen
Worten, was Sie wissen wollen. Der Agent schreibt jede Frage mit ihrer Abfrage und schlägt sie
als einen Änderungssatz vor. Dann führt DMW die Prüfungen aus: Eine Frage ohne Antwort zeigt
eine Lücke im Datenmodell oder in den Daten.

## Einen Thread als Workflow speichern {#save-as-workflow}

Hat ein Thread eine gute Arbeitsweise gefunden, halten Sie sie fest: **Mehr → Als Workflow
speichern** listet die Schritte und Antworten des Threads. Benennen Sie den Workflow, nehmen
Sie heraus, was nicht dazugehört, wählen Sie, wann jeder Schritt startet, und wählen Sie
**Workflow vorschlagen**. Er geht ins Review.

## Den Prozess verbessern {#improve}

Um zu ändern, wie Ihr Team arbeitet, starten Sie einen Thread mit „Improve this process“ und
beschreiben die Änderung: einen Schritt hinzufügen, einen Prompt schärfen, einen neuen
Workflow aus vorhandenen Schritten. Der Prozessassistent schlägt die Änderungen als
Änderungssatz zum Review vor.
