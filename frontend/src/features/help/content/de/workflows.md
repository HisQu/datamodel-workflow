# Workflows

Ein **Workflow** ist eine gespeicherte, versionierte Folge von Schritten für eine Aufgabe,
etwa „ein Dokument annotieren, dann eine Person die Markierungen prüfen lassen“. **Workflows**
listet die Workflows des Projekts und die Elemente, aus denen sie bestehen: Schritte, Prompts,
Werkzeuge, Skills, Artefakte und Labellisten.

## Einen Workflow lesen {#read}

Öffnen Sie einen Workflow, um ihn als Graph zu sehen. Die Schritte laufen von links nach
rechts; gestrichelte Linien bringen Eingaben herein, etwa eine Annotationsrichtlinie oder eine
Labelliste.

Jede Karte ist ein Schritt, seine Art steht über seinem Namen. Der
[Glossareintrag Schritt](/help/glossary#step) erklärt die einzelnen Arten.

**Alle Eingaben aufklappen** öffnet die Eingaben; **Liste** zeigt dasselbe als Text. Wie viel
jede Karte zeigt, wählen Sie in der Werkzeugleiste des Graphen oder in den
[Persönlichen Einstellungen](/help/profile#preferences).

## Einen Workflow ausführen {#run}

**Diesen Workflow ausführen…** öffnet die Durchlauf-Ansicht in Vorbereitung, mit diesem Workflow
gewählt. Siehe [Einen Durchlauf starten](/help/threads#start).

## Ein Element ändern oder neu anlegen {#edit}

**Bearbeiten** an einem Schritt, Prompt, Artefakt, Skill, einer Labelliste oder einem Workflow
öffnet einen kleinen Durchlauf, dessen erster Schritt der Editor ist. Speichern beantwortet
diesen Schritt; danach wird die Änderung im selben Durchlauf geprüft.

**Neu …** öffnet die Durchlauf-Ansicht in Vorbereitung mit den Workflows, die diese Art von
Element erzeugen, durch den Agenten oder von Hand.

Durchläufe, die schon laufen, behalten die Versionen, mit denen sie begannen. Neue Durchläufe und
Abzweigungen nutzen die neue Version.

Fügen Sie einen neuen Schritt im **Bearbeitungsmodus** des Workflow-Graphen hinzu, um ihn
zu nutzen. Beide Änderungen können in denselben Änderungssatz. Die Kuratoren eines
Artefakts prüfen es wie jedes andere Element.

### Elementversionen wählen {#item-versions}

Ein fixiertes Element behält seine Version, bis Sie eine andere wählen. Ein gleitendes
Element nutzt nach der Übernahme die neue Version.

### Einen Skill oder ein Artefakt schreiben {#skills-artifacts}

Schritte bieten ihrem Agenten Skills an. Der Agent lädt einen Skill, wenn dessen
Beschreibung zur Aufgabe passt. Skill-Kuratoren prüfen die Anleitung, bevor Agenten sie
nutzen. Skills können geprüfte Werkzeuge und Artefakte enthalten.

Artefakte sind Dateien wie Glossare, Checklisten und Richtlinien, die Schritte und Skills
lesen. Jede Übernahme ergibt eine feste Version; Durchläufe halten fest, welche sie genutzt haben.

## Kompetenzfragen schreiben {#competency-questions}

Eine Kompetenzfrage sagt, was die fertigen Daten beantworten müssen, mit einer Abfrage, die
das prüft. Starten Sie einen Durchlauf mit „Draft competency questions“ und sagen Sie mit eigenen
Worten, was Sie wissen wollen. Der Agent schreibt jede Frage mit ihrer Abfrage und schlägt sie
als einen Änderungssatz vor. Dann führt DMW die Prüfungen aus: Eine Frage ohne Antwort zeigt
eine Lücke im Datenmodell oder in den Daten.

## Einen Durchlauf als Workflow speichern {#save-as-workflow}

Hat ein Durchlauf eine gute Arbeitsweise gefunden, halten Sie sie fest: **Mehr → Als Workflow
speichern** listet die Schritte und Antworten des Durchlaufs. Benennen Sie den Workflow, nehmen
Sie heraus, was nicht dazugehört, wählen Sie, wann jeder Schritt startet, und wählen Sie
**Workflow vorschlagen**. Er geht ins Review.

## Den Prozess verbessern {#improve}

Um zu ändern, wie Ihr Team arbeitet, starten Sie einen Durchlauf mit „Improve this process“ und
beschreiben die Änderung: einen Schritt hinzufügen, einen Prompt schärfen, einen neuen
Workflow aus vorhandenen Schritten. Der Prozessassistent schlägt die Änderungen als
Änderungssatz vor; im selben Durchlauf laufen die Prüfungen, und Kuratorinnen und Kuratoren
prüfen und übernehmen ihn.
