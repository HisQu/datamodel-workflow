## Suchfelder

Es muss immer in `UserData.RG_raw` gesucht werden, und zwar sowohl in `header` als auch in allen `subentries`.

Wenn nach Annotations gesucht wird, muss zusätzlich in `header_entities` und `subentry_entities` gesucht werden, jeweils sowohl in `type` als auch in `value`.

Wenn nach Ontologien gesucht wird, muss zusätzlich die T-Box und die A-Box durchsucht werden.

Aus diesen Informationen ergibt sich der jeweilige `path`-Eintrag für jedes Kind von `AND` oder `OR`.

## AND und OR

Wenn ein `OR` vorhanden ist, verwenden wir `compound.should` mit `minimumShouldMatch = 1`, damit ein logisches `OR` entsteht.

Für jedes `AND` wird ein `compound.must` verwendet.

## Mapping der Suchtypen

Die Kinder werden wie folgt gemappt:

* `phrase` -> `phrase`
* `fuzzy` -> `text` mit `fuzzy: { maxEdits: distance }`

## Phrasen über mehrere Subentries

Mit dieser Lösung werden keine Phrasen über Subentries hinweg gefunden. Zum Beispiel wird `"peb. Bocholdia"` nicht gefunden, wenn ein `subentry` mit `peb.` endet und der nächste mit `Bocholdia` beginnt. Das sollte jedoch nur wenige Probleme verursachen.

Wenn unabhängig voneinander zwei Phrases gesucht werden, die in verschiedenen Subentries stehen, werden sie gefunden.

Zum Beispiel wird `"Henricus" AND "Bocholdia"` auch dann gefunden, wenn sich `Henricus` und `Bocholdia` zwar im gleichen Dokument, aber in verschiedenen Subentries befinden.
