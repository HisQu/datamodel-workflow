# Extrahierte Informationen und Datenveröffentlichungen

Extraktions-Prozessschemata machen aus Dokumenten Informationen, die zum Datenmodell passen. Ein Dokument
zeigt auf seinem Text, was hinzukam: Annotationen als markierte Stellen und neben jedem
Abschnitt die darauf angenommenen Aussagen. Ein Begriff im **Datenmodell** zeigt seine
Verwendung **In den Daten**, jedes Ergebnis mit seinem Zustand.

## Extrahierte Informationen annehmen {#accept}

Mit der Übernahme einer Änderung aktualisieren Sie das Datenmodell, den Korpus
oder das Prozessschema im Projekt. Extraktionsergebnisse bleiben Vorschläge,
bis eine Kuratorin oder ein Kurator sie annimmt. Den Schritt zur Annahme
finden Sie unter **Wartet auf Sie**.

Wählen Sie **Review öffnen**, um die Aussagen mit den markierten Textstellen zu
vergleichen. Wählen Sie im Schritt **In die Wissensdaten aufnehmen** oder
**Ablehnen** und begründen Sie Ihre Entscheidung.

## Herkunft {#provenance}

Unter **Herkunft** gelangen Sie vom Ergebnis zum Durchlauf. Haben sich die
Anweisungen zur Extraktion geändert, prüfen Sie **Prompt** und **Gelesene Versionen**.
Zwei Durchläufe desselben Prozessschemas können unterschiedliche Versionen der
Korpusbeschreibung verwenden. Öffnen Sie die angezeigte Version, um den damaligen
Wortlaut zu prüfen.

Vergleichen Sie **Angefordertes LLM** und **Gemeldetes LLM**. Hat der Connector
keinen Namen gemeldet, bleibt offen, welches LLM zum Einsatz kam.
Die Annahme gilt für das gesamte Ergebnis.
Prüfen Sie die markierte Textstelle, bevor Sie sich auf eine einzelne Aussage stützen.

## Veröffentlichen und herunterladen {#export}

**Neue Datenveröffentlichung …** auf der Seite Datenmodell startet den Durchlauf „Die Wissensdaten
veröffentlichen“. Seine Schritte kommen in dieser Reihenfolge:

1. **Was:** die Inhaltsversion, gegen deren Datenmodell die Datenveröffentlichung geprüft wird,
   und die angenommenen Ergebnisse. Angeboten werden nur die Inhaltsversionen, die das
   Datenmodell geändert haben, seine Ontologiemodule oder Shapes. Jedes Ergebnis zeigt sein Dokument, seinen
   Umfang, wer es erstellt und wer es angenommen hat.
2. **Beschreiben:** ein Titel, eine Lizenz (eine SPDX-Kennung wie CC-BY-4.0) und eine
   Beschreibung. Die erste Datenveröffentlichung beginnt die Reihe; spätere führen die Angaben der
   letzten fort.
3. **Wo:** ob sie auch in ResearchSpace veröffentlicht wird, wo das Projekt es erlaubt.
4. **Durchsicht:** eine zur Veröffentlichung berechtigte Person prüft die ganze Anfrage und
   bestätigt sie.

Eine Datenveröffentlichung enthält die Aussagen der gewählten Ergebnisse mit ihrer Provenienz,
die Module des Datenmodells in dieser Inhaltsversion und den Volltext jedes Dokuments, aus dem die
Ergebnisse stammen. Veröffentlichen Sie nur Texte, die veröffentlicht werden dürfen. In
ResearchSpace erscheint sie in den Graphen und Seiten des Projekts, mit Suche.

Veröffentlichen braucht „Datenveröffentlichungen erstellen und publizieren“ im Projekt. Wer
das nicht hat, erfährt es vor dem Start des Durchlaufs; die Zugriffsseite des Projekts zeigt, wer es
hat und wer es vergeben kann.

DMW prüft die Datenveröffentlichung und friert sie ein. Jede Datenveröffentlichung lässt sich mit der
Herkunft jeder Aussage herunterladen, als N-Quads oder TriG, jedes Mal byte-gleich. Wo
ResearchSpace eingerichtet ist, öffnet **In ResearchSpace öffnen** die veröffentlichten Daten
dort in einem neuen Tab.
