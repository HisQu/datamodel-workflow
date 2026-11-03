# Auf viele Dokumente anwenden

Eine **Stapelverarbeitung** wendet ein Prozessschema auf viele Dokumente an. Jedes Dokument wird ein gewöhnlicher
Durchlauf, ausgeführt auf Ihrem DMW Connector.

## Erst an einem Dokument ausprobieren {#try}

Starten Sie einen Durchlauf des Prozessschemas für ein Dokument. Stimmt das Ergebnis, starten Sie
die Stapelverarbeitung aus diesem Durchlauf, damit sie genau diese Prozessschema-Version nutzt.

## Eine Stapelverarbeitung starten {#start}

Wählen Sie im Durchlauf **Mehr → Auf viele Dokumente anwenden**:

1. Wählen Sie die Dokumente: das ganze Korpus, gewählte Schlüssel oder einen Metadatenwert.
2. Wählen Sie **Zeigen, worauf sie läuft** und prüfen Sie die Liste.
3. Legen Sie fest, wie viele **Gleichzeitig** laufen, was mit **Schritte, die eine Person
   brauchen** geschieht und wie Ergebnisse zu Änderungssätzen gebündelt werden.
4. Wählen Sie **Stapelverarbeitung starten**.

## Eine Stapelverarbeitung verfolgen {#follow}

Die Seite der Stapelverarbeitung zeigt den Zustand jedes Dokuments, die verbrauchten Tokens und einen Link
zu seinem Durchlauf. Geht Ihr PC offline, pausiert die Stapelverarbeitung und setzt später fort, ohne einen
Aufruf doppelt zu bezahlen.

Schritte, die eine Person brauchen, warten im Durchlauf des jeweiligen Dokuments, unter
**Wartet auf Sie**.
