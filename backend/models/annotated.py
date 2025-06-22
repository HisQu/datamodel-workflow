import logging
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from bson import ObjectId
from pydantic import BaseModel, Field, ConfigDict
import os
import sys

script_dir = os.path.dirname(__file__)
project_root = os.path.abspath(os.path.join(script_dir, "..", ".."))
sys.path.insert(0, project_root)
from backend.models.database_connector import get_collection
import backend.models.RG_raw as rg_raw
import backend.models.ontologies as ontologies
import backend.models.flask_mongo as flask_mongo

logger = logging.getLogger(__name__)

ANNOTATED_DB_NAME = os.getenv("MONGO_DB", "UserData")
ANNOTATED_COLLECTION_NAME = os.getenv("ANNOTATION_COLLECTION", "annotations")

class HeaderEntity(BaseModel):
    """Pydantic model for an entity found in the header."""
    type: str = Field(..., description="Type of entity (e.g., 'Amt', 'Person', 'Ort')")
    value: str = Field(..., description="The actual text value of the entity")

class SubentryEntity(BaseModel):
    """Pydantic model for an entity found in a subentry."""
    subentry_index: int = Field(..., description="Index of the subentry in the RG_raw's subentries array")
    type: str
    value: str

class OntologyLink(BaseModel):
    """Pydantic model for linking to an ontology snippet."""
    ontology_collection_id: str = Field(..., description="MongoDB ObjectId of a document in the 'ontologies' collection")

