from fastapi import APIRouter, Depends, HTTPException, Request
import requests
from .api_models import InceptionExportRequest
from dotenv import load_dotenv
import os
from pycaprio import Pycaprio
from pycaprio.core.objects.project import Project
import cassis

import json

from MongoDBAPI.database_connector import get_collection
from .i18n import resolve_locale, t as _t
from ..auth import get_authorized_user, get_authorized_root_user, get_current_user

load_dotenv()
INCEPTION_URL = os.getenv("INCEPTION_URL")
REMOTE_USER = os.getenv("REMOTE_USER")
REMOTE_PWD = os.getenv("REMOTE_PWD")
DB_NAME = os.getenv("MONGO_DB", "UserData")
USERS_COLLECTION = "users"


def get_project(pycaprio_client: Pycaprio,
                inception_url: str,
                auth_token: requests.auth.HTTPBasicAuth,
                source: str,
                version: str,
                template_project_name: str,
                curator: str,
                research_project: str,
                annotators: list[str]) -> Project:
    """
    Returns the INCEpTION project associated with the specified source material. Source materials that require different annotation guidelines are also managed in different INCEpTION projects.
    """

    guideline_version = reformat_version_str(version=version)
    input_project_title = f"{source} v{guideline_version}"
    reformatted_source_name = source.lower().replace(" ", "_").replace("-", "_")
    input_project_name = f"{reformatted_source_name}_v{guideline_version}"
    
    logger.info(f"Checking if project '{input_project_name}' already exists ...")
    project = check_project(pycaprio_client, input_project_name)
    if project == None:
        logger.info(f"Creating project '{input_project_name}' ...")
        project = create_project_from_template(input_project_name,
                                               input_project_title,
                                               inception_url,
                                               template_project_name,
                                               pycaprio_client,
                                               auth_token,
                                               source,
                                               guideline_version,
                                               curator,
                                               research_project,
                                               annotators)
    else:
        logger.info(f"Project '{input_project_name}' exists.")
    return project
    

def check_project(pycaprio_client: Pycaprio,
                  project_name: str) -> Project | None:
    """
    Checks if a project with the specified name already exists. If so, it returns the project instance otherwise it returns 'None'.
    """
    
    existing_projects = pycaprio_client.api.projects()
    for existing_project in existing_projects:
        if existing_project.project_name == project_name:
            logger.debug(f"Project '{project_name}' exists.")
            return pycaprio_client.api.project(existing_project.project_id)
    
    logger.debug(f"Project '{project_name}' does not exist.")
    return None


def create_project_from_template(project_name: str,
                                 project_title: str,
                                 inception_url: str,
                                 template_project_name: str,
                                 pycaprio_client: Pycaprio,
                                 auth_token: requests.auth.HTTPBasicAuth,
                                 source: str,
                                 guideline_version: str,
                                 curator: str,
                                 research_project: str,
                                 annotators: list[str]) -> Project:
    """
    Creates a new project with specified name by duplicating the specified template_project that has to be created in INCEpTION.
    """
    
    project_description = f"This project contains annotations all based on the same annotation guideline in version {guideline_version} and of documents from the source '{source}'."
    logger.info(f"Checking if template project '{template_project_name}' exists ...")
    template_project = check_project(pycaprio_client, template_project_name)
    if template_project == None:
        logger.error(f"No project with name '{template_project_name}' found!")
    else:

        # Get template project
        endpoint = requests.compat.urljoin(inception_url, f"api/aero/v1/projects/{template_project.project_id}/export.zip")
        my_data = {"format": "jsoncas"}
        logger.info(f"Exporting the template project ...")
        response = requests.get(endpoint, auth=auth_token, data=my_data)
        logger.info(f"{response}")

        template_zip_stream = io.BytesIO(response.content)
        new_zip_stream = io.BytesIO()

        # Opens the downloaded template project as ZIP and creates a new project as ZIP:
        with ZipFile(new_zip_stream, "w") as new_zip:
            with ZipFile(template_zip_stream, "r") as template_zip:

                # Iterating through all members of the template ZIP archive:
                for template_zip_member in template_zip.infolist():
                    with template_zip.open(template_zip_member, "r") as template_file:

                        # If the exportedproject.json settings file is found replace the template name, slug and description with the new one. Copy all other files to the new ZIP archive:
                        if template_zip_member.filename == "exportedproject.json":
                            exported_project = json.load(template_file)
                            exported_project.update({
                                "name": project_title,
                                "slug": project_name,
                                "description": project_description
                            })
                            for layer in exported_project["layers"]:
                                layer["project_name"] = project_name
                                if layer["name"] == "webanno.custom.Annotation_guideline":
                                    layer["name"] = f"webanno.custom.Annotation_guideline_v{guideline_version}"
                                    layer["uiName"] = f"Annotation_guideline_v{guideline_version}"
                                    layer["features"][0]["project_name"] = project_name
                                    break
                            exported_project["curation_workflow"]["project"].update({
                                "name": project_title,
                                "slug": project_name,
                                "description": project_description
                            })
                            new_zip.writestr(template_zip_member, json.dumps(exported_project))
                        else:
                            new_zip.writestr(template_zip_member, template_file.read())

        # Uploading new project
        file = {"file": ("new_project.zip", new_zip_stream.getvalue())}
        endpoint = requests.compat.urljoin(inception_url, f"api/aero/v1/projects/import")
        
        logger.info(f"Uploading new project '{project_name}' ...")
        response = requests.post(endpoint, auth=auth_token, files=file)
        logger.info(f"{response.status_code}\t{response.text}")

        new_project = check_project(pycaprio_client, project_name)
        if new_project == None:
            logger.error(f"Project '{project_name}' not found!")
        else:

            add_annotators(new_project, auth_token, inception_url, annotators)

            # (TODO: If no curator is passed, throw error and list curators of projects the active user is part of to select from them)
            add_curator(new_project, auth_token, inception_url, curator)

            add_manager(new_project, auth_token, inception_url, research_project)
            return new_project


