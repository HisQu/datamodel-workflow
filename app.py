# app.py

import os
import json
import sys
import yaml # Beibehalten für Guideline-Parsing, falls benötigt
from flask import Flask, render_template, request, redirect, url_for, flash, abort, send_from_directory, Response
# sys import für Pfad-Manipulation erstmal nicht mehr nötig für NER-assi
# import sys

# project_root = os.path.dirname(os.path.abspath(__file__)) # Bleibt nützlich

# NER-assi Import und Pfad-Logik entfernen
# ner_assi_module_path = ...
# if ner_assi_module_path not in sys.path: ...
# try: from ... import run_ner_pipeline_async ... except ImportError ...
# NER_AVAILABLE = False # Setzen wir erstmal hart auf False oder entfernen es ganz

from src.data_manager import load_data, save_data, add_regest_data, get_regest, DATA_FILE_PATH
from src.feedback_system import check_tbox_impact

app = Flask(__name__)
app.secret_key = os.urandom(24)

# --- Konfiguration (Pfade bleiben gleich) ---
project_root = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(project_root, 'data')
GUIDELINES_DIR = os.path.join(DATA_DIR, 'annotation_guidelines')
ONTOLOGY_DIR = os.path.join(DATA_DIR, 'ontology')
# NER_OUTPUT_DIR wird jetzt nicht mehr direkt von app.py beschrieben
# NER_*_ABS Pfade werden nicht mehr benötigt

# --- Hilfsfunktionen ---
# get_available_files (wie gehabt)
def get_available_files(directory):
    """Listet verfügbare Dateien in einem Verzeichnis auf."""
    if not os.path.isdir(directory):
        return []
    # Nur YAML und OWL Dateien berücksichtigen für die Anzeige
    return [f for f in os.listdir(directory) if os.path.isfile(os.path.join(directory, f)) and (f.endswith('.yaml') or f.endswith('.owl'))]

# --- NEUE Hilfsfunktion zum Finden von Offsets (inspiriert von export_to_inception) ---
def find_entity_offsets(full_text: str, entities: list) -> list[dict]:
    """
    Versucht, die 'text_part' (exakten Textausschnitt) und Offsets für Entitäten zu finden.

    Args:
        full_text: Der komplette Text (Header + Subentries konkateniert).
        entities: Eine Liste von NER-Entitäten, z.B. [{"type": "Person", "value": "Petrus"}].

    Returns:
        Eine Liste von Entitäten im Format [{"value": "...", "text_part": "...", "type": "..."}],
        wobei 'text_part' der tatsächlich gefundene Text ist. Gibt Warnungen aus, wenn etwas nicht gefunden wird.
    """
    processed_entities = []
    current_offset = 0 # Um Mehrfachvorkommen zu finden
    last_found_end = -1 # Merkt sich das Ende der letzten gefundenen Entität

    # Sortiere Entitäten grob nach möglicher Reihenfolge (optional, kann helfen)
    # Hier nicht implementiert, Annahme: Reihenfolge aus NER ist ok

    for entity in entities:
        entity_value_to_find = entity.get("value")
        entity_type = entity.get("type")

        if not entity_value_to_find or not entity_type:
            print(f"Warnung: Ungültiger Entitätseintrag übersprungen: {entity}")
            continue

        found = False
        # Suche ab dem Ende der letzten gefundenen Entität, um Überlappungen/falsche Treffer zu reduzieren
        search_start = last_found_end + 1
        start_index = full_text.find(entity_value_to_find, search_start)

        if start_index != -1:
             # Gefunden ab `search_start`
             end_index = start_index + len(entity_value_to_find)
             processed_entities.append({
                 "value": entity_value_to_find, # Behalte Originalwert
                 "text_part": full_text[start_index:end_index], # Der exakte Text
                 "type": entity_type
             })
             last_found_end = start_index # Update für die nächste Suche
             found = True
        else:
             # Nicht gefunden ab `search_start`, versuche es ab Anfang des Textes (falls die Reihenfolge durcheinander ist)
             start_index_from_zero = full_text.find(entity_value_to_find)
             if start_index_from_zero != -1:
                   end_index = start_index_from_zero + len(entity_value_to_find)
                   processed_entities.append({
                       "value": entity_value_to_find,
                       "text_part": full_text[start_index_from_zero:end_index],
                       "type": entity_type
                   })
                   # Update last_found_end nicht unbedingt, da es die Reihenfolge stören könnte
                   found = True
                   print(f"Warnung: Entität '{entity_value_to_find}' abweichend von Reihenfolge gefunden.")
             # else: # Immer noch nicht gefunden
                 # print(f"Warnung: Entität '{entity_value_to_find}' nicht im Text gefunden: '{full_text[:100]}...'")


        # Alternative Suche (falls Wert leicht abweicht, z.B. Leerzeichen) - komplexer
        # ... hier könnte man Fuzzy Matching etc. einbauen ...

    # Sortiere die gefundenen Entitäten nach ihrer Startposition für eine logische Reihenfolge
    processed_entities.sort(key=lambda x: full_text.find(x["text_part"]))

    return processed_entities


