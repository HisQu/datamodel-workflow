# Regest Management System (Web Interface Prototyp)

Dieses Projekt stellt ein Web-Interface zur Verwaltung von historischen Regesten und den dazugehörigen Metadaten bereit. Es ermöglicht das Anlegen, Anzeigen und Bearbeiten von Regesten, Annotationen, Ontologie-Änderungen (Deltas), Competency Questions und SPO-Tripeln über eine im Browser zugängliche Oberfläche. Zum aktuellen Stand ist das Web-Interface nur ein Prototyp zur Analyse der nötigen Funktionalitäten. Ein minimales Backend ist bereits implementiert, es dient aktuell allerdings lediglich dazu um mit Testdaten zu interagieren und bietet noch keine echte Funktionalität

## Projektstruktur
```plaintext
datamodel-workflow/
├── .gitignore
├── README.md
├── Dockerfile
├── main.py
├── requirements.txt
│
├── backend/
│   └── app.py                  # Flask API backend
│
├── frontend/                   # React application
│   ├── public/
│   │   ├── index.html
│   │   └── manifest.json
│   ├── src/
│   │   ├── components/         # React components
│   │   │   ├── AnnotationField.tsx
│   │   │   ├── CQ.tsx
│   │   │   ├── Drawer.tsx
│   │   │   ├── MainContent.tsx
│   │   │   ├── OntologyField.tsx
│   │   │   └── TextField.tsx
│   │   ├── data/              # Lokale Daten im frontend
│   │   │   ├── annotation/
│   │   │   │   ├── guidelines_v1.yaml
│   │   │   │   └── guidelines_v2.yaml
│   │   │   └── regest/
│   │   │       ├── 10501021.json
│   │   │       ├── 10400512.json
│   │   │       └── 10301020.json
│   │   ├── types/
│   │   │   └── regestTypes.ts
│   │   ├── App.tsx
│   │   ├── index.tsx
│   │   └── index.css
│   ├── .env
│   ├── package.json
│   ├── tsconfig.json
│   └── tailwind.config.js
│
└── src/                        
|   ├── __init__.py
|   ├── data_manager.py         
|   ├── feedback_system.py      
|   └── models.py   
|   ├── __init__.py   # (Empty or for package initialization)
|   ├── database_connector.py # Handles core MongoDB connection and client management
|   ├── flask_mongo.py      # Manages user data (authentication, chat history, links)
|   ├── rg_raw.py           # Manages raw Regest entries
|   ├── annotated.py        # Manages annotated Regest entries
|   └── ontologies.py       # Manages ontology snippets           
```

## Kernfunktionalität

* **Web-Interface:** Eine über den Browser bedienbare Oberfläche zur Datenverwaltung.
* **CRUD-Operationen:** Anzeigen (Read), Erstellen (Create), Aktualisieren (Update) und Löschen (Delete) von Regesten und deren zugehörigen Daten.
* **Teil-Updates:** Einzelne Aspekte eines Regests (z.B. nur Competency Questions oder Annotationen) können hinzugefügt oder geändert werden.
* **Versionierung (Referenz):** Annotationsrichtlinien werden als separate Dateien in `data/annotation_guidelines/` versioniert abgelegt. Die Regest-Einträge referenzieren die verwendete Version. Zukünftig wird auch eine Versionierung der Ontologie implementiert werden.
* **Feedback-System:** Bei Änderungen an der Ontologie-TBox (via `ontology_tbox_delta`) prüft das System, ob diese Änderungen potenziell Auswirkungen auf andere Regesten haben (basierend auf deren SPO-Tripeln) und gibt eine Warnmeldung im Interface aus. Diese Funktionalität befindet sich aktuell noch in der Entwicklung

## Datenformat (`data/regests_data.json`)

Die zentrale Datei ist ein JSON-Objekt, in dem jeder Schlüssel eine eindeutige `regest_id` darstellt. Der zugehörige Wert ist ein Objekt mit folgenden Feldern:

* `full_text`: (String) Vollständiger Originaltext des Regests.
* `header`: (Objekt) Enthält den `text` (String) des Hauptabschnitts sowie:
  * `entities`: (Liste von Objekten) Extrahierte Entitäten mit `{"type": "...", "value": "..."}`.
  * `embedding`: (Liste von Zahlen) Vektor-Repräsentation (z. B. für semantische Suche).
* `subentries`: (Liste von Objekten) Teilabschnitte des Regests mit:
  * `text`: (String) Text des Untereintrags.
  * `entities`: (Liste von Objekten) Entitäten des Untereintrags mit `{"type": "...", "value": "..."}`.
  * `embedding`: (Liste von Zahlen) Embedding-Vektor für den Untereintrag.
* `ontology`: (Objekt) Ontologische Modellierung mit folgenden Feldern:
  * `explanation`: (String) Beschreibung des Modellierungsprozesses.
  * `tbox`: (String) TBOX-Definition (Klassen, Eigenschaften, Hierarchien).
  * `abox`: (String) ABOX-Instanziierung (konkrete Individuen und Relationen).
* `competency_questions`: (Liste von Strings) Fragen zur Evaluation der Ontologie anhand des Regests.
* `annotation_guideline_delta`: (Objekt) Dokumentiert Änderungen an den Annotationsrichtlinien:
  * `version`: (String) Version der Richtlinie.
  * `changes_summary`: (String) Zusammenfassung der Änderungen.

## Voraussetzungen

