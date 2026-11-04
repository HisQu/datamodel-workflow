# Durchläufe

Ein **Durchlauf** ist ein Arbeitsablauf, der Schritt für Schritt abgearbeitet wird.
Hierfür wird zunächst ein [Prozessschema](/help/glossary#workflow) ausgewählt, das die einzelnen Arbeitsschritte festlegt.
Nach dem Start des Durchlaufes können die Arbeitsschritte bei Bedarf jederzeit
(abweichend vom verwendeten Prozessschema) verändert werden.

Einzelne Durchläufe werden im Menü **Durchläufe** als Chats gezeigt, die jeweils ihren
Status anzeigen.

## Einen neuen Durchlauf starten {#start}

Möglichkeiten, einen Durchlauf zu starten:
- In einem Dokument: **Durchlauf mit diesem Dokument starten**
- Im Menü **Prozessschemata**: einen Durchlauf starten, der das ausgewählte Prozessschema nutzt (**Durchlauf starten…**)
- Im Menü **Durchläufe**: **Neuer Durchlauf**

Wählen Sie dann ein Prozessschema aus, das zu Ihrer Aufgabe passt.

Sie haben auch die Option, mit **Kein Prozessschema** ohne Prozessschema mit einem
Agenten zu arbeiten. Sie können diesem Durchlauf später noch ausführbare Schritte hinzufügen.

Wählen Sie **Starten**, um den Durchlauf zu beginnen.

DMWs eigenes Projekt kann vorerst nur gelesen werden, dort startet also nichts: Beginnen Sie
Ihre Arbeit in einem Ihrer Projekte.

**Starten** legt den Durchlauf an. LLM-Aufrufe können Kosten verursachen, wenn ein Agent läuft.

Die Inhaltsversion bestimmt die Prozessschemata, Prompts und das Datenmodell des Durchlaufs.
Standardmäßig ist die neueste gewählt.

## Durchlaufoptionen {#options}

- **Läuft auf: ‹PC›**: Legt fest, auf welchem PC der Agent ausgeführt wird.
- **Graph des Durchlaufs**: Öffnet den Durchlauf in der Graphansicht.
- **Forken**: Erstellt eine Kopie des Durchlaufes bis zu diesem Schritt. Die Kopie des Durchlaufes
  läuft auf Ihrem PC.
- **Prozessschema aus diesem Durchlauf erstellen**: Erstellt ein neues Prozessschema basierend auf diesem Durchlauf.
- **Übergeben …**: Bietet anderen Nutzenden an, den Durchlauf auf ihrem PC laufen zu lassen
  oder einen Fork ab diesem Schritt auf ihrem PC auszuführen.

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

## Schritte in einem Durchlauf {#steps}

Mit der Auswahl des Prozessschemas vor dem Start eines Durchlaufes wird eine erste Aufstellung
der Arbeitsschritte erhoben, die abgearbeitet werden müssen, um das Ziel des Durchlaufes zu erreichen.

Wenn während des Durchlaufes der Bedarf auftritt, können die Schritte jederzeit flexibel angepasst
werden.

Die Änderungen am Datenmodell, am Datenkorpus oder an Prozessschemata, die Sie während eines Durchlaufes
erarbeiten, werden vom DMW gespeichert und in einem Reviewschritt von den Kuratorinnen und
Kuratoren [durchgesehen](/help/reviews), bevor sie übernommen werden.

## Mit dem Agenten arbeiten {#messages}

Sie können mithilfe des Nachrichtenfeldes unten in der Durchlaufansicht jederzeit mit dem Agenten
kommunizieren. Tippen Sie **@**, um ein Dokument, ein Artefakt, ein Werkzeug oder eine Ihrer Erinnerungen
einzufügen, und **/** für einen Skill oder Prompt, oder nutzen Sie **Einfügen…**.

In einem Durchlauf, der auf dem PC einer anderen Person läuft, wartet Ihre Nachricht, bis Sie
**Auf Ihrem PC ausführen** wählen; dann läuft sie auf Ihrem eigenen Agenten.

Unter jeder Antwort zeigt **Details** das LLM, seinen Verbrauch und die Kosten, soweit der
Anbieter sie meldet.

## Konflikte {#conflicts}

Änderungen im Änderungssatz eines Durchlaufes können zu Konflikten im bestehenden Datenmodell führen.
Mögliche Konflikte sind zum Beispiel Dopplungen von Klassenbezeichnungen
oder das Löschen von [Elementen](/help/glossary#item), auf die sich andere Elemente beziehen.

Der DMW prüft automatisch nach jedem Arbeitsschritt, ob Konflikte auftreten, und gibt sie
als Antwort zurück. Wie mit den Konflikten umgegangen wird, wird dann innerhalb des Durchlaufes
entschieden.

## Forken und übergeben {#fork}

- **Fork** kopiert einen Durchlauf bis zu einem gewählten Durchlauf-Eintrag, damit Sie allein
  weitermachen: mit anderen Schritten oder auf den neuesten Inhalts- und Prozessschema-Versionen.
  Nichts läuft von selbst erneut; Sie wählen, welche Schritte noch einmal laufen. Das
  Original bleibt, wie es ist.
- **Übergeben …** gibt den Durchlauf an eine Kollegin oder einen Kollegen: Wählen Sie
  **Auf ihrem PC laufen lassen**, dann läuft der Agent dort, oder bieten Sie einen eigenen Fork
  an.
