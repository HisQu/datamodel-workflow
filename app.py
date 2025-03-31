import os
import json
from flask import Flask, render_template, request, redirect, url_for, flash, abort, send_from_directory
# Stelle sicher, dass der src-Pfad korrekt ist (wie in main.py gelöst)
import sys
project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.data_manager import load_data, save_data, add_regest_data, get_regest, DATA_FILE_PATH
from src.feedback_system import check_tbox_impact # Wird für Feedback nach Update benötigt

app = Flask(__name__)
app.secret_key = os.urandom(24) # Wichtig für flash messages

DATA_DIR = os.path.join(project_root, 'data')
GUIDELINES_DIR = os.path.join(DATA_DIR, 'annotation_guidelines')
ONTOLOGY_DIR = os.path.join(DATA_DIR, 'ontology')


# --- Hilfsfunktionen ---
def get_available_files(directory):
    """Listet verfügbare Dateien in einem Verzeichnis auf."""
    if not os.path.isdir(directory):
        return []
    return [f for f in os.listdir(directory) if os.path.isfile(os.path.join(directory, f))]

# --- Routen ---

@app.route('/')
def index():
    """Startseite: Liste aller Regesten."""
    all_data = load_data()
    regest_ids = sorted(all_data.keys())
    return render_template('index.html', regest_ids=regest_ids)

@app.route('/regest/new', methods=['GET', 'POST'])
def add_new_regest():
    """Seite zum Hinzufügen eines neuen Regests."""
    if request.method == 'POST':
        regest_id = request.form.get('regest_id', '').strip()
        raw_text = request.form.get('raw_text', '')

        if not regest_id:
            flash('Regest-ID darf nicht leer sein!', 'error')
            return render_template('add_regest.html', raw_text=raw_text) # ID fehlt, Form erneut anzeigen

        all_data = load_data()
        if regest_id in all_data:
            flash(f'Regest-ID "{regest_id}" existiert bereits!', 'error')
            return render_template('add_regest.html', regest_id=regest_id, raw_text=raw_text) # ID existiert, Form erneut anzeigen

        new_regest_data = {"raw_text": raw_text} # Nur Rohtext initial
        all_data, _ = add_regest_data(regest_id, new_regest_data, all_data)
        save_data(all_data)
        flash(f'Regest "{regest_id}" erfolgreich hinzugefügt.', 'success')
        return redirect(url_for('regest_detail', regest_id=regest_id)) # Zur Detailseite weiterleiten

    return render_template('add_regest.html')


@app.route('/regest/<regest_id>')
def regest_detail(regest_id):
    """Detailansicht für ein spezifisches Regest."""
    all_data = load_data()
    regest_data = get_regest(regest_id, all_data)
    if not regest_data:
        abort(404) # Regest nicht gefunden

    # Hole Listen der verfügbaren Guidelines/Ontologien für Dropdowns o.ä.
    available_guidelines = get_available_files(GUIDELINES_DIR)
    available_ontologies = get_available_files(ONTOLOGY_DIR)

    return render_template('regest_detail.html',
                           regest_id=regest_id,
                           regest_data=regest_data,
                           available_guidelines=available_guidelines,
                           available_ontologies=available_ontologies)


@app.route('/regest/<regest_id>/update', methods=['POST'])
def update_regest(regest_id):
    """Verarbeitet Updates aus der Detailansicht."""
    all_data = load_data()
    if regest_id not in all_data:
        abort(404)

    # Daten aus dem Formular sammeln (Beispiele)
    data_to_update = {}
    potential_feedback_needed = False

    # Beispiel: Rohtext aktualisieren
    if 'raw_text' in request.form:
         data_to_update['raw_text'] = request.form['raw_text']

    # Beispiel: Competency Question hinzufügen
    if 'new_cq' in request.form and request.form['new_cq'].strip():
        cq_list = all_data[regest_id].get('competency_questions', [])
        cq_list.append(request.form['new_cq'].strip())
        data_to_update['competency_questions'] = list(set(cq_list)) # Dopplungen vermeiden

    # Beispiel: Ontologie-Delta aktualisieren
    if 'ontology_version' in request.form:
         affected_elements_str = request.form.get('ontology_affected_elements', '')
         affected_elements = [elem.strip() for elem in affected_elements_str.split(',') if elem.strip()]
         data_to_update['ontology_tbox_delta'] = {
             "version": request.form.get('ontology_version'),
             "changes_summary": request.form.get('ontology_changes_summary', ''),
             "affected_classes_properties": affected_elements
         }
         potential_feedback_needed = True # Signalisiert, dass Feedback geprüft werden soll

    # HIER: Logik für Annotationen, SPOs etc. hinzufügen, ähnlich wie oben

    # Daten hinzufügen/aktualisieren und Feedback prüfen
    if data_to_update:
        all_data, affected_ids = add_regest_data(regest_id, data_to_update, all_data)
        save_data(all_data)
        flash(f'Regest "{regest_id}" aktualisiert.', 'success')

        # Feedback anzeigen, wenn nötig
        if potential_feedback_needed and affected_ids:
             affected_elements_info = data_to_update.get('ontology_tbox_delta', {}).get('affected_classes_properties', [])
             flash(f"FEEDBACK: Die TBox-Änderungen (betr.: {', '.join(affected_elements_info)}) könnten Auswirkungen auf folgende Regesten haben: {', '.join(affected_ids)}. Bitte prüfen!", 'warning')

    return redirect(url_for('regest_detail', regest_id=regest_id))


# --- Routen zum Anzeigen von Guideline/Ontology-Dateien ---

@app.route('/guidelines/<path:filename>')
def serve_guideline(filename):
    """Zeigt eine spezifische Guideline-Datei an."""
    try:
        # Sicherstellen, dass nur auf Dateien im erlaubten Verzeichnis zugegriffen wird
        return send_from_directory(GUIDELINES_DIR, filename, as_attachment=False)
    except FileNotFoundError:
        abort(404)

@app.route('/ontology/<path:filename>')
def serve_ontology(filename):
    """Zeigt eine spezifische Ontologie-Datei an."""
    try:
        # Sicherstellen, dass nur auf Dateien im erlaubten Verzeichnis zugegriffen wird
        return send_from_directory(ONTOLOGY_DIR, filename, as_attachment=False)
    except FileNotFoundError:
        abort(404)

# --- Hauptausführung ---
if __name__ == '__main__':
    # host='0.0.0.0' macht die App im Netzwerk erreichbar (wichtig für Docker/VM)
    # debug=True ist praktisch für die Entwicklung, im Produktivbetrieb deaktivieren!
    app.run(host='0.0.0.0', port=5000, debug=True)