* Python 3.10+
* Docker (empfohlen für den Betrieb in einer VM / Deployment)
* Git (zum Klonen des Repositories)
* Node.js (inklusive npm) 23.11.0

## Setup

Das Frontend kann eigenständig geladen werden; es empfiehlt sich jedoch, es zusammen mit dem Backend zu starten. Dazu sollten zwei separate Terminals geöffnet werden. Zuerst müssen allerdings die notwendigen Dependencies installiert werden:

1. **Repository klonen:**
    ```bash
    git clone <repository_url>
    cd regest_projekt
    ```

2. **Virtuelle Umgebung erstellen (empfohlen):**
    ```bash
    python -m venv venv
    # Windows:
    venv\Scripts\activate
    # Linux/macOS:
    source venv/bin/activate
    ```

3. **Abhängigkeiten für das Backend installieren:**
    ```bash
    pip install -r requirements.txt
    cd backend
    ```

4. **Abhängigkeiten für das Frontend installieren:**
    ```bash
    cd ../frontend
    npm install
    ```
5. **Environment Variablen `(.env)`**
  Create a file named .env in your project's root directory (next to README.md) and populate it with the following content. Replace the placeholder values with your actual MongoDB connection URI and a strong secret key.

  ```bash
  MONGO_URI="mongodb://user:password@host:port/databaseName"
  JWT_SECRET_KEY="your_very_strong_and_secret_jwt_key_here"

  # Collection names (can be customized if needed, but defaults are used in the code)
  MONGO_DB="UserData"
  USER_COLLECTION="flask_mongo"
  RG_RAW_COLLECTION="RG_raw"
  ANNOTATION_COLLECTION="annotated"
  ONTOLOGIES_COLLECTION="ontologies"
  ```

  - `MONGO_URI`: Your MongoDB connection string. For example:
    - Local: `mongodb://localhost:27017`
  - `JWT_SECRET_KEY`: A long, random string. This is crucial for securing your JWT tokens.

## Database Collections

This backend manages the following MongoDB collections:

  - `flask_mongo`: Stores user-specific data, including username, email, hashed password, chat history with assistants, and links to created ontologies and annotations.

  - `RG_raw`: Contains the raw Regest entries from the Repertorium Germanicum. Each entry includes an `id`, `header`, and `subentries`.

  - `annotated`: Stores single regestas that have been annotated. Entries include `version`, `regest_id` (linking to `RG_raw`), `header_entities`, `subentry_entities`, a link to an `ontology` snippet, and the `annotator_id` (linking to `flask_mongo`).

  - `ontologies`: Manages ontology snippets. Each entry contains a `regest_id` (linking to `RG_raw`), `explanation`, `ABox` (assertional box), `TBox` (terminological box), `creator_id` (linking to `flask_mongo`), and an optional `version`.

## Anwendung starten

Öffne zwei Terminals, im einem wird das backend und im anderen das frontend gestartet:

**1. Backend starten**
```bash
cd /path/to/regest_projekt/backend
python app.py
```

**2. Frontend starten**
```bash
cd /path/to/regest_projekt/frontend
npm start
```
Das Frontend ist i.d.R. unter `http://localhost:3000` erreichbar, das Backend unter `http://localhost:5000`.

## Benutzung des Web-Interfaces

1.  **Aufklappmenü:** Zeigt die Liste der vorhandenen Regest-IDs und einen Button zum Hinzufügen neuer Regesten.
2.  **Neues Regest:** Gib eine eindeutige ID und den Rohtext ein.
3.  **Detailansicht:** Klicke auf eine Regest-ID in der Liste. Hier können die verschiedenen Datenabschnitte (Rohtext, Annotationen, Ontologie-Delta, CQs, ...) eingesehen und bearbeitet werden. Verwende die Formulare und Buttons in den jeweiligen Abschnitten.
4.  **Speichern:** Änderungen werden über die entsprechenden Buttons automatisch übernommen.
5.  **Feedback:** Nach dem Speichern von Ontologie-Änderungen erscheint ggf. oben eine gelbe Warnmeldung, die auf potenziell betroffene andere Regesten hinweist.
6.  **Dateiansicht:** Links zu den vollen Guideline-/Ontology-Dateien öffnen diese zur Ansicht in einem neuen Fenster.
7.  **Externe Tools:** Über entsprechende Buttons kann zu anderer Projekten navigiert werden (z. B. zum Erstellen von Annotationen und Ontologie-Komponenten).

## Mögliche Erweiterungen

* Implementierung einer Datenbank-Anbindung (z.B. SQLite, PostgreSQL).
* Ausbau der Formulare für komfortablere Eingabe (z.B. spezielle Widgets für Annotationen, Autovervollständigung).
* Direkte Integration mit Annotationstools (z.B. Upload/Parsing von Inception-Exporten).
* Verbessertes UI/UX (z.B. durch JavaScript für dynamische Elemente).
* Implementierung von Nutzerauthentifizierung und Berechtigungen.
* Robustere Ontologie-Verarbeitung (z.B. mit `rdflib` zum Parsen und Validieren).

## Häufige Probleme & Hinweise
* npm-Fehler oder unerwartetes Verhalten beim Start des Frontends?
  * Stelle sicher, dass `Node.js` korrekt installiert ist (`node -v`, `npm -v`) 
  * Lösche ggf. den `node_modules/` Ordner und führe `npm install ` erneut aus
  * Optional: Aktualisisere veraltete Pakete mit `npm update` aber prüfe dabei auf mögliche Breaking Changes