# --- Routen ---

@app.route('/')
def index():
    # ... (wie gehabt) ...
    all_data = load_data()
    regest_ids = sorted(all_data.keys()) if all_data else []
    return render_template('index.html', regest_ids=regest_ids)


@app.route('/regest/new', methods=['GET', 'POST'])
def add_new_regest():
     # ... (wie gehabt) ...
     return render_template('add_regest.html')


@app.route('/regest/<regest_id>')
def regest_detail(regest_id):
    all_data = load_data()
    regest_data = get_regest(regest_id, all_data)
    if not regest_data:
        abort(404)

    available_guidelines = get_available_files(GUIDELINES_DIR)
    available_ontologies = get_available_files(ONTOLOGY_DIR)

    # NER_AVAILABLE wird nicht mehr benötigt oder kann immer False sein
    return render_template('regest_detail.html',
                           regest_id=regest_id,
                           regest_data=regest_data,
                           available_guidelines=available_guidelines,
                           available_ontologies=available_ontologies)


@app.route('/regest/<regest_id>/update', methods=['POST'])
def update_regest(regest_id):
     # ... (wie gehabt, Logik für CQs, TBox Delta etc.) ...
     all_data = load_data()
     if regest_id not in all_data:
         abort(404)

     data_to_update = {}
     potential_feedback_needed = False

     # Rohtext (Beispielhaft, falls editierbar gemacht)
     if 'raw_text' in request.form:
          data_to_update['raw_text'] = request.form['raw_text']

     # Annotation Guideline Delta
     if 'annotation_version' in request.form:
          data_to_update['annotation_guideline_delta'] = {
              "version": request.form.get('annotation_version'),
              "changes_summary": request.form.get('annotation_changes_summary', '')
          }

     # Ontology TBox Delta
     if 'ontology_version' in request.form:
         affected_elements_str = request.form.get('ontology_affected_elements', '')
         affected_elements = [elem.strip() for elem in affected_elements_str.split(',') if elem.strip()]
         data_to_update['ontology_tbox_delta'] = {
             "version": request.form.get('ontology_version'),
             "changes_summary": request.form.get('ontology_changes_summary', ''),
             "affected_classes_properties": affected_elements
         }
         potential_feedback_needed = True

     # Competency Question hinzufügen
     if 'new_cq' in request.form and request.form['new_cq'].strip():
         # Wichtig: Hier 'competency_questions' direkt aus all_data holen
         cq_list = all_data[regest_id].get('competency_questions', [])
         new_cq = request.form['new_cq'].strip()
         if new_cq not in cq_list: # Nur hinzufügen, wenn noch nicht vorhanden
              cq_list.append(new_cq)
         data_to_update['competency_questions'] = cq_list

     # SPO Triple hinzufügen (Beispiel)
     if ('spo_subject' in request.form and request.form['spo_subject'].strip() and
         'spo_predicate' in request.form and request.form['spo_predicate'].strip() and
         'spo_object' in request.form and request.form['spo_object'].strip()):
          spo_list = all_data[regest_id].get('spo_triples', [])
          new_triple = {
               "subject": request.form['spo_subject'].strip(),
               "predicate": request.form['spo_predicate'].strip(),
               "object": request.form['spo_object'].strip()
          }
          # Optional: Prüfen, ob Triple schon existiert
          if new_triple not in spo_list:
               spo_list.append(new_triple)
          data_to_update['spo_triples'] = spo_list


     # Daten speichern
     if data_to_update:
         all_data, affected_ids = add_regest_data(regest_id, data_to_update, all_data)
         save_data(all_data)
         flash(f'Regest "{regest_id}" aktualisiert.', 'success')

         if potential_feedback_needed and affected_ids:
             affected_elements_info = data_to_update.get('ontology_tbox_delta', {}).get('affected_classes_properties', [])
             flash(f"FEEDBACK: Die TBox-Änderungen könnten Auswirkungen auf folgende Regesten haben: {', '.join(affected_ids)}. Bitte prüfen!", 'warning')

     return redirect(url_for('regest_detail', regest_id=regest_id))


