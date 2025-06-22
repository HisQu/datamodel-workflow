import logging
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from bson import ObjectId
from pydantic import BaseModel, Field, ConfigDict
import sys
import os
import json

script_dir = os.path.dirname(__file__)
project_root = os.path.abspath(os.path.join(script_dir, "..", ".."))
sys.path.insert(0, project_root)
from backend.models.database_connector import get_collection
from backend.models.database_connector import close_mongo_client

logger = logging.getLogger(__name__)

RG_RAW_DB_NAME = os.getenv("MONGO_DB", "UserData")
RG_RAW_COLLECTION_NAME = os.getenv("RG_RAW_COLLECTION", "RG_raw")

class RegestRawCreate(BaseModel):
    """Pydantic model for creating a new raw Regest entry."""
    id: str = Field(..., description="Unique string identifier for the Regest entry (e.g., '10301020')")
    header: str = Field(..., description="The main header text of the Regest")
    subentries: List[str] = Field(..., description="An array of sub-entries for the Regest")

class RegestRawInDB(RegestRawCreate):
    """Pydantic model representing a raw Regest entry as stored in MongoDB."""
    mongo_id: str = Field(alias="_id")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(
        populate_by_name=True,
        json_encoders={ObjectId: str, datetime: lambda dt: dt.isoformat()},
        arbitrary_types_allowed=True
    )

async def add_regest_raw(regest_data: RegestRawCreate) -> Optional[str]:
    """
    Adds a new raw Regest entry to the database.

    Args:
        regest_data (RegestRawCreate): Pydantic model containing raw Regest details.

    Returns:
        Optional[str]: The MongoDB ObjectId (as a string) of the created entry, or None on failure.
    """
    collection = await get_collection(RG_RAW_DB_NAME, RG_RAW_COLLECTION_NAME)
    if collection is None:
        logger.error(f"❌ Failed to get collection '{RG_RAW_COLLECTION_NAME}' for Regest creation.")
        return None

    if await collection.find_one({"id": regest_data.id}):
        logger.warning(f"Attempted to add duplicate Regest with id: {regest_data.id}")
        raise ValueError(f"Regest with id '{regest_data.id}' already exists.")

    try:
        regest_doc = regest_data.model_dump(by_alias=True, exclude_none=True)
        regest_doc["created_at"] = datetime.now(timezone.utc)

        result = await collection.insert_one(regest_doc)
        if result.inserted_id:
            logger.info(f"✅ Regest raw entry created with ID: {result.inserted_id}")
            return str(result.inserted_id)
        else:
            logger.error("❌ Regest raw entry creation failed, no ID returned.")
            return None
    except ValueError as ve:
        logger.error(f"Validation error during Regest raw creation: {ve}")
        raise
    except Exception as e:
        logger.error(f"🔥 Error creating Regest raw entry: {e}", exc_info=True)
        return None

async def get_regest_raw_by_mongo_id(mongo_id: str) -> Optional[RegestRawInDB]:
    """
    Retrieves a raw Regest entry by its MongoDB ObjectId (_id).

    Args:
        mongo_id (str): The MongoDB ObjectId (as a string) of the entry.

    Returns:
        Optional[RegestRawInDB]: The Pydantic RegestRawInDB model if found, None otherwise.
    """
    if not mongo_id:
        logger.warning("Attempted to get Regest raw with empty mongo_id.")
        return None

    collection = await get_collection(RG_RAW_DB_NAME, RG_RAW_COLLECTION_NAME)
    if collection is None:
        logger.error(f"❌ Failed to get collection '{RG_RAW_COLLECTION_NAME}' for retrieval.")
        return None

    try:
        if not ObjectId.is_valid(mongo_id):
            logger.error(f"❌ Invalid ObjectId format for mongo_id: {mongo_id}")
            return None

        object_id = ObjectId(mongo_id)
        regest_data = await collection.find_one({"_id": object_id})

        if regest_data:
            logger.info(f"✅ Regest raw entry found with _id: {mongo_id}")
            if "_id" in regest_data and isinstance(regest_data["_id"], ObjectId):
                regest_data["_id"] = str(regest_data["_id"])
            return RegestRawInDB(**regest_data)
        else:
            logger.info(f"🔍 Regest raw entry not found with _id: {mongo_id}")
            return None
    except Exception as e:
        logger.error(f"🔥 Error retrieving Regest raw entry by _id '{mongo_id}': {e}", exc_info=True)
        return None

