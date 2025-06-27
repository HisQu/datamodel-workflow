import asyncio
from motor.motor_asyncio import AsyncIOMotorClient

MONGO_URI = "mongodb://localhost:27017"
DB_NAME = "UserData"

dummy_regests = [
    {
        "id": "10300057", 
        "header": "Dies ist ein Dummy-Header für Regest 10300057",
        "subentries": [
            "Erste Untereinträge für Regest 10300057",
            "Zweite Untereinträge für Regest 10300057"
        ]
    },
    {
        "id": "10300643", 
        "header": "Dies ist ein Dummy-Header für Regest 10300643",
        "subentries": [
            "Erste Untereinträge für Regest 10300643",
            "Zweite Untereinträge für Regest 10300643",
            "Dritte Untereinträge für Regest 10300643"
        ]
    },
    {
        "id": "10301020",
        "header": "Dies ist ein Dummy-Header für Regest 10301020", 
        "subentries": [
            "Erste Untereinträge für Regest 10301020"
        ]
    }
]

dummy_annotated = [
    {
        "regest_id": "10300057",
        "version": "v1.0",
        "header_entities": [
            {"type": "Person", "value": "Johann Schmidt"},
            {"type": "Ort", "value": "München"}
        ],
        "subentry_entities": [
            {"type": "Datum", "value": "1445-03-15"},
            {"type": "Person", "value": "Maria Müller"}
        ],
        "ontology": None,
        "annotator_id": "test_annotator"
    },
    {
        "regest_id": "10300643",
        "version": "v1.0",
        "header_entities": [
            {"type": "Person", "value": "Heinrich Weber"},
            {"type": "Ort", "value": "Augsburg"}
        ],
        "subentry_entities": [
            {"type": "Datum", "value": "1446-07-22"},
            {"type": "Person", "value": "Anna Fischer"},
            {"type": "Institution", "value": "Kloster St. Georg"}
        ],
        "ontology": None,
        "annotator_id": "test_annotator"
    }
]

dummy_ontologies = [
    {
        "regest_id": "10300057",
        "ontology_name": "Ontology for Regest 10300057",  # Added required field
        "explanation": "Ontologie für Dummy-Regest 10300057",
        "tbox": {
            "classes": ["Person", "Ort", "Datum"],
            "properties": ["hatName", "istGeboren", "istGestorben", "wohntIn"]
        },
        "abox": {
            "instances": ["Johann_Schmidt", "München", "1445-03-15"],
            "relations": [
                {"subject": "Johann_Schmidt", "predicate": "wohntIn", "object": "München"}
            ]
        },
        "creator_id": "test_creator",
        "version": "v1.0"
    },
    {
        "regest_id": "10300643",
        "ontology_name": "Ontology for Regest 10300643",  # Added required field
        "explanation": "Ontologie für Dummy-Regest 10300643",
        "tbox": {
            "classes": ["Person", "Ort", "Institution", "Datum"],
            "properties": ["hatName", "istMitglied", "leitetInstitution"]
        },
        "abox": {
            "instances": ["Heinrich_Weber", "Anna_Fischer", "Augsburg", "Kloster_St_Georg"],
            "relations": [
                {"subject": "Heinrich_Weber", "predicate": "wohntIn", "object": "Augsburg"},
                {"subject": "Anna_Fischer", "predicate": "istMitglied", "object": "Kloster_St_Georg"}
            ]
        },
        "creator_id": "test_creator",
        "version": "v1.0"
    }
]

async def main():
    client = AsyncIOMotorClient(MONGO_URI)
    db = client[DB_NAME]
    
    # Insert RG_raw data
    print("=== Inserting RG_raw data ===")
    await db["RG_raw"].delete_many({})
    print("✅ Cleared existing RG_raw data")
    
    for dummy_regest in dummy_regests:
        try:
            result = await db["RG_raw"].insert_one(dummy_regest)
            print(f"✅ Dummy regest {dummy_regest['id']} inserted with _id: {result.inserted_id}")
        except Exception as e:
            print(f"❌ Error inserting regest {dummy_regest['id']}: {e}")
    
    # Insert annotated data
    print("\n=== Inserting annotated data ===")
    await db["annotated"].delete_many({})
    print("✅ Cleared existing annotated data")
    
    for dummy_annotation in dummy_annotated:
        try:
            result = await db["annotated"].insert_one(dummy_annotation)
            print(f"✅ Dummy annotation for regest {dummy_annotation['regest_id']} inserted with _id: {result.inserted_id}")
        except Exception as e:
            print(f"❌ Error inserting annotation for regest {dummy_annotation['regest_id']}: {e}")
    
    # Insert ontologies data
    print("\n=== Inserting ontologies data ===")
    await db["ontologies"].delete_many({})
    print("✅ Cleared existing ontologies data")
    
    for dummy_ontology in dummy_ontologies:
        try:
            result = await db["ontologies"].insert_one(dummy_ontology)
            print(f"✅ Dummy ontology for regest {dummy_ontology['regest_id']} inserted with _id: {result.inserted_id}")
        except Exception as e:
            print(f"❌ Error inserting ontology for regest {dummy_ontology['regest_id']}: {e}")
    
    # Verify what was inserted
    print("\n=== Verifying all inserted data ===")
    
    print("\n--- RG_raw collection ---")
    cursor = db["RG_raw"].find({})
    async for doc in cursor:
        print(f"Found regest: {doc['id']} - {doc['header'][:50]}...")
    
    print("\n--- annotated collection ---")
    cursor = db["annotated"].find({})
    async for doc in cursor:
        print(f"Found annotation: {doc['regest_id']} - {len(doc['header_entities'])} header entities")
    
    print("\n--- ontologies collection ---")
    cursor = db["ontologies"].find({})
    async for doc in cursor:
        print(f"Found ontology: {doc['regest_id']} - {doc['explanation'][:50]}...")
    
    client.close()

if __name__ == "__main__":
    asyncio.run(main())