# Reviews

Änderungen an den Korpora, an Prozessschemata oder an Datenmodellen, die sich aus einem Schritt in einem
Durchlauf ergeben, werden nicht direkt im Projekt übernommen, sondern im Durchlauf gesammelt.
Am Ende eines Durchlaufes, der Änderungen am Projekt vornehmen möchte, wird ein Review durchgeführt,
welches dann die Änderungen freigibt oder ablehnt.
Das Review erscheint wie ein ganz normaler Arbeitsschritt im **Durchläufe** Menü.

Durchgeführte Änderungen erzeugen eine neue Version der Korpora, beziehungsweise der Datenmodelle,
anstatt die alte Version zu überschreiben.

## Ein Review lesen {#read}

Die **Zusammenfassung** enthält die wichtigsten Details.

- **Die Gliederung** listet die Review-Abschnitte: die Review-Übersicht, dann jedes geänderte
  Element oder jeden Begriff. Filtern Sie nach **Braucht mich**, **Offen**, **Unsicher** oder **Mögliche Dubletten**.
  **Unsicher** listet die Änderungen, die nicht gemeinsam mit anderen als gesichtet markiert werden: jede wird einzeln markiert.
- **Die Mitte** zeigt den gewählten Abschnitt: was sich ändert, Feld für Feld, vorher und
  nachher.
- **Der Kontext** sagt, wer entscheidet, und enthält die Diskussion.

## Prüfungen und Konflikte {#checks}

Das DMW prüft alle Änderungen, die sich innerhalb eines Durchlaufes ergeben, sofort. Sollte das Ergebnis
eines Schrittes zu offensichtlichen Konflikten führen, werden Sie also sofort informiert.

**Konflikte mit früheren Entscheidungen** listet, worauf andere Elemente sich verlassen und
was diese Änderung berührt: *Konflikt* (es stützt sich auf etwas, das fehlt oder ihm jetzt
widerspricht), *Bitte ansehen* (etwas, worauf es sich stützt, hat seine Bedeutung geändert) oder
*Info* (nichts zu tun).

Was ein Befund für das Übernehmen bedeutet:

- **Verhindert das Übernehmen:** ein Datenmodell, das sich widerspricht, eine Shapes-Verletzung,
  die diese Änderung mitbringt (die die Version davor nicht hatte), und Testdaten, die vorher
  galten und jetzt scheitern. Keine Bestätigung übernimmt sie: Senden Sie die Änderung zurück,
  damit sie überarbeitet wird.
- **Braucht eine Bestätigung:** andere fehlgeschlagene Prüfungen (etwa Verletzungen, die es schon
  vorher gab), Prüfungen, die nicht laufen konnten oder noch nicht gelaufen sind, eine
  Konfliktprüfung, die noch nicht gelaufen ist, offene Konflikte, eine geänderte Kompetenzfrage,
  die keine Prüfung testet, und offene mögliche Dubletten. Wer übernimmt, bestätigt, sie gesehen
  zu haben, und begründet, warum das Übernehmen richtig ist; DMW hält das fest.
- **Info:** nichts zu tun.

## Mögliche Dubletten {#duplicates}

Fügt ein Änderungssatz einen Begriff hinzu, der einem vorhandenen ähnelt, markiert DMW ihn als
mögliche Dublette, vergleicht beide Feld für Feld und schlägt eine Wahl vor:

1. **Neuen behalten:** Es sind verschiedene Dinge.
2. **Zusammenführen mit** dem vorhandenen Begriff: Der Änderungssatz nutzt überall diesen. Wählen Sie
   für jedes Feld, in dem sie sich unterscheiden, **Hinzufügen**, **Ersetzen** oder **Überspringen**.
3. **Neuen verwerfen:** Der neue Begriff wird nicht gebraucht.
4. **Keine Dublette …** hält fest, dass der Treffer falsch war.

**Anwenden** macht die Änderung als neue Version des Änderungssatzes; der ursprüngliche Vorschlag
bleibt lesbar.

## Entscheiden {#decide}

Markieren Sie jeden Abschnitt als **Gesichtet** oder **Braucht eine Änderung**, oder kommentieren
Sie. **Nächster offener** springt zum nächsten offenen Abschnitt. Dann:

- **Änderungssatz freigeben**, dann **Änderungssatz übernehmen**. Jedes geänderte Element braucht
  die Freigabe einer seiner Kuratorinnen oder Kuratoren. Brauchen Befunde noch eine Bestätigung,
  begründen Sie, warum Sie trotzdem übernehmen. Sie können eine Änderungszeile und eine
  Versionsangabe hinzufügen. Der übernommene Änderungssatz wird eine feste Version.
- **Zurücksenden**, mit einer Notiz: Wer vorgeschlagen hat, kann erneut einreichen.
- **Verwerfen**, wenn er nicht gebraucht wird.

Der DMW speichert für alle Änderungen, von wem sie wann und warum übernommen wurden.

## Wer übernehmen darf {#who}

**Kuratorinnen und Kuratoren** geben Änderungen der Arten frei, die sie kuratieren, und
übernehmen sie. Die Regeln des Projekts sagen, ob jemand die eigene Änderung übernehmen darf;
siehe [Projekteinstellungen](/help/project-settings#rules).
