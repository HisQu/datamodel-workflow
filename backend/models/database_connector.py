# database_connector.py
import os
import logging
import asyncio
from typing import Dict, Any, Optional
from pymongo import AsyncMongoClient 
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
logger.info(f"DEBUG: MONGO_URI loaded: {MONGO_URI}")

_mongo_client: Optional[AsyncMongoClient] = None 
_db_cache: Dict[str, Any] = {}

async def get_mongo_client() -> AsyncMongoClient:
    """
    Asynchronously gets a shared MongoDB client instance.
    Initializes it if it doesn't exist and attempts to connect.

    Raises:
        RuntimeError: If connection to MongoDB fails or times out.
    """
    global _mongo_client
    if _mongo_client is None:
        try:
            logger.info(f"Attempting to connect to MongoDB at {MONGO_URI}...")
            _mongo_client = AsyncMongoClient(MONGO_URI)
            await asyncio.wait_for(_mongo_client.admin.command("ping"), timeout=5.0) 
            logger.info("✅ Successfully connected to MongoDB.")
        except asyncio.TimeoutError:
            logger.critical(
                f"❌ Critical error: MongoDB connection timed out after 5 seconds at {MONGO_URI}"
            )
            _mongo_client = None
            raise RuntimeError(f"Failed to connect to MongoDB: Connection timed out")
        except Exception as e:
            logger.critical(
                f"❌ Critical error connecting to MongoDB at {MONGO_URI}: {e}"
            )
            _mongo_client = None
            raise RuntimeError(f"Failed to connect to MongoDB: {e}")
    return _mongo_client

async def get_db(db_name: str) -> Any:
    """
    Asynchronously gets a MongoDB database instance from the shared client.
    Caches database instances for reuse.

    Args:
        db_name (str): The name of the database to retrieve.

    Returns:
        Any: The MongoDB database instance.

    Raises:
        RuntimeError: If there's an error accessing the database.
    """
    if db_name in _db_cache:
        logger.debug(f"Retrieved database '{db_name}' from cache.")
        return _db_cache[db_name]

    try:
        client = await get_mongo_client()
        db = client[db_name]
        _db_cache[db_name] = db
        logger.debug(f"✅ Successfully accessed database '{db_name}'.")
        return db
    except Exception as e:
        logger.error(f"❌ Error getting database '{db_name}': {e}")
        raise RuntimeError(f"Failed to access database '{db_name}': {e}")

async def get_collection(db_name: str, collection_name: str) -> Any:
    """
    Asynchronously gets a MongoDB collection from a specified database.

    Args:
        db_name (str): The name of the database.
        collection_name (str): The name of the collection to retrieve.

    Returns:
        Any: The MongoDB collection instance, or None if an error occurs.
    """
    try:
        db = await get_db(db_name=db_name)
        collection = db[collection_name]
        logger.debug(
            f"✅ Successfully accessed collection '{collection_name}' in '{db_name}'."
        )
        return collection
    except Exception as e:
        logger.error(
            f"❌ Error getting collection '{collection_name}' from database '{db_name}': {e}"
        )
        return None

async def close_mongo_client():
    """
    Closes the global MongoDB client instance.
    """
    global _mongo_client
    if _mongo_client:
        await _mongo_client.close()
        _mongo_client = None
        logger.info("MongoDB client closed.")

if __name__ == "__main__":
    async def test_connection():
        try:
            client = await get_mongo_client()
            logger.info(f"MongoDB client: {client}")
            db = await get_db("UserData")
            logger.info(f"Test database: {db.name}")
            collection = await get_collection("UserData", "flask_mongo")
            logger.info(f"Test collection: {collection.name}")
        except RuntimeError as e:
            logger.error(f"Test failed: {e}")
        finally:
            await close_mongo_client()

    asyncio.run(test_connection())
