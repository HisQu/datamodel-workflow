# Reviews

Änderungen an den Korpora, an Prozesschemata oder an Datenmodellen die aus einem Schritt in einem
Durchlauf ergeben werden nicht direkt im Projekt übernommen sondern im Durchlauf gesammelt.
Am Ende eines Durchlaufes der Änderungen am Projekt vornehmen möchte wird ein Review durchgeführt,
welches dann die Änderungen genehmigt oder ablehnt.
Das Review erscheint wie ein ganz normaler Arbeitsschritt im **Durchläufe** Menü. 

Durchgeführte Änderungen erzeugen eine neue Version der Korpora, beziehungsweise der Datenmodelle,
anstatt die alte Version zu überschreiben.

## Ein Review lesen {#read}

Die **Zusammenfassung** enthält die wichtigsten Details.

- **Die Gliederung** listet die zu prüfenden Einheiten: das Gespräch, dann jedes geänderte
  Element oder jeden Begriff. Filtern Sie nach **Braucht mich**, **Offen** oder **Mögliche Dubletten**.
- **Die Mitte** zeigt die gewählte Einheit: was sich ändert, Feld für Feld, vorher und
  nachher.
- **Der Kontext** sagt, wer entscheidet, und enthält die Diskussion.

## Prüfungen und Konflikte {#checks}

Das DMW prüft alle Änderungen die sich innerhalb eines Durchlaufes sofort. Sollte das Ergebnis
eines Schrittes zu offensichlichen Konflikten führen werden Sie also sofort informiert.

**Konflikte mit früheren Entscheidungen** listet, worauf andere Elemente sich verlassen und
was diese Änderung berührt: *Konflikt* (Review nötig), *Prüfen* (ansehen) oder *Info* (nichts
zu tun). Eine fehlgeschlagene Prüfung hält Sie nicht auf. Sie sagt, was vor dem Übernehmen zu
besprechen ist.

## Mögliche Dubletten {#duplicates}

Fügt ein Änderungssatz einen Begriff hinzu, der einem vorhandenen ähnelt, markiert DMW ihn als
mögliche Dublette, vergleicht beide Feld für Feld und schlägt eine Wahl vor:

1. **Neuen behalten:** Es sind verschiedene Dinge.
2. **Zusammenführen mit** dem vorhandenen Begriff: Der Änderungssatz nutzt überall diesen. Wählen Sie
   für jedes Feld, in dem sie sich unterscheiden, **Hinzufügen**, **Ersetzen** oder **Überspringen**.
3. **Neuen verwerfen:** Der neue Begriff wird nicht gebraucht.
4. **Keine Dublette…** hält fest, dass der Treffer falsch war.

**Anwenden** macht die Änderung als neue Version des Änderungssatzes; der ursprüngliche Vorschlag
bleibt lesbar

## Entscheiden {#decide}

Markieren Sie jede Einheit mit **OK** oder **Braucht eine Änderung**, oder kommentieren Sie. **Nächste
offene** springt zur nächsten offenen Einheit. Dann:

- **Freigeben**, dann **Diese Version übernehmen**. Sind noch Befunde offen, begründen Sie, warum
  Sie trotzdem übernehmen. Sie können eine Änderungszeile und eine Versionsangabe hinzufügen.
  Der übernommene Änderungssatz wird eine feste Version.
- **Änderungen erbitten**, mit einer Notiz: Wer vorgeschlagen hat, kann erneut einreichen.
- **Verwerfen**, wenn er nicht gebraucht wird.

Der DMW speichert für allen Änderungen, von wem sie wann und warum übernommen wurden.

## Wer übernehmen darf {#who}

**Kuratorinnen und Kuratoren** geben Änderungen der Arten frei, die sie kuratieren, und
übernehmen sie. Die Regeln des Projekts sagen, ob jemand die eigene Änderung übernehmen darf;
siehe [Projekteinstellungen](/help/project-settings#rules).
