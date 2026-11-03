# Dokumente importieren

Öffnen Sie ein neues Fenster mithilfe **+** in der Menüleiste > **Dokumente** >
**Importieren** links, oberhalb der Dokumentliste 

Dies öffnet einen neuen Import-Durchlauf:
1. Wählen Sie **Lokal** oder **Cloud**, fügen Sie ein Dokumente oder einen Ordner hinzu 
  und wählen Sie aus in welches Korpus sie hinzugefügt werden sollen.
2. Wählen Sie **Hochladen und Import ausführen**, beziehungsweise
  **Verbinden und Import ausführen**, um den Import-Durchlauf zu starten.
3. Werkzeugschritt: Der DMW versucht die Dokumente zu konvertieren. 
4. Überprüfen Sie das Ergebnis des Converters.

Nach Abschluss des Durchlaufes kann eine Kuratorin oder ein Kurator des Projektes die
Übernahme der Dokumente in den Korpus genehmigen.

Wie Dokumente in Segmente geteilt werden, folgt den **Segmentierungsregeln** des Projekts,
die der Workflow liest. Passen Sie sie über einen Änderungssatz an Ihre Dokumente an.

Ist **Starten** grau, steht der Grund daneben: Dateien wählen, eine Adresse angeben, das
Korpus benennen, oder das Projekt hat noch keinen Import-Workflow.

> [!NOTE/Den Import ändern]
> **Werkzeug öffnen** zeigt, wie das Werkzeug arbeitet. Ändern Sie es wie jedes andere
> Element: Die Änderung wird in einem Durchlauf geprüft, bevor sie zählt.

## Von Ihrem PC {#local}

Ziehen Sie eine Datei oder einen Ordner auf die Ablagefläche, oder klicken Sie darauf, um
Dateien oder einen Ordner zu wählen. Wählen Sie dann das Korpus oder benennen Sie ein neues.

- **Eine JSON-Lines-Datei** (`.jsonl`) wird sofort importiert, als neue Version des Korpus.
  Jede Zeile ist ein Dokument: `{"key": "…", "text": "…", "metadata": {…}}`. Die Schlüssel
  müssen eindeutig sein.
- Andere Dokumente oder Ordner werden mithilfe eines Import-Durchlaufes an den DMW angepasst.

## Aus einem Git-Repository {#cloud}

Geben Sie die `https://`-Adresse des Repositorys an, das Korpus und ob neue
Commits **automatisch** oder **auf Anforderung** importiert werden. Unter **Erweitert** stehen
der Branch (`main`) und wie oft DMW nach neuen Commits sieht.

DMW hält eine eigene Kopie des Repositorys und liest nur aus dem Original. Jeder neue Commit
führt den Import-Workflow in einem Durchlauf aus und wird geprüft, wie bei einem Upload. Die
verbundenen Quellen stehen auf der Seite Dokumente, mit **Jetzt aktualisieren**.

### Welche Dokumente {#folder}

- **Formate:** TXT, Markdown, HTML, DOCX und PDF. Andere Dateien werden übersprungen und in
  den Befunden genannt, die Sie im Durchlauf prüfen.
- **Unterordner** sind in Ordnung. Dateien werden in der Reihenfolge ihrer Pfade gelesen.
- **Ein Dokument je Datei**, wenn nichts anderes gilt. Die Segmentierungsregeln des Projekts
  können eine Datei stattdessen in mehrere Dokumente teilen, an Überschriften, Seiten oder
  einem Muster.
- **Überschriften bilden Abschnitte.** Ein Dokument wird an Markdown-Überschriften (`#`,
  `##`, `###`) geteilt, dann in Absätze. Überschriften in HTML und DOCX zählen wie
  Markdown-Überschriften; eine Datei ohne Überschriften wird direkt in Absätze geteilt.
- **Der Pfad ist der Schlüssel des Dokuments**, etwa `letters/1520-03.txt`. Der Name des
  Ordners selbst gehört nicht dazu. Laden Sie denselben Ordner erneut hoch, werden geänderte
  Dateien zu neuen Versionen; eine umbenannte Datei wird ein neues Dokument.
- **Namen** dürfen Leerzeichen und Umlaute enthalten, aber nicht `\`, `:` oder Steuerzeichen.
- Wenn Dateien, die bereits im Korpus enthalten sind erneut hochgeladen werden, werden die
  Dateien im Korpus nach Genehmigung durch einen Kurator oder eine Kuratorin durch die erneut
  hochgeladene Version ersetzt.


> [!NOTE/Private Repositorys]
> Ein privates GitHub-Repository liest DMW über Ihre eigene GitHub-Verbindung: siehe
> [GitHub verbinden](/help/github#private-repository). Private Repositorys anderer Anbieter
> kann DMW noch nicht abrufen; importieren Sie deren Dateien von Ihrem PC.