# --- NEUE Route zum Importieren von NER Ergebnissen ---
@app.route('/regest/<regest_id>/import_ner', methods=['POST'])
def import_ner_results(regest_id):
    all_data = load_data()
    regest_data_current = get_regest(regest_id, all_data)
    if not regest_data_current:
        abort(404)

    if 'ner_file' not in request.files:
        flash('Keine Datei für den Import ausgewählt.', 'error')
        return redirect(url_for('regest_detail', regest_id=regest_id))

    file = request.files['ner_file']
    if file.filename == '':
        flash('Keine Datei für den Import ausgewählt.', 'error')
        return redirect(url_for('regest_detail', regest_id=regest_id))

    if file and file.filename.endswith('.json'):
        try:
            # Lade JSON aus dem Upload
            ner_output_data = json.load(file.stream) # Liest direkt aus dem Stream

            # Finde den relevanten Eintrag in der hochgeladenen Datei
            # Annahme: Die Datei enthält eine Liste, und wir suchen den Eintrag mit der passenden ID
            ner_entry = None
            if isinstance(ner_output_data, list):
                 for item in ner_output_data:
                     if isinstance(item, dict) and item.get('id') == regest_id:
                         ner_entry = item
                         break
            elif isinstance(ner_output_data, dict) and ner_output_data.get('id') == regest_id:
                 # Falls die Datei nur einen einzelnen Eintrag enthält
                 ner_entry = ner_output_data

            if not ner_entry:
                 flash(f'Kein Eintrag mit ID {regest_id} in der hochgeladenen Datei gefunden.', 'error')
                 return redirect(url_for('regest_detail', regest_id=regest_id))

            # Extrahiere Entitäten aus Header und Subentries
            extracted_entities_raw = []
            if 'header' in ner_entry and isinstance(ner_entry['header'], dict):
                 extracted_entities_raw.extend(ner_entry['header'].get('entities', []))
            if 'subentries' in ner_entry and isinstance(ner_entry['subentries'], list):
                 for sub in ner_entry['subentries']:
                      if isinstance(sub, dict):
                           extracted_entities_raw.extend(sub.get('entities', []))

            # Baue den vollständigen Text zusammen, um Offsets zu finden
            full_text = regest_data_current.get('raw_text', '') # Nimm den Text aus unseren Daten
            # Alternativ: Baue Text aus NER-Datei zusammen (falls Rohtext dort aktuell ist)
            # header_text_ner = ner_entry.get('header', {}).get('text', '')
            # subentries_texts_ner = [sub.get('text', '') for sub in ner_entry.get('subentries', []) if isinstance(sub, dict)]
            # full_text = header_text_ner + " " + " ".join(subentries_texts_ner) # Füge Leerzeichen hinzu!

            if not full_text:
                 flash(f'Kein Rohtext für Regest {regest_id} vorhanden, um Offsets zu finden.', 'error')
                 return redirect(url_for('regest_detail', regest_id=regest_id))

            # Finde Offsets und 'text_part'
            processed_entities = find_entity_offsets(full_text, extracted_entities_raw)

            # Aktualisiere die Daten in regests_data.json
            update_payload = {"annotated_entities": processed_entities}
            all_data, _ = add_regest_data(regest_id, update_payload, all_data)
            save_data(all_data)

            flash(f'{len(processed_entities)} Annotationen erfolgreich aus Datei "{file.filename}" importiert und für Regest {regest_id} gespeichert.', 'success')

        except json.JSONDecodeError:
            flash('Fehler: Die hochgeladene Datei ist keine valide JSON-Datei.', 'error')
        except Exception as e:
            flash(f'Ein Fehler ist beim Importieren aufgetreten: {e}', 'error')
            # Optional: Detaillierteres Logging im Backend
            print(f"Error during NER import for {regest_id}: {e}", file=sys.stderr)


    else:
        flash('Fehler: Bitte eine JSON-Datei (.json) hochladen.', 'error')

    return redirect(url_for('regest_detail', regest_id=regest_id))


# --- Routen zum Anzeigen von Guideline/Ontology-Dateien (wie gehabt) ---
@app.route('/guidelines/<path:filename>')
def serve_guideline(filename):
     # ... (wie gehabt) ...
    # Stelle sicher, dass Pfade sicher sind (send_from_directory tut dies)
    if not filename.endswith('.yaml'): # Nur YAML erlauben
         abort(403)
    try:
        return send_from_directory(GUIDELINES_DIR, filename, as_attachment=False)
    except FileNotFoundError:
        abort(404)


@app.route('/ontology/<path:filename>')
def serve_ontology(filename):
     # ... (wie gehabt) ...
     if not filename.endswith('.owl'): # Nur OWL erlauben (oder andere Ontologieformate)
          abort(403)
     try:
        return send_from_directory(ONTOLOGY_DIR, filename, as_attachment=False)
     except FileNotFoundError:
        abort(404)

# --- Hauptausführung ---
if __name__ == '__main__':
    # debug=True für Entwicklung anlassen
    app.run(host='0.0.0.0', port=5000, debug=True)