def add_annotators(project: Project,
                   auth_token: requests.auth.HTTPBasicAuth,
                   inception_url: str,
                   annotators: list[str]):
    """
    Adds users with annotator role to the project.
    """

    roles = ["ANNOTATOR"]
    add_users(project, auth_token, inception_url, annotators, roles)


def add_curator(project: Project,
                auth_token: requests.auth.HTTPBasicAuth,
                inception_url: str,
                curator: str):
    """
    Adds specified user with curator and annotator role to the project.
    """
    
    roles = ["CURATOR", "ANNOTATOR"]
    add_users(project, auth_token, inception_url, [curator], roles)


def add_users(project: Project,
              auth_token: requests.auth.HTTPBasicAuth,
              inception_url: str,
              users: list[str],
              roles: list[str]):
    """
    Adds users with specified roles to the project.
    """
    
    for user in users:
        endpoint = requests.compat.urljoin(inception_url, f"api/aero/v1/projects/{project.project_id}/permissions/{user}")
        my_data = {
            "roles": roles
        }
        logger.info(f"Adding user '{user}' with roles '{roles}' to project '{project.project_name}' ...")
        response = requests.post(endpoint, auth=auth_token, data=my_data)
        logger.info(f"{response.status_code}\t{response.text}")


def check_document(project: pycaprio.core.objects.Project,
                   pycaprio_client: pycaprio.Pycaprio,
                   doc_name: str) -> int|None:
    """
    Checks if a document with the specified name already exists. If so, it returns the document id otherwise it returns 'None'.
    """
    
    existing_documents = pycaprio_client.api.documents(project)
    document_exists = False
    for existing_doc in existing_documents:
        if doc_name == existing_doc.document_name:
            document_exists = True
            return existing_doc
    
    if document_exists == False:
        return None


def import_document(auth_token: requests.auth.HTTPBasicAuth,
                    input_json_cas_dict: dict[str, dict],
                    reg_id: str,
                    project: pycaprio.core.objects.Project,
                    pycaprio_client: pycaprio.Pycaprio,
                    force_doc_import: bool,
                    existing_doc: pycaprio.core.objects.Document,
                    inception_url: str|os.PathLike,
                    state: str = "NEW") -> pycaprio.core.objects.Document | bool:
    """
    Imports a (annotated) document to the specified project.
    """

    new_doc_imported = False
    if (existing_doc != None and
        force_doc_import == False):
        document = existing_doc
        logger.info(f"File '{existing_doc.document_name}' already exists in project '{project.project_name}! To overwrite the document use the -fd flag. Note that in this case all annotations will be lost!")
    else:
        new_doc_imported = True

        # If a document with the same name already exists but the document should be uploaded nonetheless, delete the existing document:
        if (existing_doc != None and
            force_doc_import == True):

            logger.info(f"Deleting pre-existing file '{existing_doc.document_name}' with all annotations ...")
            pycaprio_client.api.delete_document(project, existing_doc.document_id)

        # Import the document:
        my_data = {
            "name": reg_id,
            "format": "jsoncas",
            "state": state
        }
        json_str = json.dumps(input_json_cas_dict, ensure_ascii=False)
        encoded_str = json_str.encode("utf-8")
        file = {"content": encoded_str}
        endpoint = requests.compat.urljoin(inception_url, f"api/aero/v1/projects/{project.project_id}/documents")

        logger.info(f"Creating file '{reg_id}' in '{project.project_name}' ...")
        response = requests.post(endpoint, auth=auth_token, files=file, data=my_data)
        logger.info(f"{response.status_code}\t{response.text}")
        
        document_id = response.json()["body"]["id"]
        document_name = response.json()["body"]["name"]
        document_state = response.json()["body"]["state"]
        document = pycaprio.core.objects.Document(project_id=project.project_id,
                                                  document_id=document_id,
                                                  document_name=document_name,
                                                  document_state=document_state)                      
    return document, new_doc_imported


