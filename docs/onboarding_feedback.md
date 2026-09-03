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