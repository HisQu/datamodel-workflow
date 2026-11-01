# Extrahierte Daten und Veröffentlichungen

Extraktions-Workflows machen aus Dokumenten Daten, die zum Datenmodell passen. Ein Dokument
zeigt auf seinem Text, was hinzukam: Annotationen als markierte Stellen und neben jedem
Abschnitt die darauf angenommenen Aussagen. Ein Begriff im **Datenmodell** zeigt seine
Verwendung **In den Daten**, jedes Ergebnis mit seinem Zustand.

## Extrahierte Daten annehmen {#accept}

Bestätigte Ergebnisse warten als Vorschläge. Sie anzunehmen ist ein Schritt in einem Durchlauf,
wie ein Review: Er wartet unter **Wartet auf Sie** auf eine Kuratorin oder einen Kurator.

**Prüfung öffnen** öffnet ihn, wo immer das Ergebnis erscheint. Jede Aussage zeigt die genaue
Textstelle, auf der sie beruht. Im Schritt wählt eine Kuratorin oder ein Kurator **In die
Wissensdaten übernehmen** oder **Ablehnen**, mit Begründung.

## Provenienz {#provenance}

Die **Herkunft** eines Ergebnisses sagt, woher es stammt: der Schritt und seine Version, der
Durchlauf-Eintrag, das LLM und wer es geprüft und entschieden hat. DMW hält das fest, wenn es geschieht; der
Agent schreibt es nie.

## Veröffentlichen und exportieren {#export}

**Veröffentlichen…** auf der Seite Datenmodell friert angenommene Ergebnisse in drei Schritten
ein:

1. **Was:** die angenommenen Ergebnisse und die Inhaltsversion, gegen deren Datenmodell
   geprüft wird.
2. **Wo:** ob sie auch in ResearchSpace veröffentlicht werden, wo das Projekt es erlaubt.
3. **Metadaten:** ein Titel, eine Lizenz (eine SPDX-Kennung wie CC-BY-4.0) und eine
   Beschreibung. Die erste Veröffentlichung beginnt die Reihe; spätere übernehmen sie von der
   letzten.

Prüfen Sie die Auswahl und Metadaten vor dem Erstellen der Veröffentlichung. In ResearchSpace
erscheint sie in den Graphen und Seiten des Projekts, mit Suche.

DMW prüft die Veröffentlichung und friert sie ein. Jede Veröffentlichung lässt sich mit der
Provenienz jeder Aussage herunterladen, als N-Quads oder TriG, jedes Mal byte-gleich. Wo
ResearchSpace eingerichtet ist, öffnet **In ResearchSpace öffnen** die veröffentlichten Daten
dort in einem neuen Tab.
