<!-- dmw-artifact/1 -->
<!-- item_id: 01a15806-d722-75c5-a78e-28c778ca98ac -->
<!-- name: Annotation guideline -->
<!-- media_type: text/markdown -->
<!-- schema: markdown -->

<!-- v1's guideline as generated at HisQu/Ontology-Development core@d9cb1be6
     (files/guidelines/rg_annotation_guidelines.md), carried as written. The Workflow
     "Build the annotation guideline" proposes its successor. -->


# Annotationrichtlinien für Historische Regesten

## Allgemeine Prinzipien

### 1. Ziel und Umfang der Annotation:

* Die Annotation von Regesten dient der strukturierten Erfassung relevanter Entitäten zur besseren Analyse und maschinellen Verarbeitung des Repertorium Germanicum (RG).
* Annotiert werden all jene Begriffe bzw. Konzepte, die für die Modellierung der Sachverhalte im RG notwendig sind.
* Nicht getaggte Inhalte können später dennoch durch KI-gestützte Verfahren erfasst werden.
* Annotiert werden ausschließlich Begriffe, die explizit im Regesttext vorkommen. Begriffe, die mitgedacht werden müssen, z.B. (prov.) de eccl., bleiben ungetaggt.
* Ziel ist eine möglichst vollständige Erfassung aller **textlich belegbaren** Annotationen im Regest. Wenn mehrere Labels plausibel und textlich begründbar sind, sollen sie gesetzt werden. Jeedoch keine sich überschneidenden Label.
* Abkürzungspunkte und Endpunkte nach der Quellenangabe sind Teil der Annotation und werden entsprechend mit ausgezeichnet.

### 2. Kategorien:

* Die Annotation erfolgt derzeit anhand einer Vielzahl von **basalen Kategorien**, also kleinster logisch abgrenzbarer Einheiten im Regesttext.
* Behelfsmäßig sind diese Basiskategorien in übergeordnete Kategorien gruppiert.

### 3. Darstellung im Guidelines-Dokument:

* Der Fettdruck kennzeichnet, welche WÖrter in den gegebenen Beispielen getaggt werden würden. Die Beispiele sind allerdings nichtt abschließend, sondern sollen nur die typischen Muster illustrieren. Es dürfen auch andere Oberflächenformen annotiert werden, wenn sie semantisch zum Label passen.

## Strukturierung der Labels und Beispiele

* Jede Kategorie enthält eine Liste von Labels (Unterkategorien).
* Für jedes Label werden "Standardbeispiele" Standard Examples aufgeführt, die typische Trigger-Wörter oder -Phrasen enthalten, die mit diesem Label annotiert werden würden.
* Die Beispiele sind **nicht abschließend**, sondern illustrativ. Fehlende Oberflächenformen dürfen und sollen trotzdem annotiert werden, wenn sie semantisch zum Label passen.
* Morphologische und orthographische Varianten (z.B. Flexionen, Abkürzungen, Kasus-/Numerusformen, leichte Schreibvarianten) sind als gleichwertige Kandidaten zum Label zu behandeln.
* Jedes Beispiel umfasst den Kontext und das zu annotierende Textfragment, wobei das Fragment in doppelten Sternchen (`**`) eingeschlossen ist.

### 4. Arbeitsmodus für LLM-basierte Annotation

* Priorität ist hoher Recall bei gleichzeitiger Texttreue: lieber vollständig annotieren als nur exakt die bereits gezeigten Muster.
* Nicht nur token-genaue Trigger matchen: auch semantisch äquivalente Formulierungen und Rollenbeschreibungen annotieren, wenn sie im Text explizit ausgedrückt sind.
* Keine Halluzination: Nicht annotieren, was nur impliziert ist und keinen klaren sprachlichen Ausdruck im Regest hat.
* Bei Grenzfällen ist diejenige Annotation zu bevorzugen, die am besten direkt durch die Textoberfläche begründbar ist.

---

### Kategorie: Akteur

#### Label: Gruppe

##### Beschreibung
Diese Klasse umfasst Gruppen, die das Potenzial haben,
        absichtliche Handlungen auszuführen, für die jemand verantwortlich gemacht werden kann.


#### Label: Institution

##### Beschreibung
Diese Klasse umfasst Institutionen, die das Potenzial haben,
        absichtliche Handlungen auszuführen, für die jemand verantwortlich gemacht werden kann.


#### Label: Person

##### Beschreibung
Diese Klasse umfasst Personen, die das Potenzial haben,
        absichtliche Handlungen auszuführen, für die jemand verantwortlich gemacht werden kann.

