import logging
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any, Union
from bson import ObjectId
from pydantic import BaseModel, Field, ConfigDict, EmailStr
import sys
import os

script_dir = os.path.dirname(__file__)
project_root = os.path.abspath(os.path.join(script_dir, ".."))
sys.path.insert(0, project_root)
from src.database_connector import get_collection
import src.flask_mongo as flask_mongo
import src.RG_raw as rg_raw

logger = logging.getLogger(__name__)

ONTOLOGY_DB_NAME = os.getenv("MONGO_DB", "UserData")
ONTOLOGY_COLLECTION_NAME = os.getenv("ONTOLOGIES_COLLECTION", "ontologies")

class OntologyDataPayload(BaseModel):
    """Pydantic model for the detailed ontology content."""
    explanation: str = Field(..., description="Explanation part of the ontology")
    ABox: Union[Dict[str, Any], str] = Field(..., description="ABox (Assertional Box) of the ontology. Can be JSON object or string.")
    TBox: Union[Dict[str, Any], str] = Field(..., description="TBox (Terminological Box) of the ontology. Can be JSON object or string.")

class OntologyCreate(BaseModel):
    """Pydantic model for creating a new ontology entry."""
    regest_id: str = Field(..., description="Links to the 'id' field in the `RG_raw` collection")
    ontology_name: str = Field(..., min_length=1, description="Name of the ontology snippet")
    explanation: str = Field(..., description="A human-readable explanation of the ontology snippet")
    ABox: Union[Dict[str, Any], str] = Field(..., description="Actual OWL ABox content")
    TBox: Union[Dict[str, Any], str] = Field(..., description="Actual OWL TBox content")
    creator_id: str = Field(..., description="MongoDB ObjectId of the user who created this ontology snippet (links to `flask_mongo`'s `_id`)")
    version: Optional[str] = Field(None, description="(Optional) Version of the ontology snippet")

class OntologyInDB(OntologyCreate):
    """Pydantic model representing an ontology entry as stored in MongoDB."""
    mongo_id: str = Field(alias="_id")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(
        populate_by_name=True,
        json_encoders={ObjectId: str, datetime: lambda dt: dt.isoformat()},
        arbitrary_types_allowed=True
    )

async def add_ontology(ontology_data: OntologyCreate) -> Optional[str]:
    """
    Adds a new ontology entry to the database.

    Args:
        ontology_data (OntologyCreate): Pydantic model containing ontology details.

    Returns:
        Optional[str]: The MongoDB ObjectId (as a string) of the created entry, or None on failure.
    """
    collection = await get_collection(ONTOLOGY_DB_NAME, ONTOLOGY_COLLECTION_NAME)
    if collection is None:
        logger.error(f"❌ Failed to get collection '{ONTOLOGY_COLLECTION_NAME}' for ontology creation.")
        return None

    try:
        regest_exists = await rg_raw.get_regest_raw_by_regest_id(ontology_data.regest_id)
        if not regest_exists:
            raise ValueError(f"Referenced Regest with ID '{ontology_data.regest_id}' does not exist in 'RG_raw' collection.")
        logger.info(f"Regest ID '{ontology_data.regest_id}' validated successfully.")

        creator_exists = await flask_mongo.get_user_by_id(ontology_data.creator_id)
        if not creator_exists:
            raise ValueError(f"Referenced Creator with ID '{ontology_data.creator_id}' does not exist in 'flask_mongo' collection.")
        logger.info(f"Creator ID '{ontology_data.creator_id}' validated successfully.")

        ontology_doc = ontology_data.model_dump(by_alias=True, exclude_none=True)
        ontology_doc["created_at"] = datetime.now(timezone.utc)

        result = await collection.insert_one(ontology_doc)
        if result.inserted_id:
            logger.info(f"✅ Ontology created with ID: {result.inserted_id}")
            await flask_mongo.add_created_ontology_link(ontology_data.creator_id, str(result.inserted_id))
            return str(result.inserted_id)
        else:
            logger.error("❌ Ontology creation failed, no ID returned.")
            return None
    except ValueError as ve:
        logger.error(f"Validation error during ontology creation: {ve}")
        raise
    except Exception as e:
        logger.error(f"🔥 Error creating ontology: {e}", exc_info=True)
        return None