async def get_regest_raw_by_regest_id(regest_id: str) -> Optional[RegestRawInDB]:
    """
    Retrieves a raw Regest entry by its custom 'id' field.

    Args:
        regest_id (str): The custom string ID of the Regest entry.

    Returns:
        Optional[RegestRawInDB]: The Pydantic RegestRawInDB model if found, None otherwise.
    """
    if not regest_id:
        logger.warning("Attempted to get Regest raw with empty regest_id.")
        return None

    collection = await get_collection(RG_RAW_DB_NAME, RG_RAW_COLLECTION_NAME)
    if collection is None:
        logger.error(f"❌ Failed to get collection '{RG_RAW_COLLECTION_NAME}' for retrieval by custom id.")
        return None

    try:
        regest_data = await collection.find_one({"id": regest_id})

        if regest_data:
            logger.info(f"✅ Regest raw entry found with custom id: {regest_id}")
            if "_id" in regest_data and isinstance(regest_data["_id"], ObjectId):
                regest_data["_id"] = str(regest_data["_id"])
            return RegestRawInDB(**regest_data)
        else:
            logger.info(f"🔍 Regest raw entry not found with custom id: {regest_id}")
            return None
    except Exception as e:
        logger.error(f"🔥 Error retrieving Regest raw entry by custom id '{regest_id}': {e}", exc_info=True)
        return None

async def update_regest_raw(mongo_id: str, updates: Dict[str, Any]) -> bool:
    """
    Updates an existing raw Regest entry.

    Args:
        mongo_id (str): The MongoDB ObjectId (as a string) of the Regest entry to update.
        updates (Dict[str, Any]): A dictionary containing the fields to update.

    Returns:
        bool: True if the entry was updated successfully, False otherwise.
    """
    if not ObjectId.is_valid(mongo_id):
        logger.error(f"❌ Invalid ObjectId format for mongo_id: {mongo_id}")
        return False
    if not updates:
        logger.warning(f"No updates provided for Regest raw with mongo_id: {mongo_id}")
        return False

    collection = await get_collection(RG_RAW_DB_NAME, RG_RAW_COLLECTION_NAME)
    if collection is None:
        logger.error(f"❌ Failed to get collection '{RG_RAW_COLLECTION_NAME}' for update.")
        return False

    object_id = ObjectId(mongo_id)
    update_doc = {"$set": {}}

    existing_regest = await get_regest_raw_by_mongo_id(mongo_id)
    if not existing_regest:
        logger.warning(f"🔍 Regest raw with _id '{mongo_id}' not found for update validation.")
        return False

    merged_data = existing_regest.model_dump(by_alias=False, exclude_none=True) 
    
    if "id" in updates and updates["id"] != merged_data["id"]:
        logger.warning(f"Attempted to change immutable 'id' field for Regest {mongo_id}. Ignoring change for 'id'.")
        updates.pop("id", None) 
    merged_data.update(updates)

    try:
        RegestRawCreate(**{k: v for k, v in merged_data.items() if k in RegestRawCreate.model_fields})
    except ValueError as ve:
        logger.error(f"Validation error for Regest raw update: {ve}")
        raise 

    for key, value in updates.items():
        if key == "id":
            continue
        update_doc["$set"][key] = value

    if not update_doc["$set"]:
        logger.warning(f"No valid fields to update provided for Regest raw with mongo_id: {mongo_id}")
        return False

    try:
        result = await collection.update_one({"_id": object_id}, update_doc)
        if result.matched_count == 0:
            logger.warning(f"🔍 Regest raw with _id '{mongo_id}' not found for update.")
            return False
        if result.modified_count > 0:
            logger.info(f"✅ Regest raw entry '{mongo_id}' updated successfully.")
            return True
        else:
            logger.info(f"Regest raw entry '{mongo_id}' found but no changes applied (modified_count=0).")
            return False
    except Exception as e:
        logger.error(f"🔥 Error updating Regest raw entry '{mongo_id}': {e}", exc_info=True)
        return False


