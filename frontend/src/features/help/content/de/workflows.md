# Prozessschemata

Ein **Prozessschema** ist eine gespeicherte, versionierte Folge von Schritten für eine Aufgabe,
etwa „ein Dokument annotieren, dann eine Person die Änderungen durchsehen lassen“. Das Menü **Prozessschemata**
listet die Prozessschemata des Projekts und die Elemente, aus denen sie bestehen: Schritte, Prompts,
Werkzeuge, Skills, Artefakte und Labellisten.

Wenn Sie die Schritte eines Prozessschemas abarbeiten wollen, können Sie es in einem Durchlauf
instanziieren.

## Ein Prozessschema instanziieren {#run}

**Durchlauf starten …** öffnet die Durchlauf-Ansicht in Vorbereitung, mit diesem Prozessschema
gewählt. Siehe [Einen Durchlauf starten](/help/threads#start).

## Prozessschemata bearbeiten {#edit}

**Bearbeiten** an einem Schritt oder einem ganzen Prozessschema öffnet einen Editor-Durchlauf:
In seinem ersten Schritt bearbeiten Sie das Schema, im zweiten Schritt wird die von Ihnen
erstellte Änderung von einem Kurator oder einer Kuratorin im Review durchgesehen und als neue Version des Schemas
gespeichert oder abgelehnt.
Veraltete Versionen von Prozessschemata werden vom DMW ebenfalls gespeichert.

Wenn ein Prozessschema verändert wird, verwenden auf ihm beruhende aktive Durchläufe weiterhin die
veraltete Version. Neue Durchläufe oder Forks aktiver Durchläufe nutzen die neue Version.

### Elementversionen wählen {#item-versions}

Ein fixiertes Element behält seine Version, bis Sie eine andere wählen. Ein gleitendes
Element nutzt nach der Übernahme die neue Version.

### Einen Skill oder ein Artefakt schreiben {#skills-artifacts}

Schritte bieten ihrem Agenten Skills an. Der Agent lädt einen Skill, wenn dessen
Beschreibung zur Aufgabe passt. Skill-Kuratierende sehen die Anleitung im Review durch, bevor Agenten sie
nutzen. Skills können freigegebene Werkzeuge und Artefakte enthalten.

Artefakte sind Dateien wie Glossare, Checklisten und Richtlinien, die Schritte und Skills
lesen. Jede Übernahme ergibt eine feste Version; Durchläufe halten fest, welche sie genutzt haben.

## Schritte eines Durchlaufes als Prozessschema speichern {#save-as-workflow}

Wenn Sie in einem Durchlauf eine gute Arbeitsweise gefunden haben, können Sie die Schritte dieses
Durchlaufes als neues Prozessschema speichern, um sie bei zukünftigen Durchläufen zu wiederholen.
Hierfür wählen Sie **Mehr → Prozessschema aus diesem Durchlauf erstellen** in der Ansicht des Durchlaufes.
Benennen Sie das Prozessschema, nehmen Sie heraus, was nicht dazugehört, wählen Sie, wann jeder
Schritt startet, und wählen Sie **Prozessschema vorschlagen**. Es geht ins Review.

Unter einem Schritt sehen Sie die kurzen Werte, die er im Durchlauf bekommen hat. Kreuzen Sie
einen an, um ihn als Standardwert des neuen Prozessschemas zu übernehmen; dann sehen ihn alle,
die das Projekt lesen können. Was Sie nicht ankreuzen, wird nicht kopiert: Das neue
Prozessschema fragt es ab, nutzt den Standardwert des Schritts oder lässt eine optionale Eingabe leer.

## Stapelverarbeitung {#batches}

Wenn ein bestimmtes Prozessschema genau zu den Ergebnissen führt, die Sie erwarten, können Sie
mit ihm eine Stapelverarbeitung starten, um es effizient auf eine große Menge von Dokumenten anzuwenden.
Für jedes Dokument wird ein einzelner Durchlauf erstellt, der in Ihrem Menü **Durchläufe** erscheint.

Idealerweise sollten Sie bei Prozessschemata, die Sie für Stapelverarbeitungen verwenden wollen, so
wenige Arbeitsschritte, die menschliche Eingaben benötigen, wie möglich verwenden.
