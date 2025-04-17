from typing import Dict
from flask import Flask, request, jsonify
import json
import os
import sys

app = Flask(__name__)

# Get the absolute path to the project root
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGEST_DIR = os.path.join(BASE_DIR, 'frontend', 'src', 'data', 'regest')

@app.route('/api/regests/create', methods=['POST'])
def create_regest():
    """Create a new regest and save it as JSON file."""
    try:
        data = request.json
        
        os.makedirs(REGEST_DIR, exist_ok=True)
        print(f"Subentries: {data.get('subentries', [])}")

        subentries = []
        for i, subentry in enumerate(data.get('subentries', [])):
            subentry_part = {
                "id": f"{i+1}",
                "text": subentry,
                "entities": []
            }
            subentries.append(subentry_part)
        
        regest_data = [{
            "id": data.get('id', ''),
            "full_text": data.get('full_text', ''),
            "header": {
                "text": data.get('header', ''),
                "entities": []
            },
            "subentries": subentries,
        }]
        
        # Save as individual JSON file
        filepath = os.path.join(REGEST_DIR, f"{data.get('id', '')}.json")
        
        # DEBUG
        print(f"Writing to: {filepath}")
        print(f"Directory exists: {os.path.exists(os.path.dirname(filepath))}")
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(regest_data, f, indent=2, ensure_ascii=False)
        
        return
        
    except Exception as e:
        print(f"Error creating regest: {e}", file=sys.stderr)
        return jsonify({'success': False, 'error': str(e)}), 500

if __name__ == "__main__":
    # Create the data directory if it doesn't exist
    os.makedirs(REGEST_DIR, exist_ok=True)
    print(f"Storage directory: {REGEST_DIR}")
    app.run(debug=True)