# Extrahierte Daten und Veröffentlichungen

Extraktions-Workflows machen aus Dokumenten Daten, die zum Datenmodell passen. **Datenmodell →
Instanzen** listet die Ergebnisse nach Zustand.

## Extrahierte Daten annehmen {#accept}

Bestätigte Ergebnisse warten als Vorschläge. Sie anzunehmen ist ein Schritt in einem Thread,
wie ein Review: Er wartet unter **Wartet auf Sie** auf eine Kuratorin oder einen Kurator.

Öffnen Sie ein Ergebnis. Jede Aussage zeigt die genaue Textstelle, auf der sie beruht. Eine
Kuratorin oder ein Kurator wählt **In die Wissensdaten übernehmen** oder **Ablehnen**.

## Provenienz {#provenance}

Wählen Sie eine Aussage, um zu sehen, woher sie stammt: das Quellsegment, der Schritt und seine
Version, der Thread-Eintrag und wer sie geprüft hat. DMW hält das fest, wenn es geschieht; der
Agent schreibt es nie.

## Veröffentlichen und exportieren {#export}

**Veröffentlichen…** auf der Seite Datenmodell friert angenommene Ergebnisse in drei Schritten
ein:

1. **Was:** die angenommenen Ergebnisse und die Version des Datenmodells, gegen die geprüft
   wird.
2. **Wo:** ob sie auch in ResearchSpace veröffentlicht werden, wo das Projekt es erlaubt.
3. **Metadaten:** ein Titel, eine Lizenz (eine SPDX-Kennung wie CC-BY-4.0) und eine
   Beschreibung. Die erste Veröffentlichung beginnt die Reihe; spätere übernehmen sie von der
   letzten.

DMW prüft die Veröffentlichung und friert sie ein. Jede Veröffentlichung lässt sich mit der
Provenienz jeder Aussage herunterladen, als N-Quads oder TriG, jedes Mal byte-gleich. Wo
ResearchSpace eingerichtet ist, öffnet **In ResearchSpace öffnen** die veröffentlichten Daten
dort in einem neuen Tab.