async def delete_regest_raw(mongo_id: str) -> bool:
    """
    Deletes a raw Regest entry from the database.

    Args:
        mongo_id (str): The MongoDB ObjectId (as a string) of the entry to delete.

    Returns:
        bool: True if the entry was deleted successfully, False otherwise.
    """
    if not ObjectId.is_valid(mongo_id):
        logger.error(f"❌ Invalid ObjectId format for mongo_id: {mongo_id}")
        return False

    collection = await get_collection(RG_RAW_DB_NAME, RG_RAW_COLLECTION_NAME)
    if collection is None:
        logger.error(f"❌ Failed to get collection '{RG_RAW_COLLECTION_NAME}' for deletion.")
        return False

    object_id = ObjectId(mongo_id)
    try:
        result = await collection.delete_one({"_id": object_id})
        if result.deleted_count > 0:
            logger.info(f"✅ Regest raw entry '{mongo_id}' deleted successfully.")
            return True
        else:
            logger.warning(f"🔍 Regest raw entry with _id '{mongo_id}' not found for deletion.")
            return False
    except Exception as e:
        logger.error(f"🔥 Error deleting Regest raw entry '{mongo_id}': {e}", exc_info=True)
        return False

if __name__ == "__main__":
    import asyncio

    async def main():
        
        """json_files_directory = "/home/rebecca/Dokumente/informatik/5Semester/github/datamodel-workflow/RG_data/rg_json"

        print(f"\n--- Attempting to load and insert Regest Raw data from {json_files_directory} ---")
        
        # Ensure the directory exists
        if not os.path.exists(json_files_directory):
            print(f"Directory '{json_files_directory}' not found. Please create it and place rgN.json files inside.")
            return

        inserted_count = 0
        skipped_count = 0
        failed_count = 0

        for i in range(1, 11): 
            file_name = f"rg{i}.json"
            file_path = os.path.join(json_files_directory, file_name)

            if not os.path.exists(file_path):
                logger.warning(f"Skipping {file_name}: File not found.")
                continue

            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                for regest_id_key, regest_content in data.items():
                    header_text = regest_content.get("header", {}).get("text", "")
                    subentries_list = []
                    
                    # Ensure subentries exist and are iterable before processing
                    raw_subentries = regest_content.get("subentries", {})
                    if isinstance(raw_subentries, dict):
                        # Sort subentries by their numeric keys to maintain order
                        for key in sorted(raw_subentries, key=lambda k: int(k)):
                            subentry_text = raw_subentries[key].get("text", "")
                            if subentry_text:
                                subentries_list.append(subentry_text)
                    elif isinstance(raw_subentries, list):
                        # Handle cases where subentries might already be a list of strings directly
                        subentries_list.extend([s.get("text", "") if isinstance(s, dict) else s for s in raw_subentries if s])

                    regest_data_for_insert = RegestRawCreate(
                        id=regest_id_key,
                        header=header_text,
                        subentries=subentries_list
                    )
                    
                    try:
                        mongo_id = await add_regest_raw(regest_data_for_insert)
                        if mongo_id:
                            logger.info(f"Successfully inserted Regest ID '{regest_id_key}' from {file_name}.")
                            inserted_count += 1
                        else:
                            logger.error(f"Failed to insert Regest ID '{regest_id_key}' from {file_name} (no ID returned).")
                            failed_count += 1
                    except ValueError as ve:
                        logger.info(f"Regest ID '{regest_id_key}' from {file_name} already exists. Skipping. ({ve})")
                        skipped_count += 1
                    except Exception as e:
                        logger.error(f"Error processing Regest ID '{regest_id_key}' from {file_name}: {e}", exc_info=True)
                        failed_count += 1

            except json.JSONDecodeError as e:
                logger.error(f"Error decoding JSON from {file_name}: {e}")
                failed_count += 1
            except Exception as e:
                logger.error(f"An unexpected error occurred while reading {file_name}: {e}", exc_info=True)
                failed_count += 1

        print(f"\n--- Summary of batch insertion ---")
        print(f"Total Regests Inserted: {inserted_count}")
        print(f"Total Regests Skipped (already exists): {skipped_count}")
        print(f"Total Regests Failed: {failed_count}")"""
        
        test_regest_id_for_update = "10300057"
        regest = await get_regest_raw_by_regest_id(test_regest_id_for_update)
        logger.info(regest)
        await close_mongo_client()

    asyncio.run(main())