### Kategorie: Akteur-Rolle

#### Label: Akteur-Rolle

##### Beschreibung
Eine abstrakte, sozial oder institutionell konstituierte Position, die ein Akteur einnehmen
kann und an die typischerweise Rechte, Pflichten, Tätigkeiten oder Einkünfte geknüpft sind. Eine
Rolle ist von ihrem Träger und vom Akt ihrer Übernahme zu unterscheiden: sie besteht als stabile
Entität fort, unabhängig davon, ob sie aktuell besetzt, vakant oder anwartschaftlich erwartet
wird. Im Repertorium Germanicum subsumiert die Klasse kirchliche und weltliche Ämter, Pfründen,
institutionalisierte Funktionen sowie Berufe.

### Kategorie: Ereignis

#### Label: Ereignis

##### Beschreibung
Ein Geschehen, das durch ein Faktoid behauptet oder auf dieses bezogen ist.
Ereignisse können rechtlicher (z. B. Provision, Resignation, Dispens), administrativer
(z. B. Expedition, Registrierung) oder biographischer Natur (z. B. Tod, Weihe) sein. Die
quellennahe Aussage über ein Ereignis wird am Faktoid dokumentiert; das Ereignis selbst kann
für konsolidierte oder erschlossene historische Modellierung verwendet werden.

### Kategorie: Fragment

#### Label: Kuriale Überlieferungseinheit

##### Beschreibung
Ein Dokument, auf das sich im Repertorium Germanicum bezogen wird, das eine Darstellung zu belegt,
ergänzt oder widerlegt. Quellennachweise können auf Archivdokumente (z. B. Originalurkunden, Kopien),
Regestenwerke, gedruckte Editionen oder Sekundärliteratur verweisen.

### Kategorie: Ort

#### Label: Diözese

##### Beschreibung
Diese Klasse umfasst die Diözesen, die in den Regesten des Repertorium Germanicum als Herkunfts- oder Wirkungsorte von Personen oder als Orte von Ereignissen genannt werden.


#### Label: Ort

##### Beschreibung
„Diese Klasse umfasst Ausdehnungen im natürlichen Raum, in dem wir leben,
  insbesondere auf der Oberfläche der Erde, im rein physikalischen Sinn: unabhängig von zeitlichen
  Phänomenen und von Materie. Sie können zur Beschreibung der physischen Lage von Dingen oder
  Phänomenen oder anderer Bereiche von Interesse dienen. Geometrisch bilden Instanzen von E53 Place
  einzelne zusammenhängende Flächen oder eine endliche Aggregation voneinander getrennter Flächen
  im Raum, die jeweils für sich zusammenhängend sind. Sie können unscharfe Grenzen aufweisen.“
  (CIDOC)

### Kategorie: Zustand

#### Label: Zustand

##### Beschreibung
Ein Zustand, der durch eine behauptet wird. Zustände können rechtlicher (z. B. Besitz, Pfründenstatus), administrativer
(z. B. Registrierung, Expedition) oder biographischer Natur (z. B. Status als Kanoniker) sein. Die quellennahe Aussage über einen
Zustand wird am Faktoid dokumentiert.


## Unklare Fälle und Richtlinien zur Entscheidung

In diesem Abschnitt werden spezifische, wiederkehrende Probleme, mehrdeutige Begriffe oder komplexe Konstellationen behandelt und klare Anweisungen zur Lösung gegeben.

### Doppeldeutige Begriffe

Manche Begriffe können in mehreren Kategorien fallen und müssen aus dem Kontext entschieden werden. Beispiel: „alt.“ kann für ein Objekt (Altar), als auch für ein kirchliches Amt (ein Altarist) stehen.

* **Regel:** alt. wird als Objekt getaggt.  
    Text: unum **alt.** s. Marie  
    Annotation: [Type: Objekt, Value: "alt."]

### Präpositionen

Die Präposition *de* wird nur beim Label Namenszusatz und Sozialer_Stand mitgetaggt.

* **Regel:** Präpositionen bei Namen gehören dazu.  
    Text: Johannis **de Yselsteine** Annotation: [Type: Namenszusatz, Value: "de Yselsteine"]

### Fundstelle

Für jede Quelle wird je ein Tag „Fundstelle“ vergeben.

* **Regel:** Auch zusammengesetzte Fundstellen werden als eine Einheit getaggt.  
    Text: **047 40 et 40v.** Annotation: [Type: Fundstelle, Value: "047 40 et 40v."]
