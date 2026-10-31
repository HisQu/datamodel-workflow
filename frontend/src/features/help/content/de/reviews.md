# Reviews

Nichts, was ein Agent oder eine Kollegin tut, ändert das Projekt direkt. Änderungen werden in
einem **Änderungssatz** gesammelt, und ein Review-Schritt in einem Durchlauf entscheidet darüber.
Erst das Übernehmen macht daraus eine neue Version.

## Warum alles ein Vorschlag ist {#proposals}

Änderungssätze kommen aus Durchläufen: die Annotationen des Agenten, ein neues Label, eine
Änderung am Datenmodell, ein neuer Workflow. Auch wer ein Element selbst bearbeitet, öffnet
einen kleinen Durchlauf, dessen letzter Schritt das Review ist. Was zusammengehört, etwa eine
neue Klasse und das Label, das auf sie zeigt, wird gemeinsam übernommen oder gar nicht.

## Wo Reviews warten {#inbox}

Reviews leben in Durchläufen. Unter **Durchläufe** enthält die Gruppe **Wartet auf Sie** die
Review-Schritte, die Sie beantworten können. Ein Durchlauf zeigt seine eigenen wartenden Reviews
oben. Ein älterer Link auf ein Review öffnet dessen Durchlauf beim Review-Schritt.

## Ein Review lesen {#read}

Oben sagt eine Zusammenfassung, was Aufmerksamkeit braucht. Darunter stehen drei Spalten:

- **Die Gliederung** listet die zu prüfenden Einheiten: das Gespräch, dann jedes geänderte
  Element oder jeden Begriff. Filtern Sie nach **Braucht mich**, **Offen** oder **Mögliche
  Dubletten**.
- **Die Mitte** zeigt die gewählte Einheit: was sich ändert, Feld für Feld, vorher und
  nachher.
- **Der Kontext** sagt, wer entscheidet, und enthält die Diskussion.

Um die Quelle neben dem Review zu sehen, öffnen Sie sie als
[zweite Seite](/help/projects#split-view).

## Prüfungen und Konflikte {#checks}

DMW prüft jeden Änderungssatz sofort: ob die Daten zu den Shapes passen, ob jede
Kompetenzfrage noch die erwarteten Antworten bekommt, ob sich das Datenmodell widerspricht
und ob eine Klasse keine Mitglieder haben kann.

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

**Anwenden** macht die Änderung als neue Version des Änderungssatzes; der ursprüngliche Vorschlag
bleibt lesbar. **Keine Dublette…** hält fest, dass der Treffer falsch war.

## Entscheiden {#decide}

Markieren Sie jede Einheit mit **OK** oder **Braucht eine Änderung**, oder kommentieren Sie. **Nächste
offene** springt zur nächsten offenen Einheit. Dann:

- **Freigeben**, dann **Diese Version übernehmen**. Sind noch Befunde offen, sagen Sie, warum
  Sie trotzdem übernehmen. Sie können eine Änderungszeile und eine Versionsangabe hinzufügen.
  Der übernommene Änderungssatz wird eine feste Version.
- **Änderungen erbitten**, mit einer Notiz: Wer vorgeschlagen hat, kann erneut einreichen.
- **Verwerfen**, wenn er nicht gebraucht wird.

Jede Entscheidung hält fest, wer entschieden hat, wann und warum.

## Wer übernehmen darf {#who}

**Kuratorinnen und Kuratoren** geben Änderungssätze der Arten frei, die sie kuratieren, und
übernehmen sie. Die Regeln des Projekts sagen, ob jemand die eigene Änderung übernehmen darf;
siehe [Projekteinstellungen](/help/project-settings#rules).
