# Dokumente importieren

Öffnen Sie einen neuen Tab mithilfe von **+** in der Menüleiste > **Dokumente** >
**Importieren** links, oberhalb der Dokumentliste.

Dies öffnet einen neuen Import-Durchlauf:

1. Wählen Sie **Lokal** oder **Cloud**, fügen Sie ein Dokument oder einen Ordner hinzu
   und wählen Sie aus, in welches Korpus sie hinzugefügt werden sollen.
2. Wählen Sie **Hochladen und Import ausführen** beziehungsweise
   **Verbinden und Import ausführen**, um den Import-Durchlauf zu starten.
3. Werkzeugschritt: Der DMW versucht, die Dokumente zu konvertieren.
4. Sehen Sie das Ergebnis des Konverters durch.

Nach Abschluss des Durchlaufes kann eine Kuratorin oder ein Kurator des Korpus die
Übernahme der Dokumente in das Korpus freigeben.

Wie Dokumente in Segmente geteilt werden, folgt den **Segmentierungsregeln** des Projekts,
die das Prozessschema liest. Passen Sie sie über einen Änderungssatz an Ihre Dokumente an.

Ist **Starten** grau, steht der Grund daneben: Dateien wählen, eine Adresse angeben, das
Korpus benennen, oder das Projekt hat noch kein Import-Prozessschema. Kurz nach dem Start
des Servers installiert er womöglich noch die DMW-Bibliothek, die „Textdokumente einlesen“
mitbringt: Das Formular sagt das und geht von selbst weiter, sobald sie installiert ist.

> [!NOTE/Den Import ändern]
> **Werkzeug öffnen** zeigt, wie das Werkzeug arbeitet. Ändern Sie es wie jedes andere
> Element: Die Änderung wird in einem Durchlauf im Review durchgesehen, bevor sie zählt.

## Von Ihrem PC {#local}

Ziehen Sie eine Datei oder einen Ordner auf die Ablagefläche, oder klicken Sie darauf, um
Dateien oder einen Ordner zu wählen. Wählen Sie dann das Korpus oder benennen Sie ein neues.

- **Eine JSON-Lines-Datei** (`.jsonl`) wird unverändert von einem Import-Durchlauf importiert.
  Jede Zeile ist ein Dokument: `{"key": "…", "text": "…", "metadata": {…}}`. Die Schlüssel
  müssen eindeutig sein.
- Andere Dokumente oder Ordner werden mithilfe eines Import-Durchlaufes an den DMW angepasst.

In beiden Fällen prüft eine Kuratorin oder ein Kurator des Korpus das Ergebnis, bevor es
zählt. Ein Korpus nimmt eine Art: War sein erster Upload Dokumente, nimmt es keine
JSON-Lines-Datei, und umgekehrt.

## Aus einem Git-Repository {#cloud}

Geben Sie die `https://`-Adresse des Repositorys an, das Korpus und ob neue
Commits **automatisch** oder **auf Anforderung** importiert werden. Unter **Erweitert** stehen
der Branch (`main`) und wie oft DMW nach neuen Commits sieht.

DMW hält eine eigene Kopie des Repositorys und liest nur aus dem Original. Jeder neue Commit
führt das Import-Prozessschema in einem Durchlauf aus und wird im Review durchgesehen, wie bei einem Upload. Die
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
- Wenn Dateien, die bereits im Korpus enthalten sind, erneut hochgeladen werden, werden die
  Dateien im Korpus nach Freigabe durch einen Kurator oder eine Kuratorin durch die erneut
  hochgeladene Version ersetzt.

> [!NOTE/Private Repositorys]
> Ein privates GitHub-Repository liest DMW über Ihre eigene GitHub-Verbindung: siehe
> [GitHub verbinden](/help/github#private-repository). Private Repositorys anderer Anbieter
> kann DMW noch nicht abrufen; importieren Sie deren Dateien von Ihrem PC.
