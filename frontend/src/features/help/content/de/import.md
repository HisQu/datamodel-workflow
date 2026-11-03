# Dokumente importieren

Dokumente kommen über ein Import-Prozessschema herein, wie jede andere Arbeit in DMW: Es wird
in einem Durchlauf ausgeführt, und eine Kuratorin oder ein Kurator sieht das Ergebnis im Review durch, bevor es die neue
Version des Korpus wird.

## Wie ein Import läuft {#how}

**Importieren** über der Dokumentliste öffnet den Import neben der Seite. Er nennt das
Import-Prozessschema, das ausgeführt wird, und sein Werkzeug. Ein neues Projekt hat von Anfang an eines:
„Ingest text documents“ aus der DMW-Bibliothek, mit dem Werkzeug `convert_text_documents`.

1. Wählen Sie **Lokal** oder **Cloud**, das Korpus und was importiert werden soll.
2. Wählen Sie **Starten**. Die Ansicht wird zum Durchlauf des Imports.
3. Lesen Sie im Durchlauf, was der Konverter gefunden hat.
4. Eine Kuratorin oder ein Kurator des Korpus übernimmt das Ergebnis als neue Version des
   Korpus.

Wie Dokumente in Segmente geteilt werden, folgt den **Segmentierungsregeln** des Projekts,
die das Prozessschema liest. Passen Sie sie über einen Änderungssatz an Ihre Dokumente an.

Ist **Starten** grau, steht der Grund daneben: Dateien wählen, eine Adresse angeben, das
Korpus benennen, oder das Projekt hat noch kein Import-Prozessschema.

> [!NOTE/Den Import ändern]
> **Werkzeug öffnen** zeigt, wie das Werkzeug arbeitet. Ändern Sie es wie jedes andere
> Element: Die Änderung wird in einem Durchlauf im Review durchgesehen, bevor sie zählt.

## Von Ihrem PC {#local}

Ziehen Sie eine Datei oder einen Ordner auf die Ablagefläche, oder klicken Sie darauf, um
Dateien oder einen Ordner zu wählen. Wählen Sie dann das Korpus oder benennen Sie ein neues.

- **Eine JSON-Lines-Datei** (`.jsonl`) wird sofort importiert, als neue Version des Korpus.
  Jede Zeile ist ein Dokument: `{"key": "…", "text": "…", "metadata": {…}}`. Die Schlüssel
  müssen eindeutig sein.
- **Textdokumente** werden hochgeladen, und das Import-Prozessschema wandelt sie in einem Durchlauf
  um.

### Wie der Ordner aussehen muss {#folder}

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

Jeder Upload ersetzt, was DMW aus den Uploads dieses Korpus hält, durch den Ordner, wie er
jetzt ist. Dokumente, die schon im Korpus sind, bleiben, bis eine Kuratorin oder ein Kurator
sie entfernt.

## Aus einem Git-Repository {#cloud}

Geben Sie die `https://`-Adresse des Repositorys an, das Korpus und ob neue
Commits **automatisch** oder **auf Anforderung** importiert werden. Unter **Erweitert** stehen
der Branch (`main`) und wie oft DMW nach neuen Commits sieht.

DMW hält eine eigene Kopie des Repositorys und liest nur aus dem Original. Jeder neue Commit
führt das Import-Prozessschema in einem Durchlauf aus und wird im Review durchgesehen, wie bei einem Upload. Die
verbundenen Quellen stehen auf der Seite Dokumente, mit **Jetzt aktualisieren**.

> [!NOTE/Private Repositorys]
> Ein privates GitHub-Repository liest DMW über Ihre eigene GitHub-Verbindung: siehe
> [GitHub verbinden](/help/github#private-repository). Private Repositorys anderer Anbieter
> kann DMW noch nicht abrufen; importieren Sie deren Dateien von Ihrem PC.
