# Regest Management System (Web Interface Prototyp)

Dieses Projekt stellt ein Web-Interface zur Verwaltung von historischen Regesten und den dazugehörigen Metadaten bereit. Es ermöglicht das Anlegen, Anzeigen und Bearbeiten von Regesten, Annotationen, Ontologie-Änderungen (Deltas), Competency Questions und SPO-Tripeln über eine im Browser zugängliche Oberfläche.

## Projektstruktur

```plaintext
regest_projekt/
├── .gitignore
├── app.py                  # Flask Web App
├── Dockerfile
├── README.md               # Diese Datei
├── requirements.txt
│
├── data/                   # Persistente Daten
│   ├── regests_data.json
│   ├── annotation_guidelines/
│   └── ontology/
│
├── src/                    # Kernlogik (Python Module)
│   ├── __init__.py
│   ├── data_manager.py
│   ├── feedback_system.py
│   └── models.py
│
├── static/                 # CSS, JS (optional)
│   └── style.css
│
└── templates/              # HTML Templates für Flask
    ├── base.html
    ├── index.html
    ├── add_regest.html
    ├── regest_detail.html
    └── view_file.html
```

## Kernfunktionalität

* **Web-Interface:** Eine über den Browser bedienbare Oberfläche zur Datenverwaltung.
* **CRUD-Operationen:** Anzeigen (Read), Erstellen (Create), Aktualisieren (Update) von Regesten und deren zugehörigen Daten. Löschen (Delete) ist aktuell nicht implementiert.
* **Teil-Updates:** Einzelne Aspekte eines Regests (z.B. nur Competency Questions oder Annotationen) können hinzugefügt oder geändert werden.
* **Datenhaltung:** Alle Regest-bezogenen Daten werden zentral in der Datei `data/regests_data.json` gespeichert.
* **Versionierung (Referenz):** Annotationsrichtlinien und Ontologien werden als separate Dateien in `data/annotation_guidelines/` bzw. `data/ontology/` versioniert abgelegt. Die Regest-Einträge referenzieren die verwendete Version.
* **Feedback-System:** Bei Änderungen an der Ontologie-TBox (via `ontology_tbox_delta`) prüft das System, ob diese Änderungen potenziell Auswirkungen auf andere Regesten haben (basierend auf deren SPO-Tripeln) und gibt eine Warnmeldung im Interface aus.

## Datenformat (`data/regests_data.json`)

Die zentrale Datei ist ein JSON-Objekt. Jeder Schlüssel ist eine eindeutige `regest_id`. Der zugehörige Wert ist ein Objekt mit Feldern wie:

* `raw_text`: (String) Rohtext.
* `annotated_entities`: (Liste von Objekten) `{"value": "...", "text_part": "..."}`.
* `annotation_guideline_delta`: (Objekt) `{"version": "...", "changes_summary": "..."}`.
* `ontology_tbox_delta`: (Objekt) `{"version": "...", "changes_summary": "...", "affected_classes_properties": ["...", "..."]}`.
* `competency_questions`: (Liste von Strings).
* `spo_triples`: (Liste von Objekten) `{"subject": "...", "predicate": "...", "object": "..."}`.

Nicht vorhandene Daten werden als `null` oder leere Listen/Objekte repräsentiert.

## Setup und Installation

**Voraussetzungen:**

* Python 3.7+
* Docker (empfohlen für den Betrieb in einer VM / Deployment)
* Git (zum Klonen des Repositories)

**Schritte:**

1.  **Repository klonen:**
    ```bash
    git clone <repository_url>
    cd regest_projekt
    ```

2.  **Virtuelle Umgebung erstellen (empfohlen):**
    ```bash
    python -m venv venv
    # Aktivieren:
    # Windows:
    venv\Scripts\activate
    # Linux/macOS:
    source venv/bin/activate
    ```

3.  **Abhängigkeiten installieren:**
    ```bash
    pip install -r requirements.txt
    ```

## Anwendung starten

Es gibt zwei Hauptwege, die Webanwendung zu starten:

**Option 1: Direkter Start mit Flask (für Entwicklung/Test)**

* Führe im Hauptverzeichnis (`regest_projekt/`) folgenden Befehl im Terminal aus (mit aktivierter virtueller Umgebung):
    ```bash
    flask run
    # oder alternativ: python app.py
    ```
* Die Anwendung ist dann standardmäßig unter `http://127.0.0.1:5000` oder `http://localhost:5000` im Browser erreichbar.
* *Hinweis:* Der Flask Development Server ist nicht für den Produktiveinsatz gedacht.

**Option 2: Betrieb mit Docker (Empfohlen für VM/Deployment)**

