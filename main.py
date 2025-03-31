import sys
import os
import json # json import hinzugefügt, falls direkt benötigt wird

# --- Workaround für Windows/direkte Skriptausführung ---
# Füge das Projekt-Hauptverzeichnis zum Python-Pfad hinzu,
# damit der Import von 'src.*' funktioniert, wenn das Skript direkt ausgeführt wird.
project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)
# --- Ende Workaround ---

# Jetzt sollten die Imports funktionieren
from src.data_manager import load_data, save_data, add_regest_data, DATA_FILE_PATH

def main():
    # 1. Daten laden
    all_data = load_data()
    print(f"Daten geladen. {len(all_data)} Regesten gefunden.")
    # print("Geladene Daten:", json.dumps(all_data, indent=2, ensure_ascii=False)) # Zum Debuggen

    # --- Beispiel: Neues Regest teilweise hinzufügen ---
    regest_id_neu = "regest_003"
    neue_daten_teil1 = {
        "raw_text": "Text für das neue Regest 003.",
        "competency_questions": ["Was passierte in Regest 003?"]
    }
    all_data, affected_ids = add_regest_data(regest_id_neu, neue_daten_teil1, all_data)
    print(f"\nRegest {regest_id_neu} hinzugefügt (Teil 1).")
    if affected_ids:
         print(f"WARNUNG: Änderungen könnten Auswirkungen auf Regesten haben: {', '.join(affected_ids)}")

    # --- Beispiel: Annotationen und SPO-Tripel zu bestehendem Regest hinzufügen ---
    regest_id_update = "regest_003" # Das gerade erstellte
    update_daten = {
       "annotated_entities": [
           {"value": "PersonB", "text_part": "König Karl"}
       ],
       "annotation_guideline_delta": {
           "version": "v2",
           "changes_summary": "Annotiert nach Update auf v2."
       },
       "spo_triples": [
           {"subject": "PersonB", "predicate": "rdf:type", "object": "Person"} # Annahme: Klasse 'Person' existiert
       ]
    }
    all_data, affected_ids = add_regest_data(regest_id_update, update_daten, all_data)
    print(f"\nDaten für Regest {regest_id_update} aktualisiert.")
    if affected_ids:
         print(f"WARNUNG: Änderungen könnten Auswirkungen auf Regesten haben: {', '.join(affected_ids)}")


    # --- Beispiel: Ontologie-Delta hinzufügen mit Feedback ---
    # Füge zuerst ein Regest hinzu, das potenziell betroffen sein könnte
    regest_id_vorher = "regest_001"
    daten_vorher = {
        "raw_text": "Text des ersten Regests...",
        "annotated_entities": [
            {"value": "PersonA", "text_part": "Graf Heinrich"},
            {"value": "OrtX", "text_part": "Dorf Y"}
        ],
        "annotation_guideline_delta": { "version": "v1", "changes_summary": "Erstannotation nach Richtlinie v1." },
        "ontology_tbox_delta": { "version": "v1", "changes_summary": "Initial TBox v1 verwendet.", "affected_classes_properties": ["Person", "Ort", "hatWohnsitzIn"] },
        "competency_questions": [ "Welche Personen werden im Regest genannt?", "Wo wohnten die genannten Personen?" ],
        "spo_triples": [
            {"subject": "PersonA", "predicate": "rdf:type", "object": "Person"}, # Dieses Triple nutzt 'Person'
            {"subject": "OrtX", "predicate": "rdf:type", "object": "Ort"},
            {"subject": "PersonA", "predicate": "hatWohnsitzIn", "object": "OrtX"}
        ]
    }
    # Stelle sicher, dass regest_001 existiert (falls die JSON-Datei leer war)
    if regest_id_vorher not in all_data:
        all_data, _ = add_regest_data(regest_id_vorher, daten_vorher, all_data)
        print(f"\nRegest {regest_id_vorher} zur Demonstration hinzugefügt.")


    # Nun füge das neue Regest mit dem Ontologie-Delta hinzu
    regest_id_ont_delta = "regest_004"
    ontologie_daten = {
        "raw_text": "Regest 004 behandelt neue Konzepte und ändert 'Person'.",
        "ontology_tbox_delta": {
            "version": "v2",
            "changes_summary": "Neue Klasse 'Vertrag' und Property 'hatVertragspartner' hinzugefügt. Klasse 'Person' modifiziert.",
            "affected_classes_properties": ["Vertrag", "hatVertragspartner", "Person"] # 'Person' ist der Trigger für das Feedback zu regest_001
        },
         "spo_triples": [
            {"subject": "Vertrag123", "predicate": "rdf:type", "object": "Vertrag"},
            {"subject": "Vertrag123", "predicate": "hatVertragspartner", "object": "PersonB"} # PersonB aus regest_003
        ]
    }
    all_data, affected_ids = add_regest_data(regest_id_ont_delta, ontologie_daten, all_data)
    print(f"\nRegest {regest_id_ont_delta} mit Ontologie-Delta hinzugefügt.")
    if affected_ids:
         print(f"\nFEEDBACK: Folgende Regesten könnten von den TBox-Änderungen (betroffene Elemente: {ontologie_daten['ontology_tbox_delta']['affected_classes_properties']}) betroffen sein und sollten überprüft werden: {', '.join(affected_ids)}")
         # Hier könnte der Nutzer dann aufgefordert werden, diese Regesten zu verifizieren.


    # 4. Daten speichern
    save_data(all_data)
    print(f"\nAlle Daten in {DATA_FILE_PATH} gespeichert.")
    # print("\nGespeicherte Daten:", json.dumps(all_data, indent=2, ensure_ascii=False)) # Zum Debuggen

if __name__ == "__main__":
    main()

# Alternativer Aufruf (oft 'korrekter' in Python-Projekten):
# 1. Navigiere im Terminal in das Verzeichnis *über* 'regest_projekt'.
# 2. Führe aus: python -m regest_projekt.main
# In diesem Fall ist der sys.path-Workaround oben nicht nötig.