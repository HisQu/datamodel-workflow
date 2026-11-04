# Willkommen beim Datamodel Workflow (DMW)

Der **Datamodel Workflow** unterstützt bei der systematischen Extraktion von Informationen
aus seriellen Quellen.
Auf Basis des Korpus ermöglicht der DMW, eine Ontologie zu bauen und Aussagen über die vom
Nutzenden definierte Domäne zu machen.

Der Ablauf der Extraktionen wird über **Prozessschemata** definiert, die eine gespeicherte,
versionierte Folge von Arbeitsschritten für verschiedene Aufgaben darstellen.
Jeder dieser Schritte löst eine einzelne Teilaufgabe, die je nach Aufgabe Eingaben von
Nutzenden, Aufrufe eines vom DMW angebotenen Werkzeuges oder den Aufruf eines KI-Agenten
umfasst.

Um Dokumente aus dem Korpus zu bearbeiten, werden diese Prozessschemata als einzelne
**Durchläufe** instanziiert und dann Schritt für Schritt abgearbeitet.
Sollte sich innerhalb eines Durchlaufs die Notwendigkeit ergeben, von den im
Prozessschema vorgegebenen Schritten abzuweichen, ist das jederzeit flexibel
möglich.
Diese abgeänderten Schrittfolgen können dann als neues Prozessschema abgespeichert
und als Vorlage für zukünftige Durchläufe verwendet werden. Der DMW speichert die
Dokumentation aller Extraktionen zusammen mit den extrahierten Informationen, um
– vergleichbar mit einem Labortagebuch – alle Vorgänge nachvollziehbar und
reproduzierbar zu machen.

Änderungen, die sich aus Durchläufen ergeben, werden im letzten Schritt von einer
Kuratorin oder einem Kurator validiert und dann im **Datenmodell** ergänzt.

Prozessschemata, anhand derer die gewünschten Änderungen am Datenmodell verlässlich
erzeugt werden können, können als **Stapelverarbeitung** instanziiert werden, um große
Mengen an Dokumenten zeitgleich und effizient bearbeiten zu können.

## Wichtigste Komponenten des DMW {#components}

- **Projekte** beinhalten einen Datenkorpus und werden genutzt,
   um Prozessschemata zu erstellen oder einzelne Durchläufe durchzuführen.
   Mitgliedern eines Projektes können Rollen mit unterschiedlichen Berechtigungen
   zugewiesen werden.
- **Prozessschemata** sind Schritt-für-Schritt-Anleitungen, die abgearbeitet
   werden müssen, um eine Aufgabe zu erledigen.
- **Durchläufe** führen ein bestimmtes Prozessschema auf ausgewählten
   Daten durch. Dadurch entstehende Änderungen am Datenmodell und
   am Datenkorpus werden nur übernommen, wenn sie von Ihnen
   explizit angenommen wurden.
- Der **Datenkorpus** ist der Stapel von Dokumenten, der von Ihnen zum
   Projekt hinzugefügt wird. Aus ihm werden die Informationen extrahiert,
   mit denen Sie ein Datenmodell bauen.
- Das **Datenmodell** wird von Ihnen über Durchläufe aufgebaut und verbessert.
   Der DMW dokumentiert die Durchläufe sowie die zugrunde liegenden Prozessschemata
   und fügt sie mit Ihren Änderungen ins Datenmodell ein.
- **Agenten** helfen Ihnen dabei, die Durchläufe auszuführen. Die
   Anfragen an die Agenten gehen nicht vom DMW-Server, sondern von
   Ihrem eigenen PC ab. Deshalb benötigen Sie selbst ein Abonnement
   bei zum Beispiel Claude Code oder Codex und müssen Ihren PC mithilfe
   des DMW Connectors verbinden, bevor Sie die Agentenfunktionen nutzen
   können. Alternativ kann Ihnen ein Administrator oder eine Administratorin die
   Berechtigung geben, einen [Serverschlüssel](/help/server-keys) zu nutzen.

## Ihre ersten Schritte {#first-steps}

1. Melden Sie sich an und [wählen Sie Ihr Projekt](/help/projects#choose).
2. [Importieren Sie bei Bedarf einige Dokumente](/help/import).
3. [Installieren Sie Agenten auf Ihrem PC](/help/agents), falls Sie das noch nicht getan haben.
4. [Verbinden Sie Ihren PC](/help/connectors) mit einem KI-Modell Ihrer Wahl.
5. [Starten Sie einen Durchlauf](/help/threads#start) zu einem Dokument und
   [verbinden Sie ihn](/help/threads#go-live).
6. Sehen Sie die Arbeit des Agenten durch und dann [den Änderungssatz im Review](/help/reviews).

## Was Sie brauchen {#before-you-start}

- Ein Konto im DMW Ihres Teams oder eine Einladung von einer Administratorin oder einem
  Administrator.
- Für den Agenten: den DMW Connector auf Ihrem PC und ein Abonnement von Claude Code oder
  Codex, bei dem Sie angemeldet sind. Lesen, im Review durchsehen und übernehmen können Sie auch ohne.
- Ein Projekt. Um den DMW alleine auszuprobieren, genügen ein leeres Projekt und einige
  Textdateien.

## Diese Hilfe benutzen {#using-help}

**?** rechts in der oberen Leiste öffnet ein kurzes Menü: **Hilfe zu dieser Seite** öffnet den
Hilfsartikel zur aktuellen Seite, **Anleitung** öffnet die Startseite der Hilfe,
**Glossar** erklärt die Begriffe des DMW.

Die Hilfe öffnet sich in einem eigenen Tab neben der App, außer Sie schalten das in den
[Persönlichen Einstellungen](/help/profile#preferences) aus. Sie folgt Sprache und Design der
App, auch wenn Sie diese in einem anderen Tab ändern. **?** in der Hilfe schließt sie und
bringt Sie zurück. **/** springt in die Suche.

> [!TIP/Problem melden]
> Sieht eine Seite anders aus, als die Hilfe sagt, gilt die Seite. Sagen Sie es dem Team:
> **?** → **Problem melden…**.
