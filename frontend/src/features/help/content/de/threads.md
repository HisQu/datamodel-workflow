# Durchläufe

Ein **Durchlauf** ist ein Stück Arbeit, gezeigt als Chat, der laufend gespeichert wird: ein Durchlauf
eines Prozessschemas oder Arbeit mit dem Agenten ohne Prozessschema. Auch jede Bearbeitung, jedes Review
und jede Erinnerung läuft in einem Durchlauf; die Durchlauf-Liste ist daher Ihr Eingang für alles,
was auf Sie wartet.

## Einen Durchlauf starten {#start}

Starten Sie ihn von einem Dokument, von einem Prozessschema (**Durchlauf starten…**) oder
unter **Durchläufe**. Die Durchlauf-Ansicht öffnet sich in Vorbereitung:

1. Wählen Sie ein Prozessschema, oder arbeiten Sie ohne Prozessschema.
2. Prüfen Sie die Eingaben, etwa das Dokument oder die Labelliste.
3. Wählen Sie **Starten**.

DMWs eigenes Projekt kann vorerst nur gelesen werden, dort startet also nichts: Beginnen Sie
Ihre Arbeit in einem Ihrer Projekte.

**Starten** legt den Durchlauf an. LLM-Aufrufe können Kosten verursachen, wenn ein Agent läuft.

Die Inhaltsversion bestimmt die Prozessschemata, Prompts und das Datenmodell des Durchlaufs.
Standardmäßig ist die neueste gewählt.

## Verbinden {#go-live}

Ein neuer Durchlauf ist **nicht verbunden**: Menschen können lesen und schreiben, aber kein Agent
läuft. Ihr eigener Durchlauf verbindet sich von selbst, auf dem DMW Connector und mit dem Agenten, die
Sie zuletzt benutzt haben, oder auf Ihrem einzigen bereiten. Sonst wählen Sie unter **Wählen,
wo er läuft …** den DMW Connector und ein Berechtigungsprofil, dann **Verbinden**; **Läuft mit** nennt
den Agenten (Claude Code oder Codex) und das LLM, und **Wählen** wählt eines, solange keines
gewählt ist. Der Durchlauf läuft nun auf Ihrem PC: Ihr DMW Connector führt den Agenten für alle
in diesem Durchlauf aus.

Gehen Sie offline, ist der Durchlauf wieder nicht verbunden. Andere können ihn weiter lesen und
forken.

> [!NOTE/Wenn eine Fähigkeit unbekannt ist]
> DMW sagt vielleicht, dass niemand gesagt hat, ob dieses LLM etwas kann, etwa wie viel
> Text es auf einmal liest. Die Turns laufen trotzdem. Wenn Ihr Team es weiß, wählen Sie
> **… für dieses Projekt festhalten…** und halten es in einer Fähigkeitskorrektur fest;
> Kuratierende sehen sie wie jede Änderung im Review durch. Ein Durchlauf behält die Versionen, mit denen er
> begann; ein neuer Durchlauf nutzt die Angabe.

## Schritte und Ihr Review {#steps}

Die [Schritte](/help/glossary#step) eines Prozessschemas laufen der Reihe nach. Jedes Werkzeug,
das der Agent nutzt, erscheint als Zeile, und sein Ergebnis listet, was es erzeugt hat.

Lesen Sie bei jedem Personenschritt die Arbeit des Agenten, kommentieren Sie, wenn das Team
etwas wissen sollte, und bestätigen Sie. Sie müssen dem Prozessschema nie folgen: Schreiben Sie
frei, wählen Sie **Überspringen** für einen Schritt oder **Erneut ausführen ab …**.

Was Sie bestätigen, wird ein Änderungssatz, ein Vorschlag, der [im Review durchgesehen](/help/reviews) wird,
bevor er zählt.

## Mit dem Agenten arbeiten {#messages}

Das Nachrichtenfeld unten ist für den Agenten: Jede Nachricht ist eine Bitte an ihn. Tippen
Sie **@**, um ein Dokument, ein Artefakt, ein Werkzeug oder eine Ihrer Erinnerungen
einzufügen, und **/** für einen Skill oder Prompt. Personen wirken über die Personenschritte
des Prozessschemas mit, nicht im Chat.

In einem Durchlauf, der auf dem PC einer anderen Person läuft, wartet Ihre Nachricht, bis Sie
**Auf Ihrem PC ausführen** wählen; dann läuft sie auf Ihrem eigenen Agenten.

Unter jeder Antwort zeigt **Details** das LLM, seinen Verbrauch und die Kosten, soweit der
Anbieter sie meldet.

## Forken und übergeben {#fork}

- **Fork** kopiert einen Durchlauf bis zu einem gewählten Durchlauf-Eintrag, damit Sie allein
  weitermachen: mit anderen Schritten oder auf den neuesten Inhalts- und Prozessschema-Versionen.
  Nichts läuft von selbst erneut; Sie wählen, welche Schritte noch einmal laufen. Das
  Original bleibt, wie es ist.
- **Mehr → Übergeben …** gibt den Durchlauf an eine Kollegin oder einen Kollegen: Wählen Sie
  **Auf ihrem PC laufen lassen**, dann läuft der Agent dort, oder bieten Sie einen eigenen Fork
  an.

## Durchläufe wiederfinden {#find}

**Durchläufe** listet die Durchläufe des Projekts mit ihrem Zustand: *Verbunden*, *Nicht verbunden*,
*Wartet auf Sie*. **Wartet auf Sie** enthält die Schritte, die Sie beantworten können,
Reviews eingeschlossen. Durchläufe auf dem PC einer anderen Person stehen unter **Geteilt**, Ihre
Vorschläge, die noch auf andere warten, unter **Meine offenen Vorschläge**. Die Suche findet
Titel und Durchlauf-Einträge.

Jeder Durchlauf-Eintrag hat eine Nummer wie `#8`. **Referenz kopieren** gibt einen Link darauf, den Sie
in einen anderen Durchlauf einfügen können.
