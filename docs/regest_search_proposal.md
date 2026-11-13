# Query Syntax

Ich würde zuerst überpürfen, ob die Query auf das Muster der IDs (kurz oder lang) matched (über die Regex die schon existieren). Wenn ja würde ich die normale Id-Suche anwerfen.

Wenn nicht würde ich die SearchQuery an das Backend weitergeben, um die Suche einzuleiten. 

So kann man mit "1/14" zum Beispiel auch nach IDs als Volltext suchen, ich weiß gerade eben nicht wie zum Beispiel Jahreszahlen in den Regesten sind aber so hat man definitiv keine Probleme.

Bei einer leeren SearchQuery würde ich einfach None returnen und dann die Suche nicht ausführen. Eigentlich sollte eine leere Query gar nicht erst weitergegeben werden.

## Intere Datenstruktur

Man unterscheidet zwischen phrase, fuzzy und and/or.

### phrase
Ein einfacher String zur Volltextsuche. 
Folgende Beispiel würden auf phrase gemappt werden: 
"Friedrich"
Henricus
"Henricus de Bocholdia"

Ich konnte keinen Grund finden, warum ein explizierter Term-Typ von Nöten wäre, dies kann man mit einem einzelnem Wort in phrase auch erreichen. 

Bei nicht geschlossenen Anführungszeichen würde ich das Anführungszeichen einfach überspringen und den rest so behandeln als wäre es nicht da.

### fuzzy
Ähnlich zu phrase nur noch mit einer Distanz (ich würde max 3 nehmen, aber da, habe ich noch keinen wirklich guten Grund gefunden, höhere Distanzen werden einfach auf 3 gesetzt).

Folgende Beispiel würden auf fuzzy gemappt werden: 
Friedrich~2
Henricus~1
"Henricus de Bocholdia"~3

Ich würde das letzte Beispiel erlauben, also eine Fuzzy-Distanz darf auch auf einen qoutierten String angewendet werden.

Wenn keine Zahl auf ~ folgt, wird automatisch die maximale Distanz genommen

### and / or
Logische Operatoren, die jeweils mehrere Kinder besitzen dürfen (ist bei MongoDB in Ordnung). 

Zwischen Wörtern oder "" würde ich ein AND einfügen. 

AND bindet stärker als OR.
Also T1 AND T2 OR T3 wird zu (T1 AND T2) OR T3
MongoDB lässt verschachtelte Anfragen von AND/OR zu.

Wenn ein Teil der AND oder OR Expression fehlt (leer ist) sollte diese vereinfacht werden. 

