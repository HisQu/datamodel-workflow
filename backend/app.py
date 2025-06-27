import asyncio
import base64
from typing import Dict
from flask import Flask, request, jsonify
import json
import os
import sys
import requests
from dotenv import load_dotenv

script_dir = os.path.dirname(__file__)
project_root = os.path.abspath(os.path.join(script_dir, ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src import RG_raw as rg_raw
from src import annotated
from src import ontologies
from src.database_connector import close_mongo_client, get_collection

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGEST_DIR = os.path.join(BASE_DIR, 'frontend', 'src', 'data', 'regest')

load_dotenv()

# GitHub API configuration
# This is my personal repository for demonstration purposes. later we should use the one from the project
GITHUB_API_URL = "https://api.github.com"
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
REPO_OWNER = "HisQu"  
REPO_NAME = "annotation_guidelines"  
FILE_PATH = "annotation_guidelines.md"  

# Local regest simulation
# ---------------------------------------------------------------
@app.route('/api/regests/update/<regest_id>', methods=['POST'])
def update_regest(regest_id):
    """Update an existing regest and save it to JSON file."""
    try:
        data = request.json
        
        # Create and load json
        filepath = os.path.join(REGEST_DIR, f"{regest_id}.json")
        if not os.path.exists(filepath):
            _create_new_regest(regest_id)
        with open(filepath, 'r', encoding='utf-8') as f:
            current_data: dict = json.load(f)
            
        # Regests are stored as lists in order to be consistant with the json schema (https://github.com/HisQu/regest-schema)
        # In reality they should only contain one regest (maybe adapt schema?)
        regest_content = current_data.get(regest_id, [])
        
        # Update all fields that are present in the given data
        if 'header' in data:
            regest_content['header']['text'] = data.get('header', regest_content['header']['text'])
            if 'entities' in data.get('header', {}):
                regest_content['header']['entities'] = data['header']['entities']

        if 'full_text' in data:
            regest_content['full_text'] = data['full_text']
            
        if 'subentries' in data:
            subentries = {}
            for i, subentry in enumerate(data.get('subentries', [])):
                if isinstance(subentry, dict):
                    subentry_obj = subentry.copy()
                    if 'entities' not in subentry_obj:
                        subentry_obj['entities'] = []
                    subentries[i+1] = subentry_obj
                # This is the case when the create button is pressed --> no entities given
                elif isinstance(subentry, str):
                    subentry_obj = {
                        "text": subentry,
                        "entities": []
                    }
                    subentries[i+1] = subentry_obj
            regest_content['subentries'] = subentries
                
        if 'ontology' in data:
            regest_content['ontology'] = data['ontology']
            
        if 'competency_questions' in data:
            regest_content['competency_questions'] = data['competency_questions']
            
        if 'annotation_guideline_delta' in data:
            regest_content['annotation_guideline_delta'] = data['annotation_guideline_delta']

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
        regest_data = {
            regest_id: { 
            "full_text": '',
            "header": {
                "text": '',
                "entities": []
            },
            "subentries": {},
            "ontology": {},
            "competency_questions": [],
            "annotation_guideline_delta": {}
        }}
        
        # Write to file
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(regest_data, f, indent=2, ensure_ascii=False)
        
        return jsonify({'success': True, 'message': f'Regest {regest_id} successfully created'}), 201
        
    except Exception as e:
        print(f"Error creating new regest: {e}", file=sys.stderr)
        return jsonify({'success': False, 'error': str(e)}), 500
# ---------------------------------------------------------------

# Fetch GitHub tags
# ---------------------------------------------------------------
@app.route('/api/github/tags', methods=['GET'])
def get_github_tags():
    """Get all available tags from the GitHub repository."""
    try:
        # provide pat for authentication and request answer in json format
        headers = {
            "Authorization": f"token {GITHUB_TOKEN}",
            "Accept": "application/vnd.github+json"
        }
        
        # Get all tags from the repository
        url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{REPO_NAME}/tags"
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        
        tags = response.json()
        # DEBUG
        json_object = json.dumps(tags, indent=2)
        with open("tags.json", "w") as outfile:
            outfile.write(json_object)

        # Extract tag names and return them
        tag_list = [{"name": tag["name"], "commit": tag["commit"]["sha"]} for tag in tags]
        
        return jsonify({
            'success': True, 
            'tags': tag_list
        }), 200
        
    except requests.RequestException as e:
        print(f"Error fetching GitHub tags: {e}", file=sys.stderr)
        return jsonify({
            'success': False, 
            'error': str(e)
        }), 500
    
@app.route('/api/github/file/<tag>', methods=['GET'])
def get_github_file(tag):
    """Get file content from a specific tag/version in the GitHub repository."""
    try:
        headers = {
            "Authorization": f"token {GITHUB_TOKEN}",
            "Accept": "application/vnd.github+json"
        }
        
        # First get the commit SHA for this tag
        url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{REPO_NAME}/git/refs/tags/{tag}"
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        tag_data = response.json()

        # DEBUG
        json_object = json.dumps(tag_data, indent=2)
        with open("tag_data.json", "w") as outfile:
            outfile.write(json_object)

        # This assumes the tag is lightweight which is always the case if the workflow is used to create it
        # Could throw an error if the tag is annotated
        commit_sha = tag_data["object"]["sha"]
        
        # Get the content of the file and make a query to the version via the commit sha
        file_url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{REPO_NAME}/contents/{FILE_PATH}?ref={commit_sha}"
        file_response = requests.get(file_url, headers=headers)
        file_response.raise_for_status()
        
        file_content = file_response.json()

        # DEBUG
        json_object = json.dumps(file_content, indent=2)
        with open("file_content.json", "w") as outfile:
            outfile.write(json_object)
        
        # GitHub API returns the content as base64 encoded
        content = base64.b64decode(file_content["content"]).decode('utf-8')
        
        return jsonify({
            'success': True, 
            'content': content,
            'version': tag,
            'commit_sha': commit_sha
        }), 200
        
    except requests.RequestException as e:
        print(f"Error fetching file from GitHub: {e}", file=sys.stderr)
        return jsonify({
            'success': False, 
            'error': str(e)
        }), 500
# ---------------------------------------------------------------

# Database related endpoints
# ---------------------------------------------------------------

# Debug endpoint to test database content
@app.route('/api/test/database', methods=['GET'])
def test_database_content():
    """Test endpoint to view database content."""
    async def _test_database():
        try:
            result = {}
            
            # Test raw regests
            raw_regest_test_id = "10300057"  
            raw_regest = await rg_raw.get_regest_raw_by_regest_id(raw_regest_test_id)
            result['raw_regest_example'] = raw_regest.model_dump() if raw_regest else None
            
            # Test annotated regests
            annotated_test_id = "10300643"
            annotated_regests = await annotated.get_annotated_regest_by_regest_id(annotated_test_id)
            result['annotated_regests_example'] = [r.model_dump() for r in annotated_regests]
            
            # Test ontologies
            ontology_regests = await ontologies.get_ontology_by_regest_id(annotated_test_id)
            result['ontology_regests_example'] = [r.model_dump() for r in ontology_regests]
            
            # Get all available IDs
            all_annotated_ids = await annotated.get_all_annotated_regest_ids()
            all_ontology_ids = await ontologies.get_all_ontologized_regest_ids()
            
            result['summary'] = {
                'total_annotated_regests': len(all_annotated_ids),
                'total_ontology_regests': len(all_ontology_ids),
                'annotated_ids': all_annotated_ids[:10],  # First 10 IDs
                'ontology_ids': all_ontology_ids[:10]     # First 10 IDs
            }
            
            await close_mongo_client()
            return result
            
        except Exception as e:
            print(f"Error testing database: {e}", file=sys.stderr)
            await close_mongo_client()
            raise e
    
    try:
        result = asyncio.run(_test_database())
        return jsonify({
            'success': True,
            'data': result
        }), 200
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# Debug endpoint to get all regests
@app.route('/api/regests/raw/<regest_id>', methods=['GET'])
def get_raw_regest(regest_id):
    """Get a specific raw regest from the database."""
    async def _get_raw_regest():
        try:
            raw_regest = await rg_raw.get_regest_raw_by_regest_id(regest_id)
            await close_mongo_client()
            return raw_regest
        except Exception as e:
            await close_mongo_client()
            raise e
    
    try:
        raw_regest = asyncio.run(_get_raw_regest())
        
        if raw_regest:
            return jsonify({
                'success': True,
                'regest': raw_regest.model_dump()
            }), 200
        else:
            return jsonify({
                'success': False,
                'error': f'Raw regest with ID {regest_id} not found'
            }), 404
            
    except Exception as e:
        print(f"Error fetching raw regest: {e}", file=sys.stderr)
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
    
# Fetch all regests 
@app.route('/api/regests', methods=['GET'])
def get_all_retests():
    """Get all regests with their associated data"""
    async def _get_all_regests():
        try: 
            result = {
                'raw_regests': [],
                'annotated_regests': [],
                'ontology_regests': []
            }
            # Get all raw regests
            collection = await get_collection("UserData", "RG_raw")
            all_entries = collection.find({})
            async for doc in all_entries:
                doc['_id'] = str(doc['_id']) # convert mongodbid to string for serialisatzion
                result['raw_regests'].append(doc)

            # Get all annotated regests
            annotated_collection = await get_collection("UserData", "annotated")
            all_annotated = annotated_collection.find({})
            async for doc in all_annotated:
                doc['_id'] = str(doc['_id'])
                result['annotated_regests'].append(doc)
            
            # Get all ontology regests
            ontology_collection = await get_collection("UserData", "ontologies")
            all_ontology = ontology_collection.find({})
            async for doc in all_ontology:
                doc['_id'] = str(doc['_id'])  
                result['ontology_regests'].append(doc)

            await close_mongo_client()
            return result
        
        except Exception as e:
            print(f"Error fetching all regests: {e}")
            await close_mongo_client()
            raise e
    
    try: 
        result = asyncio.run(_get_all_regests())
        return jsonify({
            'success': True,
            'data': result
        }), 200
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/regests/<regest_type>/<regest_id>', methods=["GET"])
def get_single_regest(regest_type, regest_id):
    """
    Get a regest by its type and id
    
    Args:
        regest_type (str): Type of regest - "raw", "annotated" or "ontology"
        regest_id (str): ID of the regest to fetch
    """

    async def _get_single_regest():
        try:
            if regest_type == "raw": 
                raw_regest = await rg_raw.get_regest_raw_by_regest_id(regest_id)
                if raw_regest:
                    await close_mongo_client()
                    return {
                        "type": "raw",
                        "data": raw_regest.model_dump()
                    }
            elif regest_type == "annotated":
                annotated_regest = await annotated.get_annotated_regest_by_regest_id(regest_id)
                if annotated_regest:
                    await close_mongo_client()
                    return {
                        'type': 'annotated',
                        'data': [regest.model_dump() for regest in annotated_regest]
                    }
            elif regest_type == 'ontology':
                ontology_regests = await ontologies.get_ontology_by_regest_id(regest_id)
                if ontology_regests:
                    await close_mongo_client()
                    return {
                        'type': 'ontology',
                        'data': [regest.model_dump() for regest in ontology_regests]
                    }
            else:
                await close_mongo_client()
                raise ValueError(f"Invalid regest_type '{regest_type}'. Must be 'raw', 'annotated', or 'ontology'")
            
            # no data found
            await close_mongo_client()
            return None
        
        except Exception as e:
            print(f"Error fetching {regest_type} regest {regest_id}: {e}", file=sys.stderr)
            await close_mongo_client()
            raise e
    
    try:
        result = asyncio.run(_get_single_regest())
        if result:
            return jsonify({
                'success': True,
                'regest_type': result["type"],
                'data': result["data"],
            }), 200
        else:
            return jsonify({
                'success': False,
                'error': f'{regest_type.capitalize()} regest with ID {regest_id} not found'
            }), 404
        
    except ValueError as ve:
        return jsonify({
            'success': False,
            'error': str(ve)
        }), 400
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# Probably better: get regest by MongoDB-ID without the need of the type

if __name__ == "__main__":
    # Create the data directory if it doesn't exist
    os.makedirs(REGEST_DIR, exist_ok=True)
    print(f"Storage directory: {REGEST_DIR}")

    if not GITHUB_TOKEN:
        print("Warning: GITHUB_TOKEN is not set. GitHub API calls will not work.", file=sys.stderr)

    app.run(debug=True, threaded=True) 