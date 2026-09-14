Generelle Aufgabe: siehe https://github.com/HisQu/datamodel-workflow/issues/169

Erstes Feedback nach [556afd8](https://github.com/HisQu/datamodel-workflow/commit/556afd8579a96589508590a9c5bba45de43092d0): 

```txt
Finde ich soweit erstmal sinnvoll. Ich habe dir hier ein bisschen Feedback dazu geschrieben:

- Was ist das erwähnte Kurz- und Langformat und was passiert, wenn ich syntaktisch falsches Kurzformat angebe? Existiert dafür ein eigener Sonderfall, falls nicht, wäre einer sinnvoll?
- Der Flow stimmt soweit und der MongoDB Access ist auch passend beschrieben. Letzerer ist auch in etwa der Punkt, an dem die geänderten Abfragestrukturen dann landen werden
- Du schreibst, dass der /metadata Endpoint dafür genutzt wird, um weitere Metadaten (hier wäre wünschenswert, zu sagen welche und wofür) zu retrieven. Das sind im Grunde einfach weitere Versionen des selben Typen (annotated|ontology) für die eingegebene ID. Woher kommt diser Typ aber, wenn der Nutzer lediglich die ID angibt?
- Folgefrage dazu: Was würde passieren, wenn wir folgendes haben

Ein Regest, welches sowohl Annotationen als auch Ontologien hat?
Beispiel: Regest `1/1` hat

    - 4 Annotation-Versionen (v0.1, 0.2, 0.3, 0.4)
    - 3 Ontologie-Versionen (v0.1, 0.2, 0.3)
    - 3 dieser Annotationen sind mit den drei Ontologien verknüpft (0.1 mit 0.1, usw.)
    - 1 Annotation ist nicht mit einer Ontologie verknüpft
    - die aktuellste Annotationsversion hat also keine Verknüpfte Ontologie

Was würde im Drawer ausgegeben werden. Findest du das sinnvoll? 
```

Feedback nach [555ccad](https://github.com/HisQu/datamodel-workflow/commit/556afd8579a96589508590a9c5bba45de43092d0):

Die Aussagen sind prinzipiell korrekt, mich stört aber trotzdem noch etwas. Die Dokumentation ist offensichtlich KI-generiert (es existerien sogar noch die em-dash Unicode-Charakter). Es ist generell kein Problem, solche Tools zu verwenden, aber bei konzeptionellen Sachen ist es dennoch wichtig, ein eigenes Verständnis vom Prozess zu haben. Das kann ich hier natürlich nicht nachvollziehen; es kann gut sein, dass du alles verstanden hast und nur zu faul warst es selbst aufzuschreiben. Wenn das der Fall ist dann passt alles. Wenn es nicht der Fall ist, würde ich dir raten für solche Sachen lieber mehr Zeit in Anspruch zu nehmen und dafür langfristig eine bessere Expertise zu gewinnen. Wenn du dich soweit fühlst, die aktuelle Architektur gut genug verstanden zu haben, kannst du den zweiten Teil der Aufgabe beginnen, sonst kannst du dir aber auch gerne noch etwas Zeit nehmen um tiefer in das Repo einzusteigen. 

Und zur letzten Frage aus der vorherigen Review: die letzte Annoation mit verlinkter Ontologie zu verwenden würde dem Nutzer später Informationen vorenthalten, genauso wie es mit dem Beispiel aktuell in anderer Weise der Fall ist. Die Lösung des Problems geht deshalb noch eine Stufe höher und könnte z.B. eine hybride Ansicht sein, die alle verfügbaren Annotationen und Ontologien pro Regest anzeigt (natürlich nicht scope dieses Tickets aber vielleicht trotzdem interessant, darüber nachzudenken).  


Feedback nach [d3d2fd7](https://github.com/HisQu/datamodel-workflow/commit/d3d2fd766fff7e195dcee61a5248be24578f4f01): 

- Im Allgemeinen bin ich mit der Umsetzung sehr zufrieden, ich habe nur zwei kleine Bugs gefunden, die aber leicht zu fixen sind

### Feedback Konzept
- Jahreszahlen stellen kein Problem dar, da sie im allgemeinen ungefähr so angegeben werden `... 10 apr. 1382...`. Und da Regeste in der Langform immer 8 Zeichen und in der Kurzform immer `[1-9]/[1-9]{1,4}` haben, sollte das nie kollidieren
- Leere Query nichts tun lassen ist sinnvoll. Im Letzten patch habe ich sie dazu umfunktioniert, dass sie die Regestsuche leert, also wieder alle Regeste zurückgibt. Das ist aber ohnehin nur ein Frontend-Feature also kannst du intern `None` zurückliefern, weil du annehmen kannst, dass es vorher schon abgefangen wird.
- Extra Termtyp nicht zu formulieren finde ich sinnvoll, ich bei der Aufgabenerstellung nicht bedacht dass der redundant ist wenn wir phrase ohnehin haben
- Bei Anführungszeichenfehler überspringen halte ich auch für die beste Lösung
- Fuzzy geht tatsächlich datenbankbedingt sogar nur max 2, aber sucht für unseren Fall auch schon breit genug. Die Idee generell nicht höher als x zu gehen, damit wir nicht schnell einfach alles zurückliefern, ist aber trotzdem schlau.
- Fuzzy + Phrase prinzipiell zu erlauben finde ich auch gut, aber ich glaube das kann man in MongoDB Search nicht abbilden. Es kann auch sein dass ich mich da irre, aber das findest du dann beim Mapping zu Mongo sicher raus. Ich würde es erstmal so drinlassen und falls es nicht möglich ist vielleicht auf `Henricus~2 AND de~2 AND Bocholdia~2` mappen
- Bei `~_` hätte ich min oder max Distanz genommen, also können wir gerne max zur Konvention machen
- Die Bindung passt auch so, es wird wahrscheinlich dort ohnehin niemand groß verschachtelt arbeiten, aber dann halten wir uns zur Sicherheit trotzdem daran
- bei `T1 AND/OR _` nur nach `T1` suchen ist dasselbe sinnvolle Verhalten wie bei missing `"`

### Feedback Code: 
- alles was als maximale Distanz 3 angibt zu 2 ändern damit wir schon mit MongoDB aligned sind
- `act_pos` --> `cur_pos` damit wir nicht deutsch und englisch mischen (Kommentare auf deutsch sind aber kein Problem) 
- `i = new_pos + 1` (Zeile 28): sollte meiner Meinung nach `new_pos + 2` sein damit wir bei der Zahl nach `~` starten statt darauf
- Zeile 71 sollte sicher `...find('"')` statt `"~"` heißen und ist nur ein typo
- `elif stripped_query[act_pos:act_pos+3].upper() == "AND":` (Zeile 55) und das analoge für `OR` darunter erkennen AND/OR auch, wenn sie am Anfang eines Tokens stehen (z.B. Andreas, Ortrimis), also vermutlich einfach die Operatoren nur erkennen wenn ein Leerzeichen sie vom Rest trennt.
- Ich habe für die letzten drei Punkte jeweils noch Tests eingebaut, die gerade fehlschlagen und mit den vorgeschlagenen Fixes wahrscheinlich durchlaufen sollten; wenn sie das tun ist die Aufgabe von meiner Seite aus erledigt

Die Umsetzung insgesamt gefällt mir sehr gut!

Feedback nach [84ae880](84ae8805cb64417f5aa55e00edafff48d7d38c32): 
- Die Kürzungen an der ursprünglichen Response finde ich sinnvoll; Querytyp wir effektiv nie benötigt, da die backend Util diesen ja ohnehin selbst erkennen soll 
- Regesttyp würde ich zunächst drinlassen und einfach nicht verwenden. Grund dafür ist, dass in einem Folgeticket die Suche nach Annotationslabels möglich sein soll und es dafür ggf. nützlich sein könnte. Ist dies dann nicht der Fall kann er immernoch entfernt werden
- Snippet kann auch weg; das war ursprünglich für ein Folgeticket dafür gedacht, die matched Terme zu highlighten waren. Das ist wahrscheinlich am Ende dann aber overengeneering und kann zur Not nachträglich immernoch nachgezogen werden
- Score bleibt zum sortieren und ist meiner Meinung nach besser als andere Sortierungen, da höherer Score z.B. geringere Fuzzydistanz bedeutet und somit ähnlichere Ergebnisse zur Query angezeigt werden
- Die restlichen Unterpunkte passen auch; wir haben sogar schon ein `hasNext` für genau den Fall den du beschrieben hast. Für Pagesize reicht der aktuelle default (50) und keine Ergebnisse sollten dem Nutzer wie beschrieben angegeben werden 