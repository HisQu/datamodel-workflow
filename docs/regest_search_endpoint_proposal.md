## Response

Ich würde die Response für den Drawer folgendermaßen bauen:

```json
{
    "success": true,
    "page": 1,
    "page_size": 20,
    "total": 123,
    "results": [
        {
            "regest_id": 10100053,
            "label": "1/53",
            "score": 12.34
        }
    ]
}
```

## Query Type

Meiner Meinung nach braucht man kein `query_type`-Argument, da diese Information für das Frontend irrelevant ist.

Ebenso reichen die Meta-Daten aus, da der `regest_type` wie bisher bestimmt werden kann.

## Snippet und Score

Ein Snippet ist ebenfalls nicht wichtig, es sei denn, später soll im Frontend farblich angezeigt werden, wo sich die gesuchten Strings befinden.

Der `score` kann bleiben, um die Daten sortieren zu können. Allerdings wird diese Sortierung für die Historiker nicht hilfreicher sein als jede andere Sortierung. Man könnte ihn daher auch noch weglassen.

## Verwendung im Frontend

Die so vorliegenden Informationen reichen dem Frontend aus, um gezielt Regest-IDs mit der bisherigen Suche zu finden, wenn der Nutzer diese anzeigt.

## Pagination

Man könnte noch über ein `hasNext` nachdenken, um anzuzeigen, dass keine weiteren Pages kommen. Das kann man sich allerdings auch aus `page`, `page_size` und `total` ausrechnen.

Die `page_size` kann variieren. Es macht keinen großen Unterschied, ob man 50 oder 20 Ergebnisse nimmt oder einen anderen Wert verwendet.


## Keine Ergebnisse

Wenn wir ein `total` von `0` bekommen, sollte dies dem Nutzer angezeigt werden, ähnlich wie gerade bei einer gescheiterten ID-Suche.
