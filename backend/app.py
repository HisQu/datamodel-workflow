import asyncio
import base64
from typing import Dict, Optional
import json
import os
import sys
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import requests
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

script_dir = os.path.dirname(__file__)
project_root = os.path.abspath(os.path.join(script_dir, ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src import RG_raw as rg_raw
from src import annotated
from src import ontologies
from src.database_connector import close_mongo_client, get_collection

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # React dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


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


# Pydantic models for request/response validation
class RegestUpdate(BaseModel):
    header: Optional[Dict] = None
    full_text: Optional[str] = None
    subentries: Optional[Dict] = None
    ontology: Optional[Dict] = None
    competency_questions: Optional[list] = None
    annotation_guideline_delta: Optional[Dict] = None

class RegestMetadata(BaseModel):
    id: str
    type: str  # 'raw', 'annotated', or 'ontology'
    version: Optional[str] = None
    has_conflicts: bool = False
    annotation_count: int = 0
    latest_version: Optional[str] = None

class PaginatedResponse(BaseModel):
    items: list[RegestMetadata]
    total: int
    page: int
    page_size: int
    has_next: bool

# Local regest simulation
# ---------------------------------------------------------------
@app.post('/api/regests/update/{regest_id}')
async def update_regest(regest_id: str, data: RegestUpdate):
    """Update an existing regest and save it to JSON file."""
    try:
        filepath = os.path.join(REGEST_DIR, f"{regest_id}.json")
        if not os.path.exists(filepath):
            await _create_new_regest(regest_id)

        with open(filepath, 'r', encoding='utf-8') as f:
            current_data: dict = json.load(f)
            
        # Regests are stored as lists in order to be consistant with the json schema (https://github.com/HisQu/regest-schema)
        # In reality they should only contain one regest (maybe adapt schema?)
        regest_content = current_data.get(regest_id, [])
        
        # Update all fields that are present in the given data
        if data.header:
            regest_content['header']['text'] = data.header.get('header', regest_content['header']['text'])
            if 'entities' in data.header:
                regest_content['header']['entities'] = data.header['entities']

        if data.full_text is not None:
            regest_content['full_text'] = data.full_text
            
        if data.subentries:
            subentries = {}
            for i, subentry in enumerate(data.subentries):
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
                
        if data.ontology:
            regest_content['ontology'] = data.ontology
            
        if data.competency_questions:
            regest_content['competency_questions'] = data.competency_questions
            
        if data.annotation_guideline_delta:
            regest_content['annotation_guideline_delta'] = data.annotation_guideline_delta
        # Write updated data back to file
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(current_data, f, indent=2, ensure_ascii=False)
        
        return JSONResponse(content={
            'success': True, 
            'message': f'Regest {regest_id} successfully updated'
        })
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

def _create_new_regest(regest_id):
    """Helperfunction to create a new regest with the given id."""
    try:
        filepath = os.path.join(REGEST_DIR, f"{regest_id}.json")
        if os.path.exists(filepath):
            raise HTTPException(
                status_code=400, 
                detail=f'Regest {regest_id} already exists'
        )
        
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
        
        return JSONResponse(content={
            'success': True, 
            'message': f'Regest {regest_id} successfully created'
        })
    
    except Exception as e:
        print(f"Error creating new regest: {e}", file=sys.stderr)
        raise HTTPException(status_code=500, detail=str(e))
        
# ---------------------------------------------------------------

# Fetch GitHub tags
# ---------------------------------------------------------------
@app.get('/api/github/tags')
async def get_github_tags():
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
        
        return {
            'success': True, 
            'tags': tag_list
        }
        
    except requests.RequestException as e:
        print(f"Error fetching GitHub tags: {e}", file=sys.stderr)
        raise HTTPException(status_code=500, detail=str(e))
    
@app.get('/api/github/file/{tag}')
async def get_github_file(tag):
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
        
        return {
            'success': True, 
            'content': content,
            'version': tag,
            'commit_sha': commit_sha
        }
        
    except requests.RequestException as e:
        print(f"Error fetching file from GitHub: {e}", file=sys.stderr)
        raise HTTPException(status_code=500, detail=str(e))
# ---------------------------------------------------------------

# Database related endpoints
# ---------------------------------------------------------------

# Debug endpoint to test database content
@app.get('/api/test/database')
async def test_database_content():
    """Test endpoint to view database content."""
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
        return {
            "success": True,
            "data": result
            }
        
    except Exception as e:
        print(f"Error testing database: {e}", file=sys.stderr)
        await close_mongo_client()
        raise HTTPException(status_code=500, detail=str(e))
    
# Fetch all regests with version handling
@app.get('/api/regests')
async def get_all_regests():
    """Get all regests with their associated data, handling multiple annotation versions."""
    try: 
        result = {
            'raw_regests': [],
            'annotated_regests': [],
            'ontology_regests': [],
            'combined_regests': {}  #combined view for frontend
        }
        
        # Get all raw regests
        raw_collection = await get_collection("UserData", "RG_raw")
        raw_cursor = raw_collection.find({})
        async for doc in raw_cursor:
            doc['_id'] = str(doc['_id'])
            result['raw_regests'].append(doc)
        
        # Get all annotated regests
        annotated_collection = await get_collection("UserData", "annotated")
        annotated_cursor = annotated_collection.find({})
        async for doc in annotated_cursor:
            doc['_id'] = str(doc['_id'])
            result['annotated_regests'].append(doc)
        
        # Get all ontology regests
        ontology_collection = await get_collection("UserData", "ontologies")
        ontology_cursor = ontology_collection.find({})
        async for doc in ontology_cursor:
            doc['_id'] = str(doc['_id'])
            result['ontology_regests'].append(doc)
        

        # Create combined view for frontend
        for raw_regest in result['raw_regests']:
            regest_id = raw_regest['id']
            
            # Get all annotations for this regest (can have multiple versions)
            regest_annotations = [ann for ann in result['annotated_regests'] if ann['regest_id'] == regest_id]
            
            if not regest_annotations:
                # Raw regest without annotations --> also without ontology since it is based on the annotated entities
                result['combined_regests'][f"{regest_id}_raw"] = {
                    "id": regest_id,
                    "type": "raw",
                    "version": None,
                    "regesta": {
                        "full_text": raw_regest.get('header', ''), # TODO: Add subentry text to fulltext
                        "header": {
                            "text": raw_regest.get('header', ''),
                            "entities": []
                        },
                        "subentries": {}
                    }
                }
                
                # Add subentries for raw regest
                if 'subentries' in raw_regest:
                    for i, subentry_text in enumerate(raw_regest['subentries']):
                        result['combined_regests'][f"{regest_id}_raw"]["regesta"]["subentries"][i+1] = {
                            "text": subentry_text,
                            "entities": []
                        }
            else:
                # For each annotation version, create a combined entry of regestid_versionid
                for annotation in regest_annotations:
                    version = annotation['version']
                    entry_key = f"{regest_id}_v{version}"
                    
                    # Start with annotated regesta
                    regesta_data = {
                        "full_text": raw_regest.get('header', ''),
                        "header": {
                            "text": raw_regest.get('header', ''),
                            "entities": annotation.get('header_entities', [])
                        },
                        "subentries": {},
                        "annotation_guideline_delta": {
                            "version": version,
                            "changes_summary": f"Annotation version {version}" # is this still a thing?
                        }
                    }

                    if 'competency_questions' in annotation:
                        regesta_data["competency_questions"] = annotation.get('competency_questions', [])
                    
                    # Add subentries with annotations
                    if 'subentries' in raw_regest:
                        # Group entities by subentry_index
                        entities_by_subentry = {}
                        if 'subentry_entities' in annotation:
                            for entity in annotation['subentry_entities']:
                                idx = entity['subentry_index']
                                if idx not in entities_by_subentry:
                                    entities_by_subentry[idx] = []
                                entities_by_subentry[idx].append({
                                    "type": entity['type'],
                                    "value": entity['value']
                                })

                        # Create subentries with their respective entities
                        for i, subentry_text in enumerate(raw_regest['subentries']):
                            regesta_data["subentries"][i+1] = {
                                "text": subentry_text,
                                "entities": entities_by_subentry.get(i, [])
                            }
                    
                    entry_type = "annotated" # Dont add type yet as an annotated regest could also be an ontology regest
                    
                    # Check if this annotation has a linked ontology
                    if annotation.get('ontology') and annotation['ontology'].get('ontology_collection_id'):
                        ontology_id = annotation['ontology']['ontology_collection_id']
                        
                        # Find the matching ontology
                        matching_ontology = None
                        for ont in result['ontology_regests']:
                            if str(ont['_id']) == ontology_id:
                                matching_ontology = ont
                                break
                        
                        if matching_ontology:
                            regesta_data["ontology"] = {
                                "explanation": matching_ontology.get('explanation', ''),
                                "tbox": str(matching_ontology.get('tbox', {})),
                                "abox": str(matching_ontology.get('abox', {}))
                            }
                            entry_type = "ontology"
                    
                    result['combined_regests'][entry_key] = {
                        "id": regest_id,
                        "type": entry_type,
                        "version": version,
                        "regesta": regesta_data
                    }
        
        await close_mongo_client()
        return {
            "success": True,
            "data": result,
        }
            
    except Exception as e:
        print(f"Error fetching all regests: {e}", file=sys.stderr)
        await close_mongo_client()
        raise HTTPException(status_code=500, detail=str(e))

@app.get('/api/regest/{regest_id}')
@app.get('/api/regest/{regest_id}/{version}')
async def get_single_regest(regest_id: str, version: Optional[str] = None):
    """
    Get a single regest with optional version specification.
    If no version is provided, returns the latest version.
    """
    try:
        # Get raw regest
        raw_regest = await rg_raw.get_regest_raw_by_regest_id(regest_id)
        if not raw_regest:
            raise HTTPException(
                status_code=404,
                detail=f"Regest with id {regest_id} not found"
            )
            
        # Get annotations for this regest
        annotations = await annotated.get_annotated_regest_by_regest_id(regest_id)
        
        if not annotations:
            # Return raw regest if no annotations exist
            regesta_data = {
                "full_text": raw_regest.header,
                "header": {
                    "text": raw_regest.header,
                    "entities": []
                },
                "subentries": {},
            }
            
            for i, subentry_text in enumerate(raw_regest.subentries):
                regesta_data["subentries"][i+1] = {
                    "text": subentry_text,
                    "entities": []
                }
            
            await close_mongo_client()
            return {
                "success": True,
                "type": "raw",
                "version": None,
                "available_versions": [],
                "data": regesta_data
            }
        
        # Sort annotations by version for consistent ordering
        annotations.sort(key=lambda x: x.version)
        available_versions = [ann.version for ann in annotations]
        
        # Filter annotations by version if specified
        if version:
            selected_annotation = next(
                (ann for ann in annotations if ann.version == version),
                None
            )
            if not selected_annotation:
                raise HTTPException(
                    status_code=404,
                    detail=f'Version {version} not found for regest {regest_id}'
                )
        else:
            # Get the latest version
            selected_annotation = annotations[-1]  
        
        # Build regesta data with annotation
        regesta_data = {
            "full_text": raw_regest.header,
            "header": {
                "text": raw_regest.header,
                "entities": selected_annotation.header_entities
            },
            "subentries": {},
            "annotation_guideline_delta": {
                "version": selected_annotation.version,
                "changes_summary": f"Annotation version {selected_annotation.version}"
            }
        }
        
        if hasattr(selected_annotation, 'competency_questions') and selected_annotation.competency_questions:
            regesta_data["competency_questions"] = selected_annotation.competency_questions

        # Group subentry entities by index
        entities_by_subentry = {}
        for entity in selected_annotation.subentry_entities:
            idx = entity.get('subentry_index', 0)
            if idx not in entities_by_subentry:
                entities_by_subentry[idx] = []
            entities_by_subentry[idx].append({
                "type": entity['type'],
                "value": entity['value']
            })

        # Add subentries with entities
        for i, subentry_text in enumerate(raw_regest.subentries):
            regesta_data["subentries"][i+1] = {
                "text": subentry_text,
                "entities": entities_by_subentry.get(i, [])
            }
        
        entry_type = "annotated"
        
        # Check for linked ontology
        if selected_annotation.ontology and selected_annotation.ontology.ontology_collection_id:
            ontology = await ontologies.get_ontology_by_mongo_id(selected_annotation.ontology.ontology_collection_id)
            if ontology:
                regesta_data["ontology"] = {
                    "explanation": ontology.explanation,
                    "tbox": str(ontology.tbox),
                    "abox": str(ontology.abox)
                }
                entry_type = "ontology"
        
        await close_mongo_client()
        return {
            "success": True, 
            "type": entry_type,
            "version": selected_annotation.version,
            "available_versions": available_versions,
            "data": regesta_data
        }
        
    except Exception as e:
        print(f"Error fetching regest {regest_id}: {e}", file=sys.stderr)
        await close_mongo_client()
        raise HTTPException(status_code=500, detail=str(e))
    
    
@app.get('/api/regests/metadata')
async def get_regests_metadata(
    page: int = 1, 
    page_size: int = 50,
    regest_type: Optional[str] = None  # 'raw', 'annotated', 'ontology'
):
    """Get paginated metadata for regests."""
    try:
        result = {
            'items': [],
            'total': 0,
            'page': page,
            'page_size': page_size,
            'has_next': False
        }
        
        # Calculate offset
        offset = (page - 1) * page_size
        
        raw_collection = await get_collection("UserData", "RG_raw")
        
        if regest_type is None or regest_type == 'raw':
            total_raw = await raw_collection.count_documents({})
            
            # find all, return only id, exclude _id; then skip and limit for pagination
            raw_cursor = raw_collection.find({}, {"id": 1, "_id": 0}).skip(offset).limit(page_size)
            raw_regests = await raw_cursor.to_list(length=page_size)
            
            # Get annotation counts for these regests
            annotated_collection = await get_collection("UserData", "annotations")
            regest_ids = [r['id'] for r in raw_regests]
            
            annotation_pipeline = [
                {"$match": {"regest_id": {"$in": regest_ids}}}, # get all annotations for raw_regests on this page
                {"$group": {"_id": "$regest_id", "count": {"$sum": 1}, "versions": {"$push": "$version"}}} # group by regest_id, store count and collect versions in a list
            ]

            # [
            #     {
            #         "_id": "123",
            #         "count": 2,
            #         "versions": [1, 2]
            #     },
            #     {
            #         "_id": "234",
            #         "count": 1,
            #         "versions": [1]
            #     }
            # ]

            annotation_counts = {}
            annotation_results = await annotated_collection.aggregate(annotation_pipeline) # get cursor 
            async for doc in annotation_results:
                annotation_counts[doc['_id']] = {
                    'count': doc['count'],
                    'versions': doc['versions']
                }

            
            # Check for ontology links
            ontology_collection = await get_collection("UserData", "ontologies")
            ontology_pipeline = [
                {"$match": {"regest_id": {"$in": regest_ids}}},
                {"$group": {"_id": "$regest_id", "has_ontology": {"$sum": 1}}}
            ]
            ontology_flags = {}
            ontology_results = await ontology_collection.aggregate(ontology_pipeline)
            async for doc in ontology_results:
                ontology_flags[doc['_id']] = doc['has_ontology'] > 0
            
            # Build metadata items
            for raw_regest in raw_regests:
                regest_id = raw_regest['id']
                annotation_info = annotation_counts.get(regest_id, {'count': 0, 'versions': []})
                has_ontology = ontology_flags.get(regest_id, False)
                
                if has_ontology:
                    type = "ontology"
                elif annotation_info['count'] > 0:
                    type = "annotated"
                else:
                    type = "raw"
                
                result['items'].append({
                    'id': regest_id,
                    'type': type,
                    'annotation_count': annotation_info['count'],
                    'versions': annotation_info['versions'],
                    'has_ontology': has_ontology,
                    'latest_version': max(annotation_info['versions']) if annotation_info['versions'] else None
                })
            
            result['total'] = total_raw
            result['has_next'] = offset + page_size < total_raw
        
        await close_mongo_client()
        return result
        
    except Exception as e:
        print(f"Error fetching regests metadata: {e}", file=sys.stderr)
        await close_mongo_client()
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    # Create the data directory if it doesn't exist
    os.makedirs(REGEST_DIR, exist_ok=True)
    print(f"Storage directory: {REGEST_DIR}")

    if not GITHUB_TOKEN:
        print("Warning: GITHUB_TOKEN is not set. GitHub API calls will not work.", file=sys.stderr)

    uvicorn.run(app, host="0.0.0.0", port=8000)

    # Get all regests
    # curl -X GET "http://localhost:8000/api/regests" | jq

    # # Get a single regest without version
    # curl -X GET "http://localhost:8000/api/regests/10300057" | jq

    # Get metadata
    # curl http://localhost:8000/api/regests/metadata?page=292 | jq

    # Annotated regest
    # curl -X GET "http://localhost:8000/api/regest/10300630" | jq