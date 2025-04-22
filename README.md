# Regest Management System (Web Interface Prototyp)

Dieses Projekt stellt ein Web-Interface zur Verwaltung von historischen Regesten und den dazugehörigen Metadaten bereit. Es ermöglicht das Anlegen, Anzeigen und Bearbeiten von Regesten, Annotationen, Ontologie-Änderungen (Deltas), Competency Questions und SPO-Tripeln über eine im Browser zugängliche Oberfläche. Zum aktuellen Stand ist das Web-Interface nur ein Prototyp zur Analyse der nötigen Funktionalitäten. Ein minimales Backend ist bereits implementiert, es dient aktuell allerdings lediglich dazu um mit Testdaten zu interagieren und bietet noch keine echte Funktionalität

## Setup
Das Frontend kann eigenständig geladen werden; es empfiehlt sich jedoch es zusammen mit dem Backend zu starten. Dazu sollten zunächst zwei seperate Terminals geöffnet werden.

### Backend setup
Navigiere im ersten Terminal zum `backend` Ordner und installiere die requirements:
```bash
cd /path/to/datamodel-workflow/backend
```
Es empfiehlt sich vorher eine virtuelle Umgebung anzulegen:
```bash
python -m venv venv
source venv/bin/activate
```

Nun können die requirements installiert werden:
```bash
pip install -r requirements.txt
```

Der backend service wird gestartet mit: 
```bash
python app.py
```

### Frontend setup
Navigiere im zweiten Terminal zum `frontend` Ordner und installiere dort den Node Package Manager mit allen benötigten Packages:
```bash
cd /path/to/datamodel-workflow/frontend
npm install
```

Der frontend service wird gestartet mit:
```bash
npm start
```