def create_annotation_document(auth_token: requests.auth.HTTPBasicAuth,
                               input_json_cas_dict: dict[str, dict],
                               project: pycaprio.core.objects.Project,
                               document: pycaprio.core.objects.Document,
                               active_user: str,
                               inception_url: str|os.PathLike):
    """
    Creates an annotation document for the specified user.
    """

    json_str = json.dumps(input_json_cas_dict, ensure_ascii=False)
    encoded_str = json_str.encode("utf-8")
    file = {"content": encoded_str}
    my_data = {
        "format": "jsoncas",
        "state": "NEW"
    }
    endpoint = requests.compat.urljoin(inception_url, f"api/aero/v1/projects/{project.project_id}/documents/{document.document_id}/annotations/{active_user}")

    logger.info(f"Creating annotations for user '{active_user}' to file '{document.document_name}' in project '{project.project_name}' ...")
    response = requests.post(endpoint, auth=auth_token, files=file, data=my_data)
    logger.info(f"{response.status_code}\t{response.text}")


def set_annotation_state(auth_token: requests.auth.HTTPBasicAuth,
                         project: pycaprio.core.objects.Project,
                         document: pycaprio.core.objects.Document,
                         active_user: str,
                         inception_url: str|os.PathLike):
    """
    Sets the annotation state to "COMPLETE" triggering a webhook to in turn send an email notification to the curator that he can now start curating.
    """
    
    my_data = {
        "state": "COMPLETE"
    }
    endpoint = requests.compat.urljoin(inception_url, f"api/aero/v1/projects/{project.project_id}/documents/{document.document_id}/annotations/{active_user}/state")

    logger.info(f"Setting annotation state for user '{active_user}' of file '{document.document_name}' in project '{project.project_name}' to 'COMPLETE' ...")
    response = requests.post(endpoint, auth=auth_token, data=my_data)
    logger.info(f"{response.status_code}\t{response.text}")


def get_all_usernames(locale: str) -> list[str]:
    users = await get_collection(DB_NAME, USERS_COLLECTION)
    if users is None:
        raise HTTPException(status_code=503, detail=_t("auth.db_unavailable", locale))
    return [user["username"] for user in users.find()]


def reformat_version_str(version: str) -> str:
    return version.replace(".", "_")


def get_json_cas(version: str) -> dict:
    version_str = reformat_version_str(version) 
    annotation_layer = f"Annotation_guideline_v{version_str}"
    typesystem = create_typesystem(annotation_layer)
    json_cas = regest_schema_to_jsoncas(input_json, typesystem, annotation_layer)
    return json_cas


def get_regest() -> dict:
    # Retrieve from DB
    return


def create_inception_router() -> APIRouter:
    
    router = APIRouter()

    @router.get("/inception/redirect")
    async def get_inception_html(
        current_user=Depends(get_current_user)
    ):
        headers = {
            "remote_user": current_user.username
        }
        response = requests.get("http://mephisto.inf-ki.uni-jena.de:8080", headers=headers)
        return response.body()

    @router.get("/inception/init")
    async def init_inception_user(
        current_user=Depends(get_current_user)
    ):
        headers = {
            "remote_user": current_user.username
        }
        response = requests.get("http://mephisto.inf-ki.uni-jena.de:8080", headers=headers)
        return response

    @router.post("/inception/export")
    async def send_to_inception(
        request: InceptionExportRequest,
        current_user=Depends(get_current_user)
    ):
        # Setup INCEpTION project
        locale = resolve_locale(request.headers.get("accept-language"))
        annotators = get_all_usernames(locale=locale)
        pycaprio_client = Pycaprio(INCEPTION_URL, authentication=(REMOTE_USER, REMOTE_PWD))
        auth_token = requests.auth.HTTPBasicAuth(REMOTE_USER, REMOTE_PWD)
        template_project = "template-project"
        curator = "nicofaltin" # Get 'branch curator' from database
        project = get_project(pycaprio_client, INCEPTION_URL, auth_token, request.historical_source, request.version, template_project, curator, annotators)

        # Prepare document
        regest_json = get_regest() # Get regest following the regest JSON schema from database

        ### FOR TESTING ###
        with open("dummy_regest.json", "r", encoding="utf-8") as f:
            regest_json = json.load(f)
        ###################

        document = get_json_cas(version=request.version)
        logger.info(f"Checking if document '{request.regest_id}' already exists in project '{project.project_name}' ...")
        existing_doc = check_document(project, pycaprio_client, reg_id)
        
        new_doc, new_doc_imported = import_document(auth_token, document, request.regest_id, project, pycaprio_client, existing_doc, INCEPTION_URL)

        # If a new document was imported and shall be directly curatable, an annotation document is created:
        if new_doc_imported:
            create_annotation_document(auth_token, document, project, new_doc, current_user.username, INCEPTION_URL)

            # Set annotation state to "COMPLETE", to trigger a webhook/email notification to the curator:
            time.sleep(2) # Necessary because some webhooks are seeming not to be sent, when the events are triggered too quick in succession
            set_annotation_state(auth_token, project, new_doc, current_user.username, INCEPTION_URL)
        

    return router