class AnnotatedRegestCreate(BaseModel):
    """Pydantic model for creating a new annotated Regest entry."""
    version: str = Field(..., description="Version of the annotation guidelines (e.g., '1.0')")
    regest_id: str = Field(..., description="Links to the 'id' field in the `RG_raw` collection")
    header_entities: List[HeaderEntity] = []
    subentry_entities: List[SubentryEntity] = []
    ontology: OntologyLink
    annotator_id: str = Field(..., description="MongoDB ObjectId of the user who performed the annotation (links to `flask_mongo`'s `_id`)")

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
        regest_exists = await rg_raw.get_regest_raw_by_regest_id()
        if not regest_exists:
            raise ValueError(f"Referenced Regest with ID '{annotation_data.regest_id}' does not exist in 'RG_raw' collection.")
        logger.info(f"Regest ID '{annotation_data.regest_id}' validated successfully.")

        ontology_exists = await ontologies.get_ontology_by_mongo_id(annotation_data.ontology.ontology_collection_id)
        if not ontology_exists:
            raise ValueError(f"Referenced Ontology with ID '{annotation_data.ontology.ontology_collection_id}' does not exist in 'ontologies' collection.")
        logger.info(f"Ontology ID '{annotation_data.ontology.ontology_collection_id}' validated successfully.")

        annotator_exists = await flask_mongo.get_user_by_id(annotation_data.annotator_id)
        if not annotator_exists:
            raise ValueError(f"Referenced Annotator with ID '{annotation_data.annotator_id}' does not exist in 'flask_mongo' collection.")
        logger.info(f"Annotator ID '{annotation_data.annotator_id}' validated successfully.")

        annotation_doc = annotation_data.model_dump(by_alias=True, exclude_none=True)
        annotation_doc["created_at"] = datetime.now(timezone.utc)

        if not ObjectId.is_valid(annotation_doc["ontology"]["ontology_collection_id"]):
            raise ValueError(f"Invalid ObjectId for ontology_collection_id: {annotation_doc['ontology']['ontology_collection_id']}")
        if not ObjectId.is_valid(annotation_doc["annotator_id"]):
            raise ValueError(f"Invalid ObjectId for annotator_id: {annotation_doc['annotator_id']}")

        result = await collection.insert_one(annotation_doc)
        if result.inserted_id:
            logger.info(f"✅ Annotated Regest entry created with ID: {result.inserted_id}")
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

    try:
        if "ontology" in updates and isinstance(updates["ontology"], dict):
            updates["ontology"] = OntologyLink(**updates["ontology"]).model_dump()
        if "header_entities" in updates and isinstance(updates["header_entities"], list):
            updates["header_entities"] = [HeaderEntity(**e).model_dump() for e in updates["header_entities"]]
        if "subentry_entities" in updates and isinstance(updates["subentry_entities"], list):
            updates["subentry_entities"] = [SubentryEntity(**e).model_dump() for e in updates["subentry_entities"]]

        AnnotatedRegestCreate(**{k: v for k, v in updates.items() if k in AnnotatedRegestCreate.model_fields})
    except Exception as e:
        logger.error(f"Validation error for Annotated Regest update: {e}")
        raise

    for key, value in updates.items():
        if key in ["regest_id", "created_at", "annotator_id"]:
            logger.warning(f"Attempted to change immutable/system-managed field '{key}' for annotated Regest {mongo_id}. Ignoring.")
            continue
        update_doc["$set"][key] = value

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
        print("\n--- Setting up dummy data for testing 'annotated' collection ---")
        dummy_regest_id = "test_regest_123"
        dummy_user_id = None
        dummy_ontology_id = None
        dummy_user_id = str(ObjectId())
        dummy_ontology_id = str(ObjectId())
        print(f"Using dummy user ID: {dummy_user_id}")
        print(f"Using dummy ontology ID: {dummy_ontology_id}")
        print(f"Using dummy regest ID: {dummy_regest_id}")


        # Test Add Annotated Regest
        print("\n--- Testing Add Annotated Regest ---")
        annotation_data = AnnotatedRegestCreate(
            version="1.0",
            regest_id=dummy_regest_id,
            header_entities=[
                HeaderEntity(type="Amt", value="Küster", start_offset=0, end_offset=6)
            ],
            subentry_entities=[],
            ontology=OntologyLink(ontology_collection_id=dummy_ontology_id),
            annotator_id=dummy_user_id
        )
        annotated_mongo_id = None
        try:
            annotated_mongo_id = await add_annotated_regest(annotation_data)
            if annotated_mongo_id:
                print(f"Created Annotated Regest with MongoDB ID: {annotated_mongo_id}")

                print("\n--- Testing Get Annotated Regest by MongoDB ID ---")
                fetched_by_mongo_id = await get_annotated_regest_by_mongo_id(annotated_mongo_id)
                if fetched_by_mongo_id:
                    print(f"Fetched Annotated Regest version: {fetched_by_mongo_id.version}")
                else:
                    print("Annotated Regest not found by MongoDB ID.")

                print("\n--- Testing Get Annotated Regest by Regest ID ---")
                fetched_by_regest_id = await get_annotated_regest_by_regest_id(dummy_regest_id)
                if fetched_by_regest_id:
                    print(f"Found {len(fetched_by_regest_id)} annotated entries for regest_id {dummy_regest_id}.")
                    for entry in fetched_by_regest_id:
                        print(f"  - Version: {entry.version}, Annotator: {entry.annotator_id}")
                else:
                    print("Annotated Regest not found by Regest ID.")

                print("\n--- Testing Update Annotated Regest ---")
                update_success = await update_annotated_regest(annotated_mongo_id, {"version": "1.1"})
                print(f"Annotated Regest update success: {update_success}")
                updated_annotated = await get_annotated_regest_by_mongo_id(annotated_mongo_id)
                if updated_annotated:
                    print(f"Updated Annotated Regest version: {updated_annotated.version}")

                print("\n--- Testing Delete Annotated Regest ---")
                delete_success = await delete_annotated_regest(annotated_mongo_id)
                print(f"Annotated Regest deletion success: {delete_success}")
                deleted_annotated = await get_annotated_regest_by_mongo_id(annotated_mongo_id)
                print(f"Annotated Regest still exists after deletion attempt: {deleted_annotated is not None}")

            else:
                print("Failed to create Annotated Regest entry.")
        except ValueError as ve:
            print(f"Operation failed due to validation error: {ve}")
        except Exception as e:
            print(f"An unexpected error occurred: {e}")
        finally:
            from database_connector import close_mongo_client
            await close_mongo_client()

    asyncio.run(main())