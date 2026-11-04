# Durchläufe

Ein **Durchlauf** ist ein Arbeitsablauf, der Schritt-für-Schritt abgearbeitet wird.
Hierfür wird zunächst ein [Prozessschema](/help/glossary#workflow) ausgewählt, der die einzelnen Arbeitsschritte festlegt.
Nach dem Start des Durchlaufes die Arbeitsschritte können bei Bedarf jederzeit
(abweichend vom verwendeten Prozessschema) verwändert werden.

Einzelne Durchläufe werden im **Durchläufe** Menü als Chats gezeigt, die jeweils ihren
Status anzeigen.

## Einen neuen Durchlauf starten {#start}

Möglichkeiten einen Durchlauf zu starten:
- In einem Dokument: **Durchlauf mit diesem Dokument starten**
- Im Prozessschema Menü: Durchlauf starten, der ausgewählten Prozessschema nutzt (**Dieses Prozessschema ausführen…**)
- Im Durchlauf Menü: (**Neuer Durchlauf**)

Wählen Sie dann ein Prozessschema aus, dass zu ihrer Aufgabe passt.

Sie haben auch die Option mit **Kein Prozessschema** ein freies Gespräch mit einem
Agenten zu starten. Sie können diesem Durchlauf später noch ausführbare Schritte hinzufügen.

Wählen Sie starten, um den Durchlauf zu beginnen.

## Durchlaufoptionen {#options}

- "Läuft auf: <pc-name>": Legt fest, auf welchem PC der Agent ausgeführt wird
- "Graph des Durchlaufs": Öffnet Durchlauf in der Graphansicht
- "Forken": Erstellt Kopie des Durchlaufes ab diesem Schritt. Sie hosten hosten die Kopie des Durchlaufes
  ab diesem Schritt.
- "Als Prozessschema speichern": Erstellt ein neues Prozessschema basierend auf diesem Durchlauf.
- "Übergeben...": Bietet anderen Nutzenden an die Host Position für den Durchlauf zu übernehmen
  oder einen Fork ab diesem Schritt zu hosten.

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

## Schritte in einem Durchlauf{#steps}

Mit der Auswahl des Prozessschemas vor dem Start eines Durchlaufes, wird eine erste Aufstellung
der Arbeitsschritte erhoben, die abgearbeitet werden müssen um das Ziel des Durchlaufes zu erreichen.

Wenn während dem Durchlauf der Bedarf auftritt, können die Schritte jederzeit flexibel angepasst
werden.

Die Änderungen am Datenmodell, am Datenkorpus oder an Prozesschemata die Sie während eines Durchlaufes
erarbeiten werden vom DMW gespeichert und in einem Reviewschritt von den Kuratorinnen und
Kuratoren [geprüft](/help/reviews), bevor sie übernommen werden.

## Mit dem Agenten arbeiten {#messages}

Sie können mithilfe des Nachrichtenfeldes unten in der Durchlaufansicht jederzeit mit dem Agenten
kommunizieren. Tippen Sie **@**, um ein Dokument, ein Artefakt, ein Werkzeug oder eine Ihrer Erinnerungen
einzufügen, und **/** für einen Skill oder Prompt oder nutzen Sie **Einfügen**. 
Unter jeder Antwort zeigt **Details** das LLM, seinen Verbrauch und die Kosten, soweit der
Anbieter sie meldet.

## Konflikte {#conflicts}

Änderungen im Änderungssatz eines Durchlaufes können zu Konflikten im bestehenden Datenmodell führen.
Mögliche Konflikte sind zum Beispiel Dopplungen von Klassenbezeichnungen
oder das Einführen von das Löschen von [Elementen](/help/glossary#element), auf dass sich andere Elemente beziehen.

Der DMW prüft automatisch nach jedem Arbeitsschritt, ob Konflikte auftreten und gibt sie
als Antwort zurück. Wie mit den Konflikten umgegangen wird, wird dann innerhalb des Durchlaufes
entschieden.

## Abzweigen und übergeben {#fork}

- **Abzweigen** kopiert einen Durchlauf bis zu einem gewählten Eintrag, damit Sie allein
  weitermachen: mit anderen Schritten oder auf den neuesten Inhalts- und Prozessschema-Versionen.
  Nichts läuft von selbst erneut; Sie wählen, welche Schritte noch einmal laufen. Das
  Original bleibt, wie es ist.
- **Übergeben …** gibt den Durchlauf an eine Kollegin oder einen Kollegen: Übergeben Sie
  die Host-Rolle, dann läuft der Agent auf deren PC, oder bieten Sie eine eigene Abzweigung
  an.
