# Durchläufe

Ein **Durchlauf** ist ein Stück Arbeit, gezeigt als Chat, der laufend gespeichert wird: ein Durchlauf
eines Workflows oder ein freies Gespräch mit dem Agenten. Auch jede Bearbeitung, jedes Review
und jede Erinnerung läuft in einem Durchlauf; die Durchlauf-Liste ist daher Ihr Eingang für alles,
was auf Sie wartet.

## Einen Durchlauf starten {#start}

Starten Sie ihn von einem Dokument, von einem Workflow (**Diesen Workflow ausführen…**) oder
unter **Durchläufe**. Die Durchlauf-Ansicht öffnet sich in Vorbereitung:

1. Wählen Sie einen Workflow, oder keinen für ein freies Gespräch.
2. Prüfen Sie die Eingaben, etwa das Dokument oder die Labelliste.
3. Wählen Sie **Starten**.

DMWs eigenes Projekt kann vorerst nur gelesen werden, dort startet also nichts: Beginnen Sie
Ihre Arbeit in einem Ihrer Projekte.

**Starten** legt den Durchlauf an. LLM-Aufrufe können Kosten verursachen, wenn ein Agent läuft.

Die Inhaltsversion bestimmt die Workflows, Prompts und das Datenmodell des Durchlaufs.
Standardmäßig ist die neueste gewählt.

## Live schalten {#go-live}

Ein neuer Durchlauf ist **gespeichert**: Menschen können lesen und schreiben, aber kein Agent
läuft. Ihr eigener Durchlauf geht von selbst live, auf dem Connector und mit dem Agenten, die
Sie zuletzt benutzt haben, oder auf Ihrem einzigen bereiten. Sonst wählen Sie unter **Wählen,
wo er läuft …** den Connector und ein Berechtigungsprofil, dann **Live schalten**; **Läuft mit** nennt
den Agenten (Claude Code oder Codex) und das LLM, und **Wählen** wählt eines, solange keines
gewählt ist. Sie sind nun der **Host**: Ihr Connector führt den Agenten für alle
in diesem Durchlauf aus.

Gehen Sie offline, ist der Durchlauf wieder gespeichert. Andere können ihn weiter lesen und
abzweigen.

> [!NOTE/Wenn eine Fähigkeit unbekannt ist]
> DMW sagt vielleicht, dass niemand gesagt hat, ob dieses LLM etwas kann, etwa wie viel
> Text es auf einmal liest. Die Turns laufen trotzdem. Wenn Ihr Team es weiß, wählen Sie
> **… für dieses Projekt festhalten…** und halten es in einem Capability-Override fest;
> Kuratoren prüfen ihn wie jede Änderung. Ein Durchlauf behält die Versionen, mit denen er
> begann; ein neuer Durchlauf nutzt die Angabe.

## Schritte und Ihre Prüfung {#steps}

Die [Schritte](/help/glossary#step) eines Workflows laufen der Reihe nach. Jedes Werkzeug,
das der Agent nutzt, erscheint als Zeile, und sein Ergebnis listet, was es erzeugt hat.

Lesen Sie bei jedem Personenschritt die Arbeit des Agenten, kommentieren Sie, wenn das Team
etwas wissen sollte, und bestätigen Sie. Sie müssen dem Workflow nie folgen: Schreiben Sie
frei, **überspringen** Sie einen Schritt, oder führen Sie ihn erneut aus.

Was Sie bestätigen, wird ein Änderungssatz, ein Vorschlag, der [geprüft](/help/reviews) wird,
bevor er zählt.

## Mit dem Agenten arbeiten {#messages}

Das Nachrichtenfeld unten ist für den Agenten: Jede Nachricht ist eine Bitte an ihn. Tippen
Sie **@**, um ein Dokument, ein Artefakt, ein Werkzeug oder eine Ihrer Erinnerungen
einzufügen, und **/** für einen Skill oder Prompt. Personen wirken über die Personenschritte
des Workflows mit, nicht im Chat.

In einem Durchlauf, der auf dem PC einer anderen Person läuft, wartet Ihre Nachricht, bis Sie
**Übernehmen**; dann läuft sie auf Ihrem eigenen Agenten.

Unter jeder Antwort zeigt **Details** das LLM, seinen Verbrauch und die Kosten, soweit der
Anbieter sie meldet.

## Abzweigen und übergeben {#fork}

- **Abzweigen** kopiert einen Durchlauf bis zu einem gewählten Eintrag, damit Sie allein
  weitermachen: mit anderen Schritten oder auf den neuesten Inhalts- und Workflow-Versionen.
  Nichts läuft von selbst erneut; Sie wählen, welche Schritte noch einmal laufen. Das
  Original bleibt, wie es ist.
- **Mehr → Übergeben …** gibt den Durchlauf an eine Kollegin oder einen Kollegen: Übergeben Sie
  die Host-Rolle, dann läuft der Agent auf deren PC, oder bieten Sie eine eigene Abzweigung
  an.

## Durchläufe wiederfinden {#find}

**Durchläufe** listet die Durchläufe des Projekts mit ihrem Zustand: *Live*, *Gespeichert*,
*Wartet auf Sie*. **Wartet auf Sie** enthält die Schritte, die Sie beantworten können,
Reviews eingeschlossen. Durchläufe, die jemand anderes hostet, stehen unter **Geteilt**, Ihre
Vorschläge, die noch auf andere warten, unter **Meine offenen Vorschläge**. Die Suche findet
Titel und Einträge.

Jeder Eintrag hat eine Nummer wie `#8`. **Referenz kopieren** gibt einen Link darauf, den Sie
in einen anderen Durchlauf einfügen können.