async def get_ontology_by_mongo_id(mongo_id: str) -> Optional[OntologyInDB]:
    """
    Retrieves an ontology entry by its MongoDB ObjectId (_id).

    Args:
        mongo_id (str): The MongoDB ObjectId (as a string) of the entry.

    Returns:
        Optional[OntologyInDB]: The Pydantic OntologyInDB model if found, None otherwise.
    """
    if not mongo_id:
        logger.warning("Attempted to get ontology with empty mongo_id.")
        return None

    collection = await get_collection(ONTOLOGY_DB_NAME, ONTOLOGY_COLLECTION_NAME)
    if collection is None:
        logger.error(f"❌ Failed to get collection '{ONTOLOGY_COLLECTION_NAME}' for retrieval.")
        return None

    try:
        if not ObjectId.is_valid(mongo_id):
            logger.error(f"❌ Invalid ObjectId format for mongo_id: {mongo_id}")
            return None

        object_id = ObjectId(mongo_id)
        ontology_data = await collection.find_one({"_id": object_id})

        if ontology_data:
            logger.info(f"✅ Ontology entry found with _id: {mongo_id}")
            if "_id" in ontology_data and isinstance(ontology_data["_id"], ObjectId):
                ontology_data["_id"] = str(ontology_data["_id"])
            return OntologyInDB(**ontology_data)
        else:
            logger.info(f"🔍 Ontology entry not found with _id: {mongo_id}")
            return None
    except Exception as e:
        logger.error(f"🔥 Error retrieving ontology entry by _id '{mongo_id}': {e}", exc_info=True)
        return None

async def get_ontology_by_regest_id(regest_id: str) -> List[OntologyInDB]:
    """
    Retrieves all ontology entries linked to a specific raw Regest ID.

    Args:
        regest_id (str): The 'id' field from the `RG_raw` collection that this ontology links to.

    Returns:
        List[OntologyInDB]: A list of Pydantic OntologyInDB models.
    """
    if not regest_id:
        logger.warning("Attempted to get ontologies with empty regest_id.")
        return []

    collection = await get_collection(ONTOLOGY_DB_NAME, ONTOLOGY_COLLECTION_NAME)
    if collection is None:
        logger.error(f"❌ Failed to get collection '{ONTOLOGY_COLLECTION_NAME}' for retrieval by regest_id.")
        return []

    try:
        cursor = collection.find({"regest_id": regest_id})
        ontology_entries = []
        async for doc in cursor:
            if "_id" in doc and isinstance(doc["_id"], ObjectId):
                doc["_id"] = str(doc["_id"])
            ontology_entries.append(OntologyInDB(**doc))
        logger.info(f"✅ Found {len(ontology_entries)} ontology entries for regest_id: {regest_id}")
        return ontology_entries
    except Exception as e:
        logger.error(f"🔥 Error retrieving ontology entries by regest_id '{regest_id}': {e}", exc_info=True)
        return []

