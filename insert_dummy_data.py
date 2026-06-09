import asyncio
from motor.motor_asyncio import AsyncIOMotorClient

MONGO_URI = "mongodb://localhost:27017"
DB_NAME = "UserData"

dummy_regests = [
    {
        "id": "10300057",
        "header": "Nicolaus de Brunsviga, clericus Hildesiensis diocesis, suplicat pro canonicatu et prebenda in ecclesia B. Marie Virginis Erfordiensis",
        "subentries": [
            "Post litem cum Henrico de Lippia et eius resignationem, conceditur Nicolaus. Testes fuerunt Johannes de Hamburgo, notarius, et Petrus de Lubeca, clericus. Actum 3. Mai 1426. Lib. Supp. 212 fol. 78v.",
            "Praemissis omnibus, Nicolaus recepit litteras apostolicas a curia Romana. Datum Romae, 10. März 1426. Arch. Vat. Reg. Supp. 203 f. 120r.",
        ],
    },
    {
        "id": "10300643",
        "header": "Dies ist ein Dummy-Header für Regest 10300643",
        "subentries": [
            "Erste Untereinträge für Regest 10300643",
            "Zweite Untereinträge für Regest 10300643",
            "Dritte Untereinträge für Regest 10300643",
        ],
    },
    {
        "id": "10301020",
        "header": "Dies ist ein Dummy-Header für Regest 10301020",
        "subentries": ["Erste Untereinträge für Regest 10301020"],
    },
    {
        "id": "10301004",
        "header": "Dies ist ein Dummy-Header für Regest 10301004",
        "subentries": [
            "1. Untereintrag für Regest 10301004",
            "2. Untereintrag für Regest 10301004",
        ],
    },
    {
        "id": "10301005",
        "header": "Dies ist ein Dummy-Header für Regest 10301005",
        "subentries": [
            "1. Untereintrag für Regest 10301005",
            "2. Untereintrag für Regest 10301005",
            "3. Untereintrag für Regest 10301005",
        ],
    },
    {
        "id": "10301006",
        "header": "Dies ist ein Dummy-Header für Regest 10301006",
        "subentries": ["1. Untereintrag für Regest 10301006"],
    },
    {
        "id": "10301007",
        "header": "Dies ist ein Dummy-Header für Regest 10301007",
        "subentries": [
            "1. Untereintrag für Regest 10301007",
            "2. Untereintrag für Regest 10301007",
        ],
    },
    {
        "id": "10301008",
        "header": "Dies ist ein Dummy-Header für Regest 10301008",
        "subentries": ["1. Untereintrag für Regest 10301008"],
    },
]

