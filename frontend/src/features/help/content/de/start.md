# Willkommen beim Datamodelworkflow (DMW)

Der Datamodel-Workflow unterstützt bei der systematischen Extraktion von Informationen
aus seriellen Quellen. 
Auf Basis des Korpus erlaubt der DMW eine Ontologie zu bauen und Aussagen zu der vom
Nutzenden definierten Domäne zu machen.

Der Ablauf der Extraktionen wird über Prozessschemata definiert, die eine gespeicherte,
versionierte Folge von Schritten für verschiedene Aufgaben darstellen.

Um Dokumente aus dem Korpus zu bearbeiten werden Prozessschemata werden als einzelne
Durchläufe instanziert und dann Schritt-für-Schritt abgearbeitet. 
Sollte sich innerhalb eines Durchlaufes die Notwendigkeit ergeben von den vom
Prozessschemata vorgegebenen Schritten abzuweichen ist das jederzeit flexibel
möglich.

Diese abgeänderten Schrittfolgen können dann als neue Workflows abgespeichert werden
und als Vorlage für zukünftige Durchläufe verwendet werden.

## Wichtigste Komponenten des DMW {#components}
- **Projekte** beinhalten einen Datenkorpus und werden genutzt
   um Workflows zu erstellen oder einzelne Threads durchzuführen.
   Sie können Mitglieder Ihres Teams in Ihre Projekte einladen oder
   hinzufügen.
- **Prozessschemata** sind Schemata mit denen Daten innerhalb einzelner
   Durchläufe abgearbeitet werden können. Sie beinhalten
   Schritt-für-Schritt Anleitungen die abgearbeitet werden müssen. 
- **Durchläufe** führen einen bestimmten Workflow auf ausgewählten
   Daten durch. Dadurch entstehende Änderungen am Datenmodell und
   am Datenkorpus werden nur übernommen, wenn sie von Ihnen 
   explizit angenommen wurden.
- Der **Datenkorpus** ist der Stapel von Dokumenten der von Ihnen zum
   Projekt hinzugefügt wird. Er kann von Ihnen direkt oder mithilfe von
   Durchläufen verändert werden.
- **Datenmodell** das Datenmodell wächst aus den Änderungen, die Sie
   annehmen und kann exportiert werden.
- **Agenten** helfen Ihnen dabei die Durchläufe auszuführen. Die
   Anfragen an die Agenten gehen nicht vom DMW Server, sondern von
   Ihrem eigenen PC ab. Deshalb benötigen Sie selbst ein Abonnement
   bei zum Beispiel Claude Code oder Codex und müssen Ihren PC mithilfe
   des DMW Connectors verbinden, bevor Sie die Agentenfunktionen nutzen
   können.

## Ihre ersten Schritte {#first-steps}

1. Melden Sie sich an und [wählen Sie Ihr Projekt](/help/projects#choose).
2. [Importieren Sie bei Bedarf einige Dokumente](/help/import).
3. [Installieren Sie Agenten auf ihrem PC](/help/agents), falls Sie das noch nicht getan haben
4. [Verbinden Sie Ihren PC](/help/connectors) mit einem KI-Modell Ihrer Wahl.
5. [Starten Sie einen Durchlauf](/help/threads#start) zu einem Dokument und
   [schalten Sie ihn live](/help/threads#go-live).
6. Prüfen Sie die Arbeit des Agenten und dann [den Änderungssatz](/help/reviews).

## Was Sie brauchen {#before-you-start}

- Ein Konto im DMW Ihres Teams oder eine Einladung von einer Administratorin oder einem
  Administrator.
- Für den Agenten: den Connector von DMW auf Ihrem PC und ein Abonnement von Claude Code oder
  Codex, bei dem Sie angemeldet sind. Lesen, prüfen und übernehmen können Sie auch ohne.
- Ein Projekt. Um DMW allein auszuprobieren, genügen ein leeres Projekt und einige
  Textdateien.

## Diese Hilfe benutzen {#using-help}

**?** in der oberen Leiste öffnet ein kurzes Menü: **Hilfe zu dieser Seite** öffnet den
Hilfsartikel zur aktuellen Seite, **Anleitung** öffnet die Startseite der Hilfe,
**Glossar** erklärt die Begriffe des DMW.

Die Hilfe öffnet sich in einem eigenen Tab neben der App, außer Sie schalten das in den
[Persönlichen Einstellungen](/help/profile#preferences) aus. Sie folgt Sprache und Design der
App, auch wenn Sie diese in einem anderen Tab ändern. **?** in der Hilfe schließt sie und
bringt Sie zurück. **/** springt in die Suche.

> [!TIP/Problem melden]
> Sieht eine Seite anders aus, als die Hilfe sagt, gilt die Seite. Sagen Sie es dem Team:
> **?** → **Problem melden…**.