1.  **Docker Image bauen:**
    Stelle sicher, dass Docker läuft. Führe im Hauptverzeichnis (`regest_projekt/`) aus:
    ```bash
    docker build -t regest-app .
    ```
    *(Der Punkt `.` am Ende ist wichtig!)*

2.  **Docker Container starten:**
    Starte den Container und binde den Port `5000`. Wichtig ist das Mounten des `data`-Verzeichnisses mit `-v`, damit die `regests_data.json` und die Guideline-/Ontology-Dateien persistent gespeichert werden und nicht im Container verloren gehen.

    * **Linux / macOS:**
        ```bash
        docker run -p 5000:5000 -v "$(pwd)/data":/app/data --name my-regest-container regest-app
        ```
        *(`$(pwd)/data` sorgt dafür, dass der `data`-Ordner aus dem aktuellen Verzeichnis gemountet wird)*

    * **Windows (CMD/PowerShell):**
        ```bash
        # Beispiel für CMD (Pfade anpassen!):
        docker run -p 5000:5000 -v "%cd%\data":/app/data --name my-regest-container regest-app
        # Beispiel für PowerShell (Pfade anpassen!):
        docker run -p 5000:5000 -v "${PWD}/data":/app/data --name my-regest-container regest-app
        ```
        *(Ersetze `%cd%` bzw. `${PWD}` ggf. durch den vollständigen, absoluten Pfad zu deinem `regest_projekt/data`-Ordner, falls die Kurzformen nicht funktionieren.)*

    * Der Container läuft nun im Hintergrund (füge `-d` für detached mode hinzu: `docker run -d ...`). Mit `--name my-regest-container` gibst du dem Container einen Namen, was das Stoppen (`docker stop my-regest-container`) und Entfernen (`docker rm my-regest-container`) erleichtert.

3.  **Zugriff:**
    Die Anwendung ist nun im Browser unter `http://<IP_DEINER_VM>:5000` (oder `http://localhost:5000`, wenn Docker lokal läuft) erreichbar.

## Benutzung des Web-Interfaces

1.  **Startseite:** Zeigt die Liste der vorhandenen Regest-IDs und einen Button zum Hinzufügen neuer Regesten.
2.  **Neues Regest:** Gib eine eindeutige ID und den Rohtext ein.
3.  **Detailansicht:** Klicke auf eine Regest-ID in der Liste. Hier können die verschiedenen Datenabschnitte (Rohtext, Annotationen, Ontologie-Delta, CQs, SPOs) eingesehen und bearbeitet werden. Verwende die Formulare und Buttons in den jeweiligen Abschnitten.
4.  **Speichern:** Änderungen werden über den "Änderungen speichern"-Button (oder spezifische Buttons wie "CQ hinzufügen") übernommen.
5.  **Feedback:** Nach dem Speichern von Ontologie-Änderungen erscheint ggf. oben eine gelbe Warnmeldung (`FEEDBACK: ...`), die auf potenziell betroffene andere Regesten hinweist.
6.  **Dateiansicht:** Links zu den vollen Guideline-/Ontology-Dateien öffnen diese zur Ansicht in einem neuen Tab (sofern im Detail-Template implementiert).

## Wichtige Hinweise

* **Datenkonsistenz:** Die Speicherung der Daten erfolgt direkt in einer JSON-Datei (`regests_data.json`). Bei gleichzeitigem Zugriff durch mehrere Benutzer über das Web-Interface (insbesondere bei Verwendung von Multi-Worker-Servern wie Gunicorn im Dockerfile statt des Flask-Dev-Servers) kann es zu Inkonsistenzen oder Datenverlust kommen. Für einen robusten Mehrbenutzerbetrieb wäre eine Datenbank oder ein File-Locking-Mechanismus notwendig. Für den Prototypen-Status und Einzelnutzung ist der aktuelle Ansatz jedoch funktional.

## Mögliche Erweiterungen

* Implementierung einer Datenbank-Anbindung (z.B. SQLite, PostgreSQL).
* Ausbau der Formulare für komfortablere Eingabe (z.B. spezielle Widgets für Annotationen, Autovervollständigung für SPOs).
* Direkte Integration mit Annotationstools (z.B. Upload/Parsing von Inception-Exporten).
* Verbessertes UI/UX (z.B. durch JavaScript für dynamische Elemente).
* Implementierung von Nutzerauthentifizierung und Berechtigungen.
* Robustere Ontologie-Verarbeitung (z.B. mit `rdflib` zum Parsen und Validieren).
* Implementierung einer Löschfunktion für Regesten oder einzelne Datenteile.