import asyncio
import base64
import datetime
from typing import Dict, Optional
import json
import os
import sys
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import requests
from dotenv import load_dotenv
from fastapi import Body, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import requests_cache

script_dir = os.path.dirname(__file__)
project_root = os.path.abspath(os.path.join(script_dir, ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src import RG_raw as rg_raw
from src import annotated
from src import ontologies
from src.database_connector import close_mongo_client, get_collection

DB_NAME = os.getenv("MONGO_DB", "UserData")
RAW_COLLECTION_NAME = os.getenv("RG_RAW_COLLECTION", "RG_raw")
ANNOTATED_COLLECTION_NAME = os.getenv("ANNOTATION_COLLECTION", "annotations")
ONTOLOGY_COLLECTION_NAME = os.getenv("ONTOLOGIES_COLLECTION", "ontologies")

app = FastAPI()
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGEST_DIR = os.path.join(BASE_DIR, 'frontend', 'src', 'data', 'regest')

load_dotenv()

# GitHub API configuration
GITHUB_API_URL = "https://api.github.com"
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
REPO_OWNER = "HisQu"  
REPO_NAME = "annotation_guidelines"  
FILE_PATH = "annotation_guidelines.md"  
VERSION_FILE = "VERSION"
CHANGELOG_FILE = "CHANGELOG.md"
# This could be handy for later if we add user authentication
COMMITTER = {
            "name": "Patrick Stahl",
            "email": "patrick.stahl@uni-jena.de"
        }
CACHE_PATH = os.getenv("GITHUB_CACHE_PATH", "/tmp/github_cache.sqlite")
session = requests_cache.CachedSession(
    CACHE_PATH,
    expire_after=1800,
    allowable_methods=("GET, "),
    allowable_codes=(200, 203, 300, 301, 308),
    stale_if_error=True,
)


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

# Local regest simulation (TODO: remove this since we have a real database now)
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
        response = session.get(url, headers=headers, expire_after=600)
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
        response = session.get(url, headers=headers, expire_after=600)

        # DEBUG
        print(f"GET {url} -> from_cache={getattr(response, 'from_cache', False)}")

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
        file_response = session.get(file_url, headers=headers, expire_after=3600)

        # DEBUG
        print(f"GET {file_url} -> from_cache={getattr(file_response, 'from_cache', False)}")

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

@app.post("/api/github/release")
async def create_release(payload: dict = Body(...)):
    """
    payload = {
        "guide_content": "...markdown...",
        "commit_message": "docs: update guide",
        "version": "1.4.0",
        "changelog_entry": "- **Added** autoplay check"
    }
    """
    try:
        headers = {
            "Authorization": f"token {GITHUB_TOKEN}",
            "Accept": "application/vnd.github+json"
        }

        # helper to get the sha if present since github forces us to provide it when updating files
        def _get_sha(path: str) -> str | None:
            r = session.get(f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{REPO_NAME}/contents/{path}?ref=main",
                            headers=headers,
                            expire_after=60) # invalidate later anyways
            print(f"DEBUG: SHA request for {path} returned status: {r.status_code}")
            if r.status_code == 404:
                print(f"DEBUG: File {path} does not exist")
                return None
            r.raise_for_status()
            sha = r.json()["sha"]
            print(f"DEBUG: SHA for {path}: {sha}")
            return sha

        # helper to modify one file at path in the repository
        def _put_file(path: str, content: str, msg: str, sha: str | None):
            requests.put(
                f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{REPO_NAME}/contents/{path}",
                headers=headers,
                json={
                    "message": msg,
                    "content": base64.b64encode(content.encode()).decode(),
                    "branch": "main",
                    **({"sha": sha} if sha else {}), # if sha is None, we don't need to provide it
                    "committer": COMMITTER,
                },
            ).raise_for_status()

        prefix = payload.get("commit_prefix", "")
        ver    = payload["version"]

        _put_file(
            FILE_PATH,
            payload["guide_content"],
            f"{prefix}update guide to {ver}",
            _get_sha(FILE_PATH),
        )

        raw = session.get(
            f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{REPO_NAME}/contents/{CHANGELOG_FILE}?ref=main",
            headers=headers,
            expire_after=60
        ).json()
        old_changelog = base64.b64decode(raw["content"]).decode()
        today = datetime.date.today().strftime("%Y-%m-%d")

        new_entry = f"## {ver} ({today})\n{payload['changelog_entry']}\n\n"
        _put_file(
            CHANGELOG_FILE,
            new_entry + old_changelog,
            f"{prefix}update changelog for {ver}",
            _get_sha(CHANGELOG_FILE),
        )

        _put_file(
            VERSION_FILE,
            ver + "\n",
            f"{prefix}bump VERSION to {ver}",
            _get_sha(VERSION_FILE),
        )

        head = session.get(
            f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{REPO_NAME}/git/ref/heads/main",
            headers=headers,
            expire_after=0
        )
        head.raise_for_status()
        commit_sha = head.json()["object"]["sha"]

        tag_name = f"v{ver}"
        requests.post(
            f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{REPO_NAME}/git/refs",
            headers=headers,
            json={"ref": f"refs/tags/{tag_name}", "sha": commit_sha},
        ).raise_for_status()

        # invalidate cache after making changes so that new requests get the updated content
        try:
            tags_url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{REPO_NAME}/tags"
            session.cache.delete_url(tags_url)

            ref_url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{REPO_NAME}/git/refs/tags/{tag_name}"
            session.cache.delete_url(ref_url)

            file_main = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{REPO_NAME}/contents/{FILE_PATH}?ref=main"
            changelog_main = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{REPO_NAME}/contents/{CHANGELOG_FILE}?ref=main"
            version_main = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{REPO_NAME}/contents/{VERSION_FILE}?ref=main"
            session.cache.delete_url(file_main)
            session.cache.delete_url(changelog_main)
            session.cache.delete_url(version_main)

            head_url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{REPO_NAME}/git/ref/heads/main"
            session.cache.delete_url(head_url)
        except Exception:
            pass

        return {
            "success": True,
            "version": ver,
            "tag": tag_name,
            "commit": commit_sha,
        }

    except requests.RequestException as e:
        print(e, file=sys.stderr)
        raise HTTPException(500, detail=str(e))

# ---------------------------------------------------------------

# Database related endpoints
# ---------------------------------------------------------------
@app.get('/api/regest/{regest_id}')
@app.get('/api/regest/{regest_id}/{version}')
@app.get('/api/regest/{regest_id}/{ontology_version}/{annotation_version}')
async def get_single_regest(
    regest_id: str, 
    version: Optional[str] = None,
    ontology_version: Optional[str] = None,
    annotation_version: Optional[str] = None, 
    regest_type: Optional[str] = None):
    """
    Get a single regest with optional version specification.
    If no version is provided, returns the latest version.
    """
    try:
        raw_regest = await rg_raw.get_regest_raw_by_regest_id(regest_id)
        if not raw_regest:
            raise HTTPException(
                status_code=404,
                detail=f"Regest with id {regest_id} not found"
            )
            
        annotations = await annotated.get_annotated_regest_by_regest_id(regest_id)
        
        if not annotations: # return raw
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
            
            return {
                "success": True,
                "type": "raw",
                "data": regesta_data
            }

        if ontology_version and annotation_version:
            selected_annotation = next(
                (ann for ann in annotations if ann.version == annotation_version),
                None
            )
            if not selected_annotation:
                print(f"Annotation version {annotation_version} not found")
                raise HTTPException(
                    status_code=404,
                    detail=f'Annotation version {annotation_version} not found for regest {regest_id}'
                )
            
            ont_list = await ontologies.get_ontology_by_regest_id(regest_id)
            selected_ontology = next(
                (ont for ont in ont_list if ont.version == ontology_version),
                None
            )
            if not selected_ontology:
                print(f"Ontology version {ontology_version} not found")
                raise HTTPException(
                    status_code=404,
                    detail=f'Ontology version {ontology_version} not found for regest {regest_id}'
                )
            print(f"Selected ontology: {selected_ontology}")
            
        elif version and regest_type == 'annotated':
            selected_annotation = next(
                (ann for ann in annotations if ann.version == version),
                None
            )
            if not selected_annotation:
                raise HTTPException(
                    status_code=404,
                    detail=f'Version {version} not found for regest {regest_id}'
                )
            selected_ontology = None
        
        elif version and regest_type == 'ontology':
            ont_list = await ontologies.get_ontology_by_regest_id(regest_id)
            selected_ontology = next(
                (ont for ont in ont_list if ont.version == version),
                None
            )
            if not selected_ontology:
                raise HTTPException(
                    status_code=404,
                    detail=f'Ontology version {version} not found for regest {regest_id}'
                )
            
            selected_annotation = None
            for ann in annotations:
                if (ann.ontology and 
                    ann.ontology.ontology_collection_id == str(selected_ontology.mongo_id)):
                    selected_annotation = ann
                    break
                    
        else:
            # Get latest version by default
            selected_annotation = annotations[-1]
            selected_ontology = None
        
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

        for i, subentry_text in enumerate(raw_regest.subentries):
            regesta_data["subentries"][i+1] = {
                "text": subentry_text,
                "entities": entities_by_subentry.get(i, [])
            }
        
        entry_type = "annotated"
        
        # Check for linked ontology
        if not selected_ontology and selected_annotation.ontology and selected_annotation.ontology.ontology_collection_id:
            print("Ontology found for regest:", regest_id)
            selected_ontology = await ontologies.get_ontology_by_mongo_id(
                selected_annotation.ontology.ontology_collection_id
            )
                
        if selected_ontology:
            regesta_data["ontology"] = {
                "explanation": selected_ontology.explanation,
                "tbox": str(selected_ontology.tbox),
                "abox": str(selected_ontology.abox),
                "version": selected_ontology.version,
            }
            entry_type = "ontology"
                
        
        return {
            "success": True, 
            "type": entry_type,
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
    regest_type: Optional[str] = None,  # 'raw', 'annotated', 'ontology'
    sort_by: Optional[str] = None  # 'created_at'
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
        
        raw_collection = await get_collection(DB_NAME, RAW_COLLECTION_NAME)
        ann_collection = await get_collection(DB_NAME, ANNOTATED_COLLECTION_NAME)
        ont_collection = await get_collection(DB_NAME, ONTOLOGY_COLLECTION_NAME)
        
        if regest_type in (None, 'raw'):                     
            
            pipeline = [
                # check if regestid exists in annotations
                {"$lookup": { # lookup is basically sql join
                    "from": ANNOTATED_COLLECTION_NAME,
                    "let": {"rid": "$id"},
                    "pipeline": [
                        {"$match": {"$expr": {"$eq": ["$regest_id", "$$rid"]}}},
                        {"$limit": 1}
                    ],
                    "as": "anns"
                }},
                {"$match": {"anns": {"$size": 0}}}, # only let raw regests through
                {"$project": {"_id": 0, "id": 1}}, # only return regest id
                {"$skip": offset},
                {"$limit": page_size}
            ]

            cursor = await raw_collection.aggregate(pipeline)
            page_raw = await cursor.to_list(length=page_size)
            page_ids   = [doc["id"] for doc in page_raw]

            # does the same thing as the above pipeline but counts the total number of raw regests that have no annotations
            count_cursor = await raw_collection.aggregate([
                {"$lookup": {
                    "from": ANNOTATED_COLLECTION_NAME,
                    "let": {"rid": "$id"},
                    "pipeline": [
                        {"$match": {"$expr": {"$eq": ["$regest_id", "$$rid"]}}},
                        {"$limit": 1}
                    ],
                    "as": "anns"
                }},
                {"$match": {"anns": {"$size": 0}}},
                {"$count": "cnt"}
            ])
            total_raw = await count_cursor.to_list(length=None)
            result["total"]   = total_raw[0]["cnt"] if total_raw else 0
            result["has_next"] = offset + len(page_ids) < result["total"]

            for rid in page_ids:
                result["items"].append({
                    "id": rid,
                    "type": "raw",
                    "version": None
                })
                
        elif regest_type == 'annotated':
            
            pipeline = [
                {"$project": {
                    "regest_id": 1,
                    "version": 1,
                    "created_at": 1,
                    "_id": 0
                }}
            ]

            if sort_by == 'created_at':
                pipeline.append({"$sort": {"created_at": -1}})
            elif sort_by == 'version':
                pipeline.extend([
                    {"$sort": {"regest_id": 1, "version": -1}}  # Group by regest_id, then by version descending
                ])
            else:
                pipeline.append({"$sort": {"regest_id": 1, "version": -1}})

            pipeline.extend([
                {"$skip": offset},
                {"$limit": page_size}
            ])

            cursor = await ann_collection.aggregate(pipeline)
            page_docs = await cursor.to_list(length=page_size)

            count_pipeline = [
                {"$group": {"_id": "$regest_id"}}
            ]
            count_cursor = await ann_collection.aggregate(count_pipeline)
            total_docs = await count_cursor.to_list(length=1)
            result["total"] = len(total_docs)
            result["has_next"] = offset + len(page_docs) < result["total"]

            for doc in page_docs:
                result["items"].append({
                    "id": doc["regest_id"],
                    "type": "annotated",
                    "version": doc["version"],
                })
                
        else: # ontology
            pipeline = [
                {
                    "$lookup": {
                        "from": ANNOTATED_COLLECTION_NAME,
                        "let": {"ont_id": {"$toString": "$_id"}},
                        "pipeline": [
                            {
                                "$match": {
                                    "$expr": {
                                        "$eq": ["$ontology.ontology_collection_id", "$$ont_id"]
                                    }
                                }
                            },
                            {
                                "$project": {
                                    "version": 1,
                                    "created_at": 1,
                                    "_id": 0
                                }
                            }
                        ],
                        "as": "linked_annotations"
                    }
                },
                {
                    "$project": {
                        "regest_id": 1,
                        "version": 1,
                        "created_at": 1,
                        "linked_annotations": 1,
                        "_id": 0
                    }
                }
            ]
            
            if sort_by == "created_at":
                pipeline.append({"$sort": {"created_at": -1}})
            elif sort_by == 'version':
                pipeline.extend([
                    {"$sort": {"regest_id": 1, "version": -1}}
                ])
            else:
                pipeline.append({"$sort": {"regest_id": 1, "version": -1}})
            
            pipeline.extend([
                {"$skip": offset},
                {"$limit": page_size}
            ])
            
            cursor = await ont_collection.aggregate(pipeline)
            page_docs = await cursor.to_list(length=page_size)
            
            total_count = await ont_collection.count_documents({})
            result["total"] = total_count
            result["has_next"] = offset + len(page_docs) < result["total"]

            for doc in page_docs:
                result["items"].append({
                    "id": doc["regest_id"],
                    "type": "ontology",
                    "version": doc["version"],
                    "linked_annotations": doc.get("linked_annotations", []),
                })
    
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