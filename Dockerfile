# Start von einem offiziellen Python-Image
FROM python:3.9-slim

# Setze das Arbeitsverzeichnis im Container
WORKDIR /app

# Installiere Systemabhängigkeiten falls nötig (hier nicht, aber oft für z.B. DB-Treiber)
# RUN apt-get update && apt-get install -y --no-install-recommends some-package && rm -rf /var/lib/apt/lists/*

# Kopiere die requirements.txt Datei zuerst, um Docker Layer Caching zu nutzen
COPY requirements.txt .

# Installiere die Python-Abhängigkeiten
RUN pip install --no-cache-dir -r requirements.txt

# Kopiere den gesamten restlichen Anwendungscode in das Arbeitsverzeichnis
COPY . .

# Gib den Port an, auf dem die Flask-App laufen wird
EXPOSE 5000

# Definiere Umgebungsvariablen (optional, aber nützlich)
ENV FLASK_APP=app.py
# Setze auf 'development' für Debug-Modus
ENV FLASK_ENV=production

# Kommando zum Starten der Flask-Anwendung, wenn der Container startet
# Gunicorn ist ein robusterer WSGI-Server für Produktion als der eingebaute Flask-Server
# CMD ["gunicorn", "--bind", "0.0.0.0:5000", "app:app"]
# Für einfachere Entwicklung/Tests kann auch der Flask Development Server genutzt werden:
CMD ["flask", "run", "--host=0.0.0.0", "--port=5000"]