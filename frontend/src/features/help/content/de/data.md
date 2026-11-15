# Extrahierte Informationen und Datenveröffentlichungen

Extraktions-Prozessschemata machen aus Dokumenten Informationen, die zum Datenmodell passen. Ein Dokument
zeigt auf seinem Text, was hinzukam: Annotationen als markierte Stellen und neben jedem
Abschnitt die darauf angenommenen Aussagen. Ein Begriff im **Datenmodell** zeigt seine
Verwendung **In den Daten**, jedes Ergebnis mit seinem Zustand.

## Extrahierte Informationen annehmen {#accept}

Änderungen am Datenmodell, am Datenkorpus oder an Prozessschemata, die in einem Durchlauf
erarbeitet werden, werden erst ins Projekt übernommen, nachdem eine Kuratorin oder ein Kurator
diese Änderung bestätigt hat.

Bestätigte Ergebnisse warten als Vorschläge. Sie anzunehmen ist ein Schritt in einem Durchlauf,
wie ein Review: Er wartet unter **Wartet auf Sie** auf eine Kuratorin oder einen Kurator.

**Review öffnen** öffnet ihn, wo immer das Ergebnis erscheint. Jede Aussage zeigt die genaue
Textstelle, auf der sie beruht. Im Schritt wählt eine Kuratorin oder ein Kurator **In die Wissensdaten aufnehmen** oder **Ablehnen**, mit Begründung.

## Herkunft {#provenance}

Die **Herkunft** eines Ergebnisses sagt, woher es stammt: der Schritt und seine Version, der
Durchlauf-Eintrag, das LLM und wer es im Review durchgesehen und darüber entschieden hat.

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
