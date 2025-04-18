from typing import Dict
from flask import Flask, request, jsonify
import json
import os
import sys

app = Flask(__name__)

# Get the absolute path to the project root
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGEST_DIR = os.path.join(BASE_DIR, 'frontend', 'src', 'data', 'regest')

# This will throw an error if the regests name is not <id>.json where <id> is the first field of the JSON
@app.route('/api/regests/update/<regest_id>', methods=['POST'])
def update_regest(regest_id):
    """Update an existing regest and save it to JSON file."""
    try:
        data = request.json
        
        filepath = os.path.join(REGEST_DIR, f"{regest_id}.json")
        if not os.path.exists(filepath):
            _create_new_regest(regest_id)
        
        with open(filepath, 'r', encoding='utf-8') as f:
            current_data = json.load(f)
            
        # Regests are stored as lists in order to be consistant with the json schema (https://github.com/HisQu/regest-schema)
        # In reality they should only contain one regest (maybe adapt schema?)
        regest = current_data[0]
        
        # Update all fields that are present in the given data
        if 'header' in data:
            regest['header']['text'] = data.get('header', regest['header']['text'])
            if 'entities' in data.get('header', {}):
                regest['header']['entities'] = data['header']['entities']

        if 'full_text' in data:
            regest['full_text'] = data['full_text']
            
        if 'subentries' in data:
            subentries = []
            for i, subentry in enumerate(data.get('subentries', [])):
                if isinstance(subentry, dict):
                    # They should always have an id but we safety check just in case
                    subentry_obj = subentry.copy()
                    if 'id' not in subentry_obj:
                        subentry_obj['id'] = f"{i+1}"
                    if 'entities' not in subentry_obj:
                        subentry_obj['entities'] = []
                    subentries.append(subentry_obj)
                elif isinstance(subentry, str):
                    # If we just have text
                    subentry_obj = {
                        "id": f"{i+1}",
                        "text": subentry,
                        "entities": []
                    }
                    subentries.append(subentry_obj)
            regest['subentries'] = subentries
                
        if 'ontology' in data:
            regest['ontology'] = data['ontology']
            
        if 'competency_questions' in data:
            regest['competency_questions'] = data['competency_questions']
            
        if 'annotation_guideline_delta' in data:
            regest['annotation_guideline_delta'] = data['annotation_guideline_delta']

        # Write updated data back to file
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(current_data, f, indent=2, ensure_ascii=False)
        
        return jsonify({'success': True, 'message': f'Regest {regest_id} successfully updated'}), 200
        
    except Exception as e:
        print(f"Error updating regest: {e}", file=sys.stderr)
        return jsonify({'success': False, 'error': str(e)}), 500


def _create_new_regest(regest_id):
    """Helperfunction to create a new regest with the given id."""
    try:
        filepath = os.path.join(REGEST_DIR, f"{regest_id}.json")
        if os.path.exists(filepath):
            return jsonify({'success': False, 'error': f'Regest {regest_id} already exists'}), 400
        
        # Create an empty regest structure
        regest_data = [{
            "id": regest_id,
            "full_text": '',
            "header": {
                "text": '',
                "entities": []
            },
            "subentries": [],
            "ontology": {},
            "competency_questions": [],
            "annotation_guideline_delta": {}
        }]
        
        # Write to file
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(regest_data, f, indent=2, ensure_ascii=False)
        
        return jsonify({'success': True, 'message': f'Regest {regest_id} successfully created'}), 201
        
    except Exception as e:
        print(f"Error creating new regest: {e}", file=sys.stderr)
        return jsonify({'success': False, 'error': str(e)}), 500

if __name__ == "__main__":
    # Create the data directory if it doesn't exist
    os.makedirs(REGEST_DIR, exist_ok=True)
    print(f"Storage directory: {REGEST_DIR}")
    app.run(debug=True)