dummy_ontologies = [
    {
        "regest_id": "10300057",
        "ontology_name": "Ontology for Regest 10300057 v0.1.0",
        "explanation": "Ontologie für Dummy-Regest 10300057 Version 0.1.0",
        "tbox": "Class: Person\nClass: Church\nClass: SocialStatus\nObjectProperty: hasPosition\nObjectProperty: hasNobleStatus",
        "abox": "Individual: Ludovicus_Weber\n Types: Person\n Facts: isMemberOf Cistercian_Order",
        "creator_id": "test_creator",
        "version": "0.1.0",
    },
    {
        "regest_id": "10300057",
        "ontology_name": "Ontology for Regest 10300057 v0.2.0",
        "explanation": "Erweiterte Ontologie für Dummy-Regest 10300057 Version 0.2.0",
        "tbox": "Class: Person\nClass: Church\nClass: SocialStatus\nObjectProperty: hasPosition\nObjectProperty: hasNobleStatus",
        "abox": "Individual: Ludovicus_Weber\n Types: Person\n Facts: isMemberOf Cistercian_Order",
        "creator_id": "test_creator",
        "version": "0.2.0",
    },
    {
        "regest_id": "10300057",
        "ontology_name": "Ontology for Regest 10300057 v0.4.0",
        "explanation": "# Modellierung von Klerikern und Benefizienprozessen:\nDieses Modell bildet die kirchliche Laufbahn und den Erhalt von Pfründen ab, mit Bezug zu Zeugen, Orten, Diözesen und Quellen.",
        "tbox": """# TBOX
Class: Person
Class: Cleric SubClassOf Person
Class: Benefice
Class: Canonry SubClassOf Benefice
Class: Prebend SubClassOf Benefice
Class: Institution
Class: Church SubClassOf Institution
Class: Diocese SubClassOf Institution
Class: Office
Class: LegalAction
Class: Dispute SubClassOf LegalAction
Class: Resignation SubClassOf LegalAction
Class: Provision SubClassOf LegalAction
Class: Document
ObjectProperty: holdsOffice Domain Person Range Office
ObjectProperty: belongsToDiocese Domain Person Range Diocese
ObjectProperty: receivesProvision Domain Person Range Provision
ObjectProperty: involvedInDispute Domain Person Range Dispute
ObjectProperty: witnessTo Domain Person Range LegalAction
ObjectProperty: issuedBy Domain Document Range Institution
DataProperty: eventDate Domain LegalAction Range xsd:date
DataProperty: sourceRef Domain LegalAction Range xsd:string
""",
        "abox": """# ABOX
Individual: Nicolaus_de_Brunsviga
  Types: Person, Cleric
  Facts: belongsToDiocese Diocese_Hildesheim, receivesProvision Provision_Nicolaus, involvedInDispute Dispute_NicHenricus

Individual: Henricus_de_Lippia
  Types: Person
  Facts: involvedInDispute Dispute_NicHenricus

Individual: Johannes_de_Hamburgo
  Types: Person
  Facts: witnessTo Provision_Nicolaus

Individual: Petrus_de_Lubeca
  Types: Person, Cleric
  Facts: witnessTo Provision_Nicolaus

Individual: BMV_Erfurt
  Types: Church
  Facts: locatedIn Erfurt

Individual: Diocese_Hildesheim
  Types: Diocese

Individual: Provision_Nicolaus
  Types: Provision
  Facts: eventDate "1426-05-03"^^xsd:date, sourceRef "Lib. Supp. 212 fol. 78v."

Individual: Dispute_NicHenricus
  Types: Dispute

Individual: Apostolic_Letter_1426
  Types: Document
  Facts: issuedBy Curia_Romana
""",
        "creator_id": "test_creator",
        "version": "0.4.0",
    },
    {
        "regest_id": "10300643",
        "ontology_name": "Ontology for Regest 10300643 v1.0",
        "explanation": "Ontologie für Dummy-Regest 10300643",
        "tbox": "Class: Person\nClass: Church\nClass: SocialStatus\nObjectProperty: hasPosition\nObjectProperty: hasNobleStatus",
        "abox": "Individual: Ludovicus_Weber\n Types: Person\n Facts: isMemberOf Cistercian_Order",
        "creator_id": "test_creator",
        "version": "1.0",
    },
    {
        "regest_id": "10301005",
        "ontology_name": "Ontology for Regest 10301005 v1.0",
        "explanation": "Test-Ontologie zu Ämtern und Daten",
        "tbox": "Class: Person\nClass: Amt\nClass: Datum\nObjectProperty: holdsOffice",
        "abox": "Individual: Nikolaus_Test\n Types: Person\n Facts: holdsOffice Propst",
        "creator_id": "test_creator",
        "version": "1.0",
    },
    {
        "regest_id": "10301007",
        "ontology_name": "Ontology for Regest 10301007 v1.0",
        "explanation": "Einfachstrukturierte Ontologie mit Datum und Ort",
        "tbox": "Class: Person\nClass: Ort\nClass: Datum\nObjectProperty: locatedAt",
        "abox": "Individual: Anna_Schmidt\n Types: Person\n Facts: locatedAt Regensburg",
        "creator_id": "test_creator",
        "version": "1.0",
    },
]