async def update_ontology(mongo_id: str, updates: Dict[str, Any]) -> bool:
    """
    Updates an existing ontology entry.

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
        logger.warning(f"No updates provided for ontology with mongo_id: {mongo_id}")
        return False

    collection = await get_collection(ONTOLOGY_DB_NAME, ONTOLOGY_COLLECTION_NAME)
    if collection is None:
        logger.error(f"❌ Failed to get collection '{ONTOLOGY_COLLECTION_NAME}' for update.")
        return False

    object_id = ObjectId(mongo_id)
    update_doc = {"$set": {}}

    try:
        if "ABox" in updates and isinstance(updates["ABox"], dict):
            pass
        if "TBox" in updates and isinstance(updates["TBox"], dict):
            pass

        temp_ontology_create_dict = {k: v for k, v in updates.items() if k in OntologyCreate.model_fields}
        OntologyCreate(**temp_ontology_create_dict) 
    except Exception as e:
        logger.error(f"Validation error for ontology update: {e}")
        raise 

    for key, value in updates.items():
        if key in ["regest_id", "created_at", "creator_id"]:
            logger.warning(f"Attempted to change immutable/system-managed field '{key}' for ontology {mongo_id}. Ignoring.")
            continue
        update_doc["$set"][key] = value

    try:
        result = await collection.update_one({"_id": object_id}, update_doc)
        if result.matched_count == 0:
            logger.warning(f"🔍 Ontology with _id '{mongo_id}' not found for update.")
            return False
        if result.modified_count > 0:
            logger.info(f"✅ Ontology entry '{mongo_id}' updated successfully.")
            return True
        else:
            logger.info(f"Ontology entry '{mongo_id}' found but no changes applied (modified_count=0).")
            return False
    except Exception as e:
        logger.error(f"🔥 Error updating ontology entry '{mongo_id}': {e}", exc_info=True)
        return False

async def delete_ontology(mongo_id: str) -> bool:
    """
    Deletes an ontology entry from the database.

    Args:
        mongo_id (str): The MongoDB ObjectId (as a string) of the entry to delete.

    Returns:
        bool: True if the entry was deleted successfully, False otherwise.
    """
    if not ObjectId.is_valid(mongo_id):
        logger.error(f"❌ Invalid ObjectId format for mongo_id: {mongo_id}")
        return False

    collection = await get_collection(ONTOLOGY_DB_NAME, ONTOLOGY_COLLECTION_NAME)
    if collection is None:
        logger.error(f"❌ Failed to get collection '{ONTOLOGY_COLLECTION_NAME}' for deletion.")
        return False

    object_id = ObjectId(mongo_id)
    try:
        result = await collection.delete_one({"_id": object_id})
        if result.deleted_count > 0:
            logger.info(f"✅ Ontology entry '{mongo_id}' deleted successfully.")
            return True
        else:
            logger.warning(f"🔍 Ontology entry with _id '{mongo_id}' not found for deletion.")
            return False
    except Exception as e:
        logger.error(f"🔥 Error deleting ontology entry '{mongo_id}': {e}", exc_info=True)
        return False

if __name__ == "__main__":
    import asyncio

    async def main():
        print("\n--- Setting up dummy data for testing 'ontologies' collection ---")
        dummy_regest_id = "test_regest_for_ontology"

        dummy_user_id = None
        dummy_user_id = str(ObjectId())
        print(f"Using dummy user ID: {dummy_user_id}")
        print(f"Using dummy regest ID: {dummy_regest_id}")

        print("\n--- Testing Add Ontology ---")
        ontology_data = OntologyCreate(
            regest_id=dummy_regest_id,
            ontology_name="SampleOntology",
            explanation="This is a sample ontology created for testing purposes.",
            ABox={"individual1": "value1"}, 
            TBox={"class1": "definition1"}, 
            creator_id=dummy_user_id,
            version="0.1"
        )
        ontology_mongo_id = None
        try:
            ontology_mongo_id = await add_ontology(ontology_data)
            if ontology_mongo_id:
                print(f"Created Ontology with MongoDB ID: {ontology_mongo_id}")

                print("\n--- Testing Get Ontology by MongoDB ID ---")
                fetched_by_mongo_id = await get_ontology_by_mongo_id(ontology_mongo_id)
                if fetched_by_mongo_id:
                    print(f"Fetched Ontology name: {fetched_by_mongo_id.ontology_name}")
                else:
                    print("Ontology not found by MongoDB ID.")

                print("\n--- Testing Get Ontology by Regest ID ---")
                fetched_by_regest_id = await get_ontology_by_regest_id(dummy_regest_id)
                if fetched_by_regest_id:
                    print(f"Found {len(fetched_by_regest_id)} ontologies for regest_id {dummy_regest_id}.")
                    for entry in fetched_by_regest_id:
                        print(f"  - Name: {entry.ontology_name}, Creator: {entry.creator_id}")
                else:
                    print("Ontology not found by Regest ID.")

                print("\n--- Testing Update Ontology ---")
                update_success = await update_ontology(ontology_mongo_id, {"version": "0.2", "explanation": "Updated explanation."})
                print(f"Ontology update success: {update_success}")
                updated_ontology = await get_ontology_by_mongo_id(ontology_mongo_id)
                if updated_ontology:
                    print(f"Updated Ontology version: {updated_ontology.version}, explanation: {updated_ontology.explanation}")

                print("\n--- Testing Delete Ontology ---")
                delete_success = await delete_ontology(ontology_mongo_id)
                print(f"Ontology deletion success: {delete_success}")
                deleted_ontology = await get_ontology_by_mongo_id(ontology_mongo_id)
                print(f"Ontology still exists after deletion attempt: {deleted_ontology is not None}")

            else:
                print("Failed to create Ontology entry.")
        except ValueError as ve:
            print(f"Operation failed due to validation error: {ve}")
        except Exception as e:
            print(f"An unexpected error occurred: {e}")
        finally:
            from database_connector import close_mongo_client
            await close_mongo_client()

    asyncio.run(main())