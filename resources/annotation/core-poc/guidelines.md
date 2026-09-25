
# Core-Annotationsrichtlinien — Prüfentwurf

Dieser Entwurf gilt ausschließlich für die unten aufgeführten, durch ihre vollständigen IRIs bestimmten Core-Klassen. Er ist eine technische Erprobung und keine fachlich freigegebene Annotationsrichtlinie.

Markiert werden nur zusammenhängende Textspannen, die im jeweiligen Regest tatsächlich stehen und den gewählten Typ ausdrücklich belegen. Eine Ontologie-Klasse, ein anderer Beleg oder historisches Wissen allein begründen keine Annotation. Wert und Schreibweise der Spanne bleiben quellengetreu; Unsicherheit und konkurrierende Deutungen werden für die Prüfung festgehalten, nicht stillschweigend aufgelöst.

Aus der Nennung einer Person, einer Institution oder einer Pfründe folgt keine implizite Beziehung oder Ereignisannotation. `Marriage` bezeichnet hier nur eine im Text ausdrücklich sprachlich belegte Ehe, nicht einen aus Verwandtschaft, Status oder Kontext erschlossenen Sachverhalt. Annotationsspannen dürfen sich nicht überschneiden; bei konkurrierenden Labels ist der Konflikt zur fachlichen Entscheidung vorzulegen. Die Klassenbezeichnungen und etwaige Ontologiebeispiele sind keine abschließende Triggerliste.

### Kategorie: Akteur

#### Label: Person

* **Class IRI:** `https://hisqu.de/fco#Person`

##### Beschreibung
Diese Klasse umfasst Personen, die das Potenzial haben, absichtliche Handlungen
auszuführen, für die jemand verantwortlich gemacht werden kann.

### Kategorie: Akteur-Rolle

#### Label: Pfründe

* **Class IRI:** `https://hisqu.de/ontology#Benefice`

##### Beschreibung
Ein kirchliches Amt mit zugehörigen Einkünften, das an eine
Institution gebunden ist und zu einem gegebenen Zeitpunkt nur von einer Person
gehalten werden kann (z. B. Kanonikat und Präbende, Propstei, Vikarie,
Pfarrkirche). Pfründen sind benannte Entitäten: sie werden wie Personen und
Kirchen über Erwähnungen, Entitätsattestationen (fco:EntityAttestation) und
Entitätsevidenzmengen (fco:EntityEvidenceSet) sowie reifizierte
Identifikationsaussagen (fco:EntityIdentificationAssertion) identifiziert —
quellennahe Proxy-Pfründen pro Attestationskontext, kanonische Pfründen als
Identifikationsziele.

### Kategorie: Familienstandszustand

#### Label: Ehe

* **Class IRI:** `https://hisqu.de/ontology#Marriage`

##### Beschreibung
Die Ehe ist eine kirchlich anerkannte und geregelte Verbindung
zwischen einem Mann und einer Frau, die als dauerhaftes Personenverhältnis mit
spezifischen Rechten und Pflichten verstanden wird (nach rg_ontology :Ehe).
Als Zustand modelliert: die Ehegatten werden über fco:hasParticipation in den
Rollen Ehemann/Ehefrau angebunden.

### Kategorie: Institution

#### Label: Kirchliche Institution

* **Class IRI:** `https://hisqu.de/rgo#EcclesiasticalInstitution`

##### Beschreibung
Eine Institution innerhalb der christlichen Kirche, die einem
geistlichen Zweck dient — Stift, Domkapitel, Kloster, Pfarrkirche als
Körperschaft. Als fco:Institution ist sie ein Akteur, nicht ein Gebäude
oder Ort.

### Kategorie: Ort

#### Label: Ort

* **Class IRI:** `https://hisqu.de/fco#Place`

##### Beschreibung
Diese Klasse umfasst Ausdehnungen im natürlichen Raum, in dem wir leben, insbesondere
auf der Oberfläche der Erde, im rein physikalischen Sinn: unabhängig von zeitlichen Phänomenen
und von Materie. Sie können zur Beschreibung der physischen Lage von Dingen oder Phänomenen
oder anderer Bereiche von Interesse dienen. Geometrisch bilden Instanzen dieser Klasse einzelne
zusammenhängende Flächen oder eine endliche Aggregation voneinander getrennter Flächen im Raum,
die jeweils für sich zusammenhängend sind. Sie können unscharfe Grenzen aufweisen.

## Offene fachliche Entscheidungen

Dieser Entwurf legt weder historische Grenzfälle noch die künftige vollständige Labelmenge fest. Besonders zu prüfen sind die Abgrenzung `Place`/`Diocesis`, `EcclesiasticalInstitution`/Gebäude und `Benefice`/einzelne Ämter sowie die Spanne für ausdrücklich genannte Ehen. Fehlende direkte `stringInRG`-Trigger und fehlende Standardbeispiele dürfen nicht durch erfundene Oberflächenformen ersetzt werden. Vor produktiver Annotation sind ausgewählte Klassen, Spannenregeln und Beispiele anhand von Regesten durch Historikerinnen und Historiker zu bestätigen.