dummy_annotated_templates = [
    {
        "regest_id": "10300057",
        "version": "0.1.0",
        "header_entities": [
            {"type": "Person", "value": "Johann Schmidt"},
            {"type": "Ort", "value": "München"},
        ],
        "subentry_entities": [
            {"type": "Datum", "value": "1445-03-15", "subentry_index": 0},
            {"type": "Person", "value": "Maria Müller", "subentry_index": 0},
        ],
        "ontology": None,
        "annotator_id": "test_annotator",
    },
    {
        "regest_id": "10300057",
        "version": "0.2.0",
        "header_entities": [
            {"type": "Person", "value": "Johann Schmidt"},
            {"type": "Ort", "value": "München"},
            {"type": "Ereignis", "value": "Hochzeit"},
        ],
        "subentry_entities": [
            {"type": "Datum", "value": "1445-03-15", "subentry_index": 0},
            {"type": "Ereignis", "value": "Hochzeit_1445", "subentry_index": 0},
            {"type": "Person", "value": "Maria Müller", "subentry_index": 0},
            {"type": "Person", "value": "Braut", "subentry_index": 0},
        ],
        "ontology": None,
        "annotator_id": "test_annotator",
    },
    {
        "regest_id": "10300057",
        "version": "0.4.0",
        "header_entities": [
            {"type": "Person", "value": "Nicolaus de Brunsviga"},
            {"type": "GeistlicherStand", "value": "clericus"},
            {"type": "Diözese", "value": "Hildesiensis diocesis"},
            {"type": "KirchlichesAmt", "value": "canonicatu et prebenda"},
            {"type": "Institution", "value": "ecclesia B. Marie Virginis Erfordiensis"},
            {"type": "Patrozinium", "value": "B. Marie Virginis"},
            {"type": "Ort", "value": "Erfordiensis"},
        ],
        "subentry_entities": [
            # First subentry (index 0)
            {"type": "Rechtsvorgang", "value": "litem", "subentry_index": 0},
            {"type": "Person", "value": "Henrico de Lippia", "subentry_index": 0},
            {"type": "Rechtsvorgang", "value": "resignationem", "subentry_index": 0},
            {"type": "Person", "value": "Nicolaus", "subentry_index": 0},
            {"type": "Person", "value": "Johannes de Hamburgo", "subentry_index": 0},
            {"type": "Amt", "value": "notarius", "subentry_index": 0},
            {"type": "Person", "value": "Petrus de Lubeca", "subentry_index": 0},
            {"type": "GeistlicherStand", "value": "clericus", "subentry_index": 0},
            {"type": "Datum", "value": "3. Mai 1426", "subentry_index": 0},
            {
                "type": "Quelle",
                "value": "Lib. Supp. 212 fol. 78v.",
                "subentry_index": 0,
            },
            # Second subentry (index 1)
            {"type": "Ort", "value": "Romae", "subentry_index": 1},
            {"type": "Datum", "value": "10. März 1426", "subentry_index": 1},
            {
                "type": "Quelle",
                "value": "Arch. Vat. Reg. Supp. 203 f. 120r.",
                "subentry_index": 1,
            },
        ],
        "ontology": None,
        "annotator_id": "test_annotator",
        "competency_questions": [
            "Wer ist Nicolaus de Brunsviga und aus welcher Diözese stammt er?",
            "Für welches kirchliche Amt bewarb sich Nicolaus?",
            "Mit wem hatte Nicolaus eine rechtliche Auseinandersetzung?",
            "Wer bezeugte die Provision?",
            "Wann wurde die Provision erteilt und wo ist sie dokumentiert?",
            "Woher stammen die apostolischen Briefe und wann wurden sie ausgestellt?",
        ],
        "annotation_guideline_delta": {
            "version": "0.4.0",
            "changes_summary": "Erweiterung um die Modellierung von Dokumenten, neuen Rollen (z.B. notarius), sowie die Trennung von Patrozinien und Orten bei Kirchenbezeichnungen.",
        },
    },
    {
        "regest_id": "10300643",
        "version": "1.0",
        "header_entities": [
            {"type": "Person", "value": "Heinrich Weber"},
            {"type": "Ort", "value": "Augsburg"},
        ],
        "subentry_entities": [
            {"type": "Datum", "value": "1446-07-22", "subentry_index": 0},
            {"type": "Person", "value": "Anna Fischer", "subentry_index": 0},
            {"type": "Institution", "value": "Kloster St. Georg", "subentry_index": 0},
        ],
        "ontology": None,
        "annotator_id": "test_annotator",
    },
    {
        "regest_id": "10301020",
        "version": "1.0",
        "header_entities": [
            {"type": "Person", "value": "Test Person"},
            {"type": "Ort", "value": "Test Ort"},
        ],
        "subentry_entities": [
            {"type": "Datum", "value": "1447-01-01", "subentry_index": 0}
        ],
        "ontology": None,
        "annotator_id": "test_annotator",
    },
    {
        "regest_id": "10301005",
        "version": "1.0",
        "header_entities": [
            {"type": "Person", "value": "Nikolaus Test"},
            {"type": "Amt", "value": "Propst"},
        ],
        "subentry_entities": [
            {"type": "Datum", "value": "1449-12-01", "subentry_index": 0},
            {"type": "Ort", "value": "Salzburg", "subentry_index": 0},
        ],
        "ontology": None,
        "annotator_id": "test_annotator",
    },
    {
        "regest_id": "10301007",
        "version": "1.0",
        "header_entities": [
            {"type": "Person", "value": "Anna Schmidt"},
            {"type": "Ort", "value": "Regensburg"},
        ],
        "subentry_entities": [
            {"type": "Datum", "value": "1451-06-10", "subentry_index": 0},
            {"type": "Quelle", "value": "Testarchiv A-1", "subentry_index": 0},
        ],
        "ontology": None,
        "annotator_id": "test_annotator",
    },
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
            print(
                f"✅ Dummy regest {dummy_regest['id']} inserted with _id: {result.inserted_id}"
            )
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
            key = (dummy_ontology["regest_id"], dummy_ontology["version"])
            ontology_id_map[key] = str(result.inserted_id)
            print(
                f"✅ Dummy ontology for regest {dummy_ontology['regest_id']} v{dummy_ontology['version']} inserted with _id: {result.inserted_id}"
            )
        except Exception as e:
            print(
                f"❌ Error inserting ontology for regest {dummy_ontology['regest_id']}: {e}"
            )

    print("\n=== Inserting annotated data ===")
    await db["annotations"].delete_many({})
    print("✅ Cleared existing annotated data")

    for dummy_annotation in dummy_annotated_templates:
        try:
            # Link to ontology if one exists for this regest_id and version
            key = (dummy_annotation["regest_id"], dummy_annotation["version"])
            if key in ontology_id_map:
                dummy_annotation["ontology"] = {
                    "ontology_collection_id": ontology_id_map[key]
                }
                print(
                    f"🔗 Linking annotation {dummy_annotation['regest_id']} v{dummy_annotation['version']} to ontology {ontology_id_map[key]}"
                )

            result = await db["annotations"].insert_one(dummy_annotation)
            print(
                f"✅ Dummy annotation for regest {dummy_annotation['regest_id']} v{dummy_annotation['version']} inserted with _id: {result.inserted_id}"
            )
        except Exception as e:
            print(
                f"❌ Error inserting annotation for regest {dummy_annotation['regest_id']}: {e}"
            )

    # Verify what was inserted
    print("\n=== Verifying all inserted data ===")

    print("\n--- RG_raw collection ---")
    cursor = db["RG_raw"].find({})
    async for doc in cursor:
        print(f"Found regest: {doc['id']} - {doc['header'][:50]}...")

    print("\n--- annotated collection ---")
    cursor = db["annotations"].find({})
    async for doc in cursor:
        ontology_info = (
            f" (linked to ontology: {doc['ontology']['ontology_collection_id']})"
            if doc.get("ontology")
            else " (no ontology)"
        )
        print(
            f"Found annotation: {doc['regest_id']} v{doc['version']} - {len(doc['header_entities'])} header entities{ontology_info}"
        )

        # Debug: Show subentry_entities structure
        print(
            f"  Subentry entities structure: {len(doc['subentry_entities'])} subentries"
        )
        for i, subentry_ents in enumerate(doc["subentry_entities"]):
            print(f"    Subentry {i + 1}: {len(subentry_ents)} entities")

    print("\n--- ontologies collection ---")
    cursor = db["ontologies"].find({})
    async for doc in cursor:
        print(
            f"Found ontology: {doc['regest_id']} v{doc['version']} - {doc['explanation'][:50]}..."
        )

    client.close()


if __name__ == "__main__":
    asyncio.run(main())
