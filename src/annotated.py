# annotated.py
import logging
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from bson import ObjectId
from pydantic import BaseModel, Field, ConfigDict
import os
import sys
import json

script_dir = os.path.dirname(__file__)
project_root = os.path.abspath(os.path.join(script_dir, ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)
from src.database_connector import get_collection, close_mongo_client
from src import RG_raw as rg_raw
from src import ontologies
from src import flask_mongo

logger = logging.getLogger(__name__)

ANNOTATED_DB_NAME = os.getenv("MONGO_DB", "UserData")
ANNOTATED_COLLECTION_NAME = os.getenv("ANNOTATION_COLLECTION", "annotations") 

class OntologyLink(BaseModel):
    """Pydantic model for linking to an ontology snippet."""
    ontology_collection_id: str = Field(..., description="MongoDB ObjectId of a document in the 'ontologies' collection")

class AnnotatedRegestCreate(BaseModel):
    """Pydantic model for creating a new annotated Regest entry."""
    version: str = Field(..., description="Version of the annotation guidelines (e.g., '1.0')")
    regest_id: str = Field(..., description="Links to the 'id' field in the `RG_raw` collection")
    header_entities: List[Dict[str, Any]] = []
    subentry_entities: List[Dict[str, Any]] = []
    ontology: Optional[OntologyLink] = None
    annotator_id: Optional[str] = None  

class AnnotatedRegestInDB(AnnotatedRegestCreate):
    """Pydantic model representing an annotated Regest entry as stored in MongoDB."""
    mongo_id: str = Field(alias="_id")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(
        populate_by_name=True,
        json_encoders={ObjectId: str, datetime: lambda dt: dt.isoformat()},
        arbitrary_types_allowed=True
    )

async def add_annotated_regest(annotation_data: AnnotatedRegestCreate) -> Optional[str]:
    """
    Adds a new annotated Regest entry to the database.
    Includes cross-collection validation for linked IDs if they are provided.

    Args:
        annotation_data (AnnotatedRegestCreate): Pydantic model containing annotated Regest details.

    Returns:
        Optional[str]: The MongoDB ObjectId (as a string) of the created entry, or None on failure.
    """
    collection = await get_collection(ANNOTATED_DB_NAME, ANNOTATED_COLLECTION_NAME)
    if collection is None:
        logger.error(f"❌ Failed to get collection '{ANNOTATED_COLLECTION_NAME}' for annotation creation.")
        return None

    try:
        regest_exists = await rg_raw.get_regest_raw_by_regest_id(annotation_data.regest_id)
        if not regest_exists:
            raise ValueError(f"Referenced Regest with ID '{annotation_data.regest_id}' does not exist in 'RG_raw' collection.")
        logger.info(f"Regest ID '{annotation_data.regest_id}' validated successfully.")

        if annotation_data.ontology:
            if not annotation_data.ontology.ontology_collection_id:
                raise ValueError("Ontology link provided but ontology_collection_id is missing.")

            if not ObjectId.is_valid(annotation_data.ontology.ontology_collection_id):
                raise ValueError(f"Invalid ObjectId format for ontology_collection_id: {annotation_data.ontology.ontology_collection_id}")
            
            ontology_exists = await ontologies.get_ontology_by_mongo_id(annotation_data.ontology.ontology_collection_id)
            if not ontology_exists:
                raise ValueError(f"Referenced Ontology with ID '{annotation_data.ontology.ontology_collection_id}' does not exist in 'ontologies' collection.")
            logger.info(f"Ontology ID '{annotation_data.ontology.ontology_collection_id}' validated successfully.")

        if annotation_data.annotator_id:
            if not ObjectId.is_valid(annotation_data.annotator_id):
                raise ValueError(f"Invalid ObjectId format for annotator_id: {annotation_data.annotator_id}")
                
            annotator_exists = await flask_mongo.get_user_by_id(annotation_data.annotator_id)
            if not annotator_exists:
                raise ValueError(f"Referenced Annotator with ID '{annotation_data.annotator_id}' does not exist in 'flask_mongo' collection.")
            logger.info(f"Annotator ID '{annotation_data.annotator_id}' validated successfully.")

        annotation_doc = annotation_data.model_dump(by_alias=True, exclude_none=True)
        annotation_doc["created_at"] = datetime.now(timezone.utc)

        result = await collection.insert_one(annotation_doc)
        if result.inserted_id:
            logger.info(f"✅ Annotated Regest entry created with ID: {result.inserted_id}")
            if annotation_data.annotator_id:
                await flask_mongo.add_created_annotation_link(annotation_data.annotator_id, str(result.inserted_id))
            return str(result.inserted_id)
        else:
            logger.error("❌ Annotated Regest entry creation failed, no ID returned.")
            return None
    except ValueError as ve:
        logger.error(f"Validation error during Annotated Regest creation: {ve}")
        raise
    except Exception as e:
        logger.error(f"🔥 Error creating Annotated Regest entry: {e}", exc_info=True)
        return None

async def get_annotated_regest_by_mongo_id(mongo_id: str) -> Optional[AnnotatedRegestInDB]:
    """
    Retrieves an annotated Regest entry by its MongoDB ObjectId (_id).

    Args:
        mongo_id (str): The MongoDB ObjectId (as a string) of the entry.

    Returns:
        Optional[AnnotatedRegestInDB]: The Pydantic AnnotatedRegestInDB model if found, None otherwise.
    """
    if not mongo_id:
        logger.warning("Attempted to get annotated Regest with empty mongo_id.")
        return None

    collection = await get_collection(ANNOTATED_DB_NAME, ANNOTATED_COLLECTION_NAME)
    if collection is None:
        logger.error(f"❌ Failed to get collection '{ANNOTATED_COLLECTION_NAME}' for retrieval.")
        return None

    try:
        if not ObjectId.is_valid(mongo_id):
            logger.error(f"❌ Invalid ObjectId format for mongo_id: {mongo_id}")
            return None

        object_id = ObjectId(mongo_id)
        annotated_data = await collection.find_one({"_id": object_id})

        if annotated_data:
            logger.info(f"✅ Annotated Regest entry found with _id: {mongo_id}")
            if "_id" in annotated_data and isinstance(annotated_data["_id"], ObjectId):
                annotated_data["_id"] = str(annotated_data["_id"])
            return AnnotatedRegestInDB(**annotated_data)
        else:
            logger.info(f"🔍 Annotated Regest entry not found with _id: {mongo_id}")
            return None
    except Exception as e:
        logger.error(f"🔥 Error retrieving Annotated Regest entry by _id '{mongo_id}': {e}", exc_info=True)
        return None

async def get_annotated_regest_by_regest_id(regest_id: str) -> List[AnnotatedRegestInDB]:
    """
    Retrieves all annotated Regest entries linked to a specific raw Regest ID.

    Args:
        regest_id (str): The 'id' field from the `RG_raw` collection that this annotation links to.

    Returns:
        List[AnnotatedRegestInDB]: A list of Pydantic AnnotatedRegestInDB models.
    """
    if not regest_id:
        logger.warning("Attempted to get annotated Regests with empty regest_id.")
        return []

    collection = await get_collection(ANNOTATED_DB_NAME, ANNOTATED_COLLECTION_NAME)
    if collection is None:
        logger.error(f"❌ Failed to get collection '{ANNOTATED_COLLECTION_NAME}' for retrieval by regest_id.")
        return []

    try:
        cursor = collection.find({"regest_id": regest_id})
        annotated_entries = []
        async for doc in cursor:
            if "_id" in doc and isinstance(doc["_id"], ObjectId):
                doc["_id"] = str(doc["_id"])
            annotated_entries.append(AnnotatedRegestInDB(**doc))
        logger.info(f"✅ Found {len(annotated_entries)} annotated Regest entries for regest_id: {regest_id}")
        return annotated_entries
    except Exception as e:
        logger.error(f"🔥 Error retrieving Annotated Regest entries by regest_id '{regest_id}': {e}", exc_info=True)
        return []

async def update_annotated_regest(mongo_id: str, updates: Dict[str, Any]) -> bool:
    """
    Updates an existing annotated Regest entry.

    Args:
        mongo_id (str): The MongoDB ObjectId (as a string) of the entry to update.
        updates (Dict[str, Any]): A dictionary containing the fields to update.

    Returns:
        bool: True if the entry was updated successfully, False otherwise.
    """
    if not ObjectId.is_valid(mongo_id):
        logger.error(f"❌ Invalid ObjectId format for mongo_id: {mongo_id}")
        return False
    if not updates:
        logger.warning(f"No updates provided for annotated Regest with mongo_id: {mongo_id}")
        return False

    collection = await get_collection(ANNOTATED_DB_NAME, ANNOTATED_COLLECTION_NAME)
    if collection is None:
        logger.error(f"❌ Failed to get collection '{ANNOTATED_COLLECTION_NAME}' for update.")
        return False

    object_id = ObjectId(mongo_id)
    update_doc = {"$set": {}}

    existing_annotated_regest = await get_annotated_regest_by_mongo_id(mongo_id)
    if not existing_annotated_regest:
        logger.warning(f"🔍 Annotated Regest with _id '{mongo_id}' not found for update validation.")
        return False

    merged_data = existing_annotated_regest.model_dump(by_alias=False, exclude_none=True)
    merged_data.update(updates)

    try:
        validation_data = {k: v for k, v in merged_data.items() if k in AnnotatedRegestCreate.model_fields}

        if "ontology" in validation_data and validation_data["ontology"] is not None:
            ontology_link_obj: OntologyLink
            if isinstance(validation_data["ontology"], dict):
                ontology_link_obj = OntologyLink(**validation_data["ontology"])
            elif isinstance(validation_data["ontology"], OntologyLink):
                ontology_link_obj = validation_data["ontology"]
            else:
                raise ValueError("Invalid format for 'ontology' field: Must be a dictionary or OntologyLink instance.")
            
            if not ObjectId.is_valid(ontology_link_obj.ontology_collection_id):
                 raise ValueError(f"Invalid ObjectId format for ontology_collection_id in update: {ontology_link_obj.ontology_collection_id}")
            
            validation_data["ontology"] = ontology_link_obj.model_dump()

        if "annotator_id" in validation_data and validation_data["annotator_id"] is not None:
            if not ObjectId.is_valid(validation_data["annotator_id"]):
                raise ValueError(f"Invalid ObjectId format for annotator_id in update: {validation_data['annotator_id']}")
        
        AnnotatedRegestCreate(**validation_data)
    except Exception as e: 
        logger.error(f"Validation error for Annotated Regest update: {e}")
        raise 

    for key, value in updates.items():
        if key in ["regest_id", "created_at"]: 
            logger.warning(f"Attempted to change immutable/system-managed field '{key}' for annotated Regest {mongo_id}. Ignoring.")
            continue
        if key == "ontology":
            if value is None:
                update_doc["$set"][key] = None
            elif isinstance(value, dict):
                update_doc["$set"][key] = OntologyLink(**value).model_dump()
            else:
                logger.warning(f"Attempted to update 'ontology' with invalid type for annotated Regest {mongo_id}. Ignoring.")
                continue
        elif key in ["header_entities", "subentry_entities"] and isinstance(value, list):
            update_doc["$set"][key] = value
        elif key == "annotator_id":
            update_doc["$set"][key] = value
        else:
            update_doc["$set"][key] = value

    if not update_doc["$set"]:
        logger.warning(f"No valid fields to update provided for annotated Regest with mongo_id: {mongo_id}")
        return False

    try:
        result = await collection.update_one({"_id": object_id}, update_doc)
        if result.matched_count == 0:
            logger.warning(f"🔍 Annotated Regest with _id '{mongo_id}' not found for update.")
            return False
        if result.modified_count > 0:
            logger.info(f"✅ Annotated Regest entry '{mongo_id}' updated successfully.")
            return True
        else:
            logger.info(f"Annotated Regest entry '{mongo_id}' found but no changes applied (modified_count=0).")
            return False
    except Exception as e:
        logger.error(f"🔥 Error updating Annotated Regest entry '{mongo_id}': {e}", exc_info=True)
        return False

async def delete_annotated_regest(mongo_id: str) -> bool:
    """
    Deletes an annotated Regest entry from the database.

    Args:
        mongo_id (str): The MongoDB ObjectId (as a string) of the entry to delete.

    Returns:
        bool: True if the entry was deleted successfully, False otherwise.
    """
    if not ObjectId.is_valid(mongo_id):
        logger.error(f"❌ Invalid ObjectId format for mongo_id: {mongo_id}")
        return False

    collection = await get_collection(ANNOTATED_DB_NAME, ANNOTATED_COLLECTION_NAME)
    if collection is None:
        logger.error(f"❌ Failed to get collection '{ANNOTATED_COLLECTION_NAME}' for deletion.")
        return False

    object_id = ObjectId(mongo_id)
    try:
        result = await collection.delete_one({"_id": object_id})
        if result.deleted_count > 0:
            logger.info(f"✅ Annotated Regest entry '{mongo_id}' deleted successfully.")
            return True
        else:
            logger.warning(f"🔍 Annotated Regest entry with _id '{mongo_id}' not found for deletion.")
            return False
    except Exception as e:
        logger.error(f"🔥 Error deleting Annotated Regest entry '{mongo_id}': {e}", exc_info=True)
        return False

if __name__ == "__main__":
    import asyncio
    
    async def main():
        """print("\n--- Setting up dummy data for testing 'annotated' collection with cross-validation ---")

        dummy_regest_id = "10300630"
        regest_raw_exists = await rg_raw.get_regest_raw_by_regest_id(dummy_regest_id)
        if not regest_raw_exists:
            try:
                await rg_raw.add_regest_raw(rg_raw.RegestRawCreate(
                    id=dummy_regest_id, 
                    header="Erhardus (Gerardus) abb. mon. s. Lamperti in Sewn o. s. Ben. Salzeburg. dioc.", 
                    subentries=["Dummy subentry 1.", "Dummy subentry 2."]
                ))
                print(f"Created dummy raw regest: {dummy_regest_id}")
            except ValueError as e:
                print(f"Dummy raw regest '{dummy_regest_id}' already exists or failed to create: {e}")
                regest_raw_exists = await rg_raw.get_regest_raw_by_regest_id(dummy_regest_id)
        else:
            print(f"Dummy raw regest '{dummy_regest_id}' already exists.")

        dummy_user_email = "dummyannotator@example.com"
        dummy_user_id = None
        user_exists = await flask_mongo.get_user_by_username_or_email(dummy_user_email)
        if not user_exists:
            try:
                dummy_user_id = await flask_mongo.add_user(flask_mongo.UserCreate(
                    username="dummyannotator", 
                    email=dummy_user_email, 
                    password="SecureP@ssw0rd123!"
                ))
                print(f"Created dummy user: {dummy_user_id}")
            except ValueError as e:
                print(f"Dummy user '{dummy_user_email}' already exists or failed to create: {e}")
                user_exists = await flask_mongo.get_user_by_username_or_email(dummy_user_email)
                if user_exists: dummy_user_id = user_exists.id 
        else:
            dummy_user_id = user_exists.id
            print(f"Dummy user '{dummy_user_id}' already exists.")

        dummy_ontology_id = None
        ontology_linked_regest_id = dummy_regest_id 
        existing_ontologies = await ontologies.get_ontology_by_regest_id(ontology_linked_regest_id)
        if not existing_ontologies:
            try:
                dummy_ontology_id = await ontologies.add_ontology(ontologies.OntologyCreate(
                    regest_id=ontology_linked_regest_id,
                    explanation="Dummy ontology for annotation testing.",
                    ABox={"individual": "test_annotation"},
                    TBox={"class": "TestAnnotationClass"},
                    creator_id=dummy_user_id,
                    ontology_name="AnnotationTestOntology"
                ))
                print(f"Created dummy ontology: {dummy_ontology_id}")
            except ValueError as e:
                print(f"Dummy ontology for regest '{ontology_linked_regest_id}' already exists or failed to create: {e}")
                retrieved_ont = await ontologies.get_ontology_by_regest_id(ontology_linked_regest_id)
                if retrieved_ont: dummy_ontology_id = retrieved_ont[0].mongo_id
        else:
            dummy_ontology_id = existing_ontologies[0].mongo_id
            print(f"Dummy ontology '{dummy_ontology_id}' already exists for regest '{ontology_linked_regest_id}'.")

        if not (regest_raw_exists and regest_raw_exists.id == dummy_regest_id) or not dummy_user_id or not dummy_ontology_id:
            print("❌ Failed to set up all required dummy data. Cannot proceed with annotated tests.")
            await close_mongo_client()
            return

        print(f"\nInitialized with:")
        print(f"  Dummy Regest ID: {dummy_regest_id}")
        print(f"  Dummy User ID: {dummy_user_id}")
        print(f"  Dummy Ontology ID: {dummy_ontology_id}")

        file_path = <PATH TO ANNOTATED JSON FILE>
        
        print(f"\n--- Attempting to load and insert Annotated Regest data from {file_path} ---")
        
        if not os.path.exists(file_path):
            print(f"File '{file_path}' not found. Please place the JSON file in the same directory as '{os.path.basename(__file__)}'.")
            await close_mongo_client()
            return

        inserted_count = 0
        skipped_count = 0
        failed_count = 0

        try: 
            with open(file_path, 'r', encoding='utf-8') as f:
                json_data = json.load(f) # json_data will be a list of dictionaries

            if not isinstance(json_data, list):
                print(f"Error: Expected JSON data to be a list, but got {type(json_data)}")
                await close_mongo_client()
                return

            for entry_idx, entry_dict in enumerate(json_data): # Each 'entry_dict' is one annotated regest dictionary
                regest_id_from_json = entry_dict.get("id")
                if not regest_id_from_json:
                    logger.warning(f"Skipping entry {entry_idx}: Missing 'id' field in JSON entry.")
                    failed_count += 1
                    continue

                header_entities_raw = entry_dict.get("header", {}).get("entities", [])
                header_entities_for_pydantic = header_entities_raw

                all_subentry_entities_for_pydantic = []
                subentries_raw = entry_dict.get("subentries", [])
                for subentry_index, subentry_item in enumerate(subentries_raw):
                    subentry_entities_raw = subentry_item.get("entities", [])
                    for se_entity_raw in subentry_entities_raw:
                        entity_with_index = se_entity_raw.copy()
                        entity_with_index["subentry_index"] = subentry_index
                        all_subentry_entities_for_pydantic.append(entity_with_index)

                annotated_regest_data = AnnotatedRegestCreate(
                    version="0.1.2", 
                    regest_id=regest_id_from_json,
                    header_entities=header_entities_for_pydantic,
                    subentry_entities=all_subentry_entities_for_pydantic,
                    ontology=OntologyLink(ontology_collection_id=dummy_ontology_id) if entry_idx == 0 else None,
                    annotator_id=dummy_user_id if entry_idx == 0 else None
                )
                
                try:
                    mongo_id = await add_annotated_regest(annotated_regest_data)
                    if mongo_id:
                        logger.info(f"Successfully inserted Annotated Regest ID '{regest_id_from_json}'. MongoDB ID: {mongo_id}")
                        inserted_count += 1
                    else:
                        logger.error(f"Failed to insert Annotated Regest ID '{regest_id_from_json}' (no ID returned).")
                        failed_count += 1
                except ValueError as ve:
                    logger.info(f"Annotated Regest ID '{regest_id_from_json}' skipped (validation error): {ve}")
                    skipped_count += 1
                except Exception as e:
                    logger.error(f"Error processing Annotated Regest ID '{regest_id_from_json}': {e}", exc_info=True)
                    failed_count += 1

        except json.JSONDecodeError as e:
            logger.error(f"Error decoding JSON from {file_path}: {e}")
            failed_count += 1
        except Exception as e:
            logger.error(f"An unexpected error occurred while reading {file_path}: {e}", exc_info=True)
            failed_count += 1

        print(f"\n--- Summary of batch insertion for annotated data ---")
        print(f"Total Annotated Regests Inserted: {inserted_count}")
        print(f"Total Annotated Regests Skipped (e.g., validation error): {skipped_count}")
        print(f"Total Annotated Regests Failed: {failed_count}")

        print("\n--- Final Cleanup of dummy data ---")
        if regest_raw_exists and regest_raw_exists.mongo_id:
             await rg_raw.delete_regest_raw(regest_raw_exists.mongo_id)
             print(f"Cleaned up dummy raw regest: {regest_raw_exists.mongo_id}")
        if dummy_user_id:
            await flask_mongo.delete_user(dummy_user_id)
            print(f"Cleaned up dummy user: {dummy_user_id}")
        if dummy_ontology_id:
            await ontologies.delete_ontology(dummy_ontology_id)
            print(f"Cleaned up dummy ontology: {dummy_ontology_id}")

        await close_mongo_client()"""
        """
        delete = ['10300650', '10300649', '10300648', '10300647', '10300646', '10300645', '10300644', '10300643', '10300642', '10300641', '10300640', '10300639', '10300638','10300637', '10300636', '10300635', '10300634', '10300633', '10300632','10300631']
        for regest in delete:
            entry = await get_annotated_regest_by_regest_id(regest)
            await delete_annotated_regest(entry[0].mongo_id)"""

        test_regest_id_for_update = "10300643"
        regest = await get_annotated_regest_by_regest_id(test_regest_id_for_update)
        logger.info(regest)
        await close_mongo_client()

    asyncio.run(main())
