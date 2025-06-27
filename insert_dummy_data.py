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

# We'll insert ontologies first to get their ObjectIds
dummy_ontologies = [
    {
        "regest_id": "10300057",
        "ontology_name": "Ontology for Regest 10300057 v1.0",
        "explanation": "Ontologie für Dummy-Regest 10300057 Version 1.0",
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
        "regest_id": "10300057",
        "ontology_name": "Ontology for Regest 10300057 v2.0",
        "explanation": "Erweiterte Ontologie für Dummy-Regest 10300057 Version 2.0",
        "tbox": {
            "classes": ["Person", "Ort", "Datum", "Ereignis"],
            "properties": ["hatName", "istGeboren", "istGestorben", "wohntIn", "nimmtTeilAn"]
        },
        "abox": {
            "instances": ["Johann_Schmidt", "München", "1445-03-15", "Hochzeit_1445"],
            "relations": [
                {"subject": "Johann_Schmidt", "predicate": "wohntIn", "object": "München"},
                {"subject": "Johann_Schmidt", "predicate": "nimmtTeilAn", "object": "Hochzeit_1445"}
            ]
        },
        "creator_id": "test_creator",
        "version": "v2.0"
    },
    {
        "regest_id": "10300643",
        "ontology_name": "Ontology for Regest 10300643 v1.0",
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

# Templates for annotations - we'll populate ontology links after inserting ontologies
# Fixed: subentry_entities is now List[List[Dict]] format to match Pydantic model
dummy_annotated_templates = [
    {
        "regest_id": "10300057",
        "version": "v1.0",
        "header_entities": [
            {"type": "Person", "value": "Johann Schmidt"},
            {"type": "Ort", "value": "München"}
        ],
        "subentry_entities": [
            {"type": "Datum", "value": "1445-03-15"},  # Flattened - no nested lists
            {"type": "Person", "value": "Maria Müller"}
        ],
        "ontology": None,  # Will be populated with ObjectId
        "annotator_id": "test_annotator"
    },
    {
        "regest_id": "10300057",
        "version": "v2.0",
        "header_entities": [
            {"type": "Person", "value": "Johann Schmidt"},
            {"type": "Ort", "value": "München"},
            {"type": "Ereignis", "value": "Hochzeit"}
        ],
        "subentry_entities": [
            {"type": "Datum", "value": "1445-03-15"}, 
            {"type": "Ereignis", "value": "Hochzeit_1445"},
            {"type": "Person", "value": "Maria Müller"}, 
            {"type": "Person", "value": "Braut"}
        ],
        "ontology": None,  # Will be populated with ObjectId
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
        "ontology": None,  # Will be populated with ObjectId
        "annotator_id": "test_annotator"
    },
    {
        "regest_id": "10301020",
        "version": "v1.0",
        "header_entities": [
            {"type": "Person", "value": "Test Person"},
            {"type": "Ort", "value": "Test Ort"}
        ],
        "subentry_entities": [
            {"type": "Datum", "value": "1447-01-01"}
        ],
        "ontology": None,  # No ontology for this one
        "annotator_id": "test_annotator"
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
    
    # Insert ontologies data first (to get ObjectIds for linking)
    print("\n=== Inserting ontologies data ===")
    await db["ontologies"].delete_many({})
    print("✅ Cleared existing ontologies data")
    
    ontology_id_map = {}  # Map (regest_id, version) -> ObjectId
    
    for dummy_ontology in dummy_ontologies:
        try:
            result = await db["ontologies"].insert_one(dummy_ontology)
            key = (dummy_ontology['regest_id'], dummy_ontology['version'])
            ontology_id_map[key] = str(result.inserted_id)
            print(f"✅ Dummy ontology for regest {dummy_ontology['regest_id']} v{dummy_ontology['version']} inserted with _id: {result.inserted_id}")
        except Exception as e:
            print(f"❌ Error inserting ontology for regest {dummy_ontology['regest_id']}: {e}")
    

    print("\n=== Inserting annotated data ===")
    await db["annotated"].delete_many({})
    print("✅ Cleared existing annotated data")
    
    for dummy_annotation in dummy_annotated_templates:
        try:
            # Link to ontology if one exists for this regest_id and version
            key = (dummy_annotation['regest_id'], dummy_annotation['version'])
            if key in ontology_id_map:
                dummy_annotation['ontology'] = {
                    "ontology_collection_id": ontology_id_map[key]
                }
                print(f"🔗 Linking annotation {dummy_annotation['regest_id']} v{dummy_annotation['version']} to ontology {ontology_id_map[key]}")
            
            result = await db["annotated"].insert_one(dummy_annotation)
            print(f"✅ Dummy annotation for regest {dummy_annotation['regest_id']} v{dummy_annotation['version']} inserted with _id: {result.inserted_id}")
        except Exception as e:
            print(f"❌ Error inserting annotation for regest {dummy_annotation['regest_id']}: {e}")
    
    # Verify what was inserted
    print("\n=== Verifying all inserted data ===")
    
    print("\n--- RG_raw collection ---")
    cursor = db["RG_raw"].find({})
    async for doc in cursor:
        print(f"Found regest: {doc['id']} - {doc['header'][:50]}...")
    
    print("\n--- annotated collection ---")
    cursor = db["annotated"].find({})
    async for doc in cursor:
        ontology_info = f" (linked to ontology: {doc['ontology']['ontology_collection_id']})" if doc.get('ontology') else " (no ontology)"
        print(f"Found annotation: {doc['regest_id']} v{doc['version']} - {len(doc['header_entities'])} header entities{ontology_info}")
        
        # Debug: Show subentry_entities structure
        print(f"  Subentry entities structure: {len(doc['subentry_entities'])} subentries")
        for i, subentry_ents in enumerate(doc['subentry_entities']):
            print(f"    Subentry {i+1}: {len(subentry_ents)} entities")
    
    print("\n--- ontologies collection ---")
    cursor = db["ontologies"].find({})
    async for doc in cursor:
        print(f"Found ontology: {doc['regest_id']} v{doc['version']} - {doc['explanation'][:50]}...")
    
    client.close()

if __name__ == "__main__":
    asyncio.run(main())