# Local-first-Vektorsuche für hierarchische historische Dokumentkorpora

## Empfehlung auf einen Blick

Für die beschriebenen Randbedingungen – Python, CPU-only, wenig RAM, Laptop-tauglich, kein Java, bis etwa eine Million kurze Segmente, sehr flexible hierarchische Suchbereiche und Modellaufrufe ausschließlich vom Rechner des Nutzers – würde ich **keine klassische „Vector Database“ als alleinige Wahrheitsschicht** einsetzen. Die robusteste Architektur ist eine Trennung aus relationaler Scope-/Versionslogik und einem austauschbaren Vektorindex:

> **SQLite als kanonische Metadaten-, Hierarchie-, Scope- und Manifest-Schicht + USearch als memory-mapped HNSW-Index für breite ANN-Suchen + exakte Vektorsuche für kleine/restriktive Scopes.**

`sqlite-vec` ist dabei eine sehr gute optionale Exact-Search-Komponente. Es läuft überall, wo SQLite läuft, unterstützt Float-, Int8- und Binärvektoren sowie Metadata-/Partition-Key-Spalten und hat keine zusätzliche Serverkomponente. Es ist allerdings weiterhin pre-v1 und sollte deshalb nicht die einzige langfristige Index-Abstraktion im Anwendungscode sein. citeturn19view2 USearch ergänzt genau das, was SQLite fehlt: HNSW, Memory-Mapping des Index statt vollständigem Laden in den RAM, mehrere reduzierte Vektordatentypen, inkrementelle Änderungen und Cross-Platform-Support. citeturn19view3

Für die Embeddings würde ich **nicht vorab einen Gewinner fest verdrahten**. Für Frühneuhochdeutsch und besonders historisches/mittelalterliches Latein gibt es keine belastbare Benchmarklage, aus der sich ein heutiges allgemeines Embedding-Modell eindeutig ableiten ließe. Moderne multilingual Benchmarks sind nur ein Proxy; historische Normalisierungsliteratur zeigt zudem, dass Vorverarbeitung stark korpus- und aufgabenabhängig ist. citeturn22search2turn22search30

Mein erster produktiver Bake-off wäre:

| Kandidat | Betrieb | Dimension für Test | Warum testen? | Listenpreis Embedding |
|---|---:|---:|---|---:|
| **Voyage `voyage-4-large`** | API vom PC | **512** | stärkster Voyage-General-/Multilingual-Kandidat; mit `voyage-4-nano` kompatibler Embeddingraum | **$0,12 / 1M Tokens** |
| **Voyage `voyage-4`** | API vom PC | **512** | Kosten-/Qualitätsmittelpunkt | **$0,06 / 1M Tokens** |
| **Voyage `voyage-4-nano`** | lokal CPU | **512** | 0,3B-Klasse, Apache-2.0, multilingual, 256–2048 Dimensionen | keine API-Kosten |
| **OpenAI `text-embedding-3-large`** | API vom PC | **512** | starker nichtenglischer API-Baseline | **$0,13 / 1M Tokens** |
| **OpenAI `text-embedding-3-small`** | API vom PC | **512** | sehr billiger API-Baseline | **$0,02 / 1M Tokens** |
| **`multilingual-e5-small`** | lokal CPU | 384 | älter, aber deutlich leichter; guter „minimal RAM“-Baseline | keine API-Kosten |

OpenAI unterstützt bei den `text-embedding-3`-Modellen eine Reduktion der Ausgabedimension über den `dimensions`-Parameter; standardmäßig sind es 1536 bei `text-embedding-3-small` und 3072 bei `text-embedding-3-large`. OpenAI beschreibt `text-embedding-3-large` als sein leistungsfähigstes Embedding-Modell für englische wie nichtenglische Aufgaben. citeturn1search0turn7view0turn7view2 Voyage bietet bei der 4er-Familie 256, 512, 1024 und 2048 Dimensionen und bezeichnet `voyage-4-large` als seinen stärksten General-/Multilingual-Retriever. citeturn18search18

Besonders interessant für die lokale Architektur ist ein Merkmal der Voyage-4-Familie: Voyage gibt ausdrücklich an, dass `voyage-4-large`, `voyage-4`, `voyage-4-lite` und das offene `voyage-4-nano` **denselben kompatiblen Embeddingraum** verwenden. Damit kann beispielsweise ein Nutzer die Korpusvektoren einmal auf seinem PC über `voyage-4-large` erzeugen und spätere Query-Vektoren lokal mit `voyage-4-nano` erzeugen, ohne den Korpus neu zu indexieren. Das sollte selbstverständlich noch auf dem eigenen historischen Korpus auf Recall-Verlust getestet werden, ist architektonisch aber ungewöhnlich gut passend. citeturn19view1turn18search18

Die restlichen Entscheidungen würde ich so treffen:

**Index lebt standardmäßig auf dem PC.** Der Server liefert Korpustexte, Dokumentversionen und Manifeste; der Desktop-Worker expandiert, embeddet, cached und indexiert. Ein Server darf fertige Vektor-/Index-Artefakte speichern oder sogar anhand eines vom PC berechneten Query-Vektors suchen, aber er benötigt weder Modell noch API-Key.

**Abkürzungsexpansion bleibt eine explizite, versionierte Pipeline-Stufe, wird aber nicht ungeprüft als „immer besser“ angenommen.** Historische Textnormalisierung ist empirisch stark aufgabenabhängig; die Literatur kennt regelbasierte, distanzbasierte, statistische und neuronale Verfahren, ohne einen universellen Sieger. citeturn22search2

**Few-shot-Selektion wird nicht similarity-only.** Erst semantisch ähnliche Kandidaten holen, danach Label-/Strukturabdeckung erzwingen und unter den verbleibenden Slots Diversität beispielsweise mit MMR herstellen. Ähnlichkeitsbasierte Demonstrationsselektion schlägt Random-Selektion in etablierten ICL-Experimenten deutlich; zugleich zeigt semantisches Parsing, dass strukturelle Diversität bei Kompositionsproblemen zusätzlichen Nutzen bringt. citeturn21search4turn21search1turn21search6

## Embedding-Modelle für Latein und historisches Deutsch

Die wichtigste Erkenntnis ist zunächst ökonomisch: **Bei einer Million kurzer Segmente sind API-Embeddings viel billiger, als die Segmentzahl zunächst vermuten lässt.** Entscheidend sind Tokens, nicht Dokumente.

Nimmt man als Planungswert **100 Tokens pro Segment**, sind eine Million Segmente 100 Millionen Input-Tokens. Bei den derzeitigen Listenpreisen vom 19. Oktober 2026 ergibt sich:

| Modell | Preis / 1M Tokens | 1M Segmente × 50 Tokens | × 100 Tokens | × 200 Tokens |
|---|---:|---:|---:|---:|
| OpenAI `text-embedding-3-small` | $0,02 | **$1** | **$2** | **$4** |
| OpenAI `text-embedding-3-large` | $0,13 | **$6,50** | **$13** | **$26** |
| Voyage `voyage-4-lite` | $0,02 | **$1** | **$2** | **$4** |
| Voyage `voyage-4` | $0,06 | **$3** | **$6** | **$12** |
| Voyage `voyage-4-large` | $0,12 | **$6** | **$12** | **$24** |

Die OpenAI-Preise stammen aus der aktuellen Modell-Dokumentation. citeturn7view0turn7view2 Voyage berechnet ebenfalls pro Token; laut aktueller Preisseite sind die ersten 200 Millionen Tokens der Voyage-4-Familie pro Account derzeit sogar kostenfrei, bevor die genannten Preise greifen. Das ist eine aktuelle Produktkondition und sollte nicht als dauerhaftes Architekturmerkmal betrachtet werden. citeturn18search10

Damit ist die wesentliche Schlussfolgerung: **API-Kosten sind für dieses Korpus wahrscheinlich kein rationaler Grund, ein qualitativ schlechteres lokales Modell auszuwählen.** Lokalität sollte primär wegen Datenschutz, Offline-Fähigkeit, reproduzierbarer Unabhängigkeit oder fehlender Netzanbindung gewählt werden.

`voyage-4-nano` ist für den Offline-Fall derzeit besonders interessant. Der offizielle Model Card nennt Multilingual-Support, 32k Kontext, insgesamt ungefähr 0,3 Milliarden Parameter und Apache-2.0. Das Modell wurde mit Matryoshka Representation Learning trainiert und kann auf 2048, 1024, 512 oder 256 Dimensionen gekürzt werden; außerdem unterstützt der Model Card Float32, Int8, UInt8 und binäre Ausgabeformen. citeturn19view1 Bei CPU-Betrieb ist deshalb **512 Dimensionen als erster Testpunkt** sinnvoll: groß genug, um nicht sofort aggressiv zu komprimieren, aber viermal kleiner als ein 2048-dimensionaler Float32-Index.

Eine kleine aktuelle Dokumentationsfalle sollte explizit abgefangen werden: Die Voyage-API-Dokumentation listet für `voyage-4-nano` 1024 als Defaultdimension, während der Hugging-Face-Model-Card für die lokale Sentence-Transformers-Nutzung 2048 als Standardausgabe beschreibt. Daher sollte die Anwendung die Dimension **niemals implizit übernehmen**, sondern im Modellfingerprint und im Code explizit auf beispielsweise 512 setzen. citeturn18search18turn19view1

Für modernes Deutsch gibt es zumindest unabhängige neuere Evidenz, dass `voyage-4-nano` trotz seiner Größe konkurrenzfähig ist: Eine 2026 veröffentlichte Untersuchung europäischer Dense-Retriever berichtet starke Resultate des Modells auf mehreren deutschen Aufgaben. Das ist hilfreiche Evidenz für **modernes** Deutsch, nicht für frühneuzeitliche Orthographie. citeturn9search11 Ein weiteres aktuelles Embedding-Paper beschreibt `voyage-4-nano` als besonders starken Retriever unter Modellen unter 500 Millionen Parametern, allerdings mit höherer Ausgangsdimension als das dort verglichene Jina-Nano-Modell. citeturn18search1

Für historisches Latein ist die Evidenz wesentlich schwächer. Die zentrale Gefahr ist, generische „multilingual“-Scores mit Kompetenz auf Abbreviaturen, diplomatischen Transkriptionen, nichtstandardisierter Graphie oder mittelalterlichem Latein gleichzusetzen. Das wäre nicht gerechtfertigt. Deshalb sollte die Modellentscheidung **vor** dem Einbetten der Million Segmente über einen kleinen Domänenbenchmark getroffen werden.

Ich würde dafür etwa 1.000–3.000 menschlich bzw. editionsseitig überprüfte Fälle zusammenstellen:

| Teilbenchmark | Beispiel | Hauptmetrik |
|---|---|---|
| Passage retrieval | historischer Query → relevante Segmente | nDCG@10, Recall@10, MRR |
| Äquivalenz | zwei Varianten derselben bzw. verschiedener Passage | PR-AUC, F1 am gewählten Threshold |
| Abbreviaturrobustheit | abgekürzt ↔ ausgeschrieben | Recall@k / Rang |
| Sprach-/Epochenrobustheit | Latein, Fnhd., Mischformen, Jahrhunderte | Metrik je Stratum |
| Few-shot usefulness | ausgewählte Beispiele → Extraktionsmodell | End-to-end micro/macro F1 |

Die Splits müssen dabei **auf Dokumentebene** erfolgen. Segmentweise zufälliges Splitten würde nahezu identische Untereinträge desselben Dokuments auf Train/Test verteilen und die tatsächliche Generalisierung überschätzen.

Mein Modellentscheid wäre anschließend nicht „höchster MTEB-Wert“, sondern:

> Wähle das kleinste/billigste Modell, dessen domänenspezifischer Recall und Downstream-F1 statistisch nicht relevant hinter dem besten Kandidaten liegen.

So kann beispielsweise `voyage-4` statt `large` gewinnen oder ein kleiner lokaler E5-Baseline vollkommen ausreichend sein.

## Indexbibliotheken und Scope-Filtering

Die Anforderungen an den Index sind ungewöhnlicher als die reine Korpusgröße. Eine Million Vektoren ist heute nicht besonders groß; **beliebige dynamische hierarchische Scopes** sind die schwierigere Eigenschaft. Ein Nutzer soll gleichzeitig „nur dieses Dokument“, „alle Heads“, „Subentries vom Typ X in 300 ausgewählten Dokumenten“ oder Kombinationen davon abfragen können. Dafür ist ein reiner ANN-Index ohne relationale Scope-Schicht unpraktisch.

Die folgende Bewertung betrachtet deshalb nicht nur rohe ANN-Geschwindigkeit, sondern gerade Filtersemantik, RAM und Änderungskosten:

| Backend | RAM / Disk | Filter nach Hierarchie | Änderungen | Plattform / Lizenz | Einschätzung |
|---|---|---|---|---|---|
| **sqlite-vec** | disk-backed; kein ANN-Graph; Float/Int8/Binary | **sehr gut** für SQLite-nahe Metadata-/Partition-Filter | Inserts/Deletes einfach | Win/macOS/Linux; MIT/Apache-2.0 | **Ideal für Exact Search und kleine Scopes** |
| **USearch** | **mmap HNSW**, bf16/f16/int8 möglich | Filterprädikat möglich, Metadaten besser extern in SQLite | Add/Delete, persistierbar | Win/macOS/Linux; Apache-2.0 | **Beste Ergänzung zu SQLite** |
| **LanceDB** | disk-native; IVF/HNSW + Quantisierung | **sehr gut**, SQL-artige Prefilter + Scalar Indexes | Update/Delete; periodische Indexpflege | Desktop-Plattformen; Apache-2.0 | **beste Single-Store-Alternative** |
| **hnswlib** | klassischer HNSW primär RAM-orientiert | Callable-Filter, aber keine echte Metadaten-DB | Add/Update/mark-delete | Cross-platform native; Apache-2.0 | schnell, aber schwächer für Low-RAM/Scopes |
| **FAISS CPU** | Flat/IVF/HNSW/PQ; sehr flexibel | Metadata extern; ID-Filter je Indextyp | stark indextypabhängig | MIT; Windows in CI besonders testen | technisch stark, viel eigener Glue-Code |
| **DuckDB VSS** | HNSW muss derzeit komplett in RAM | SQL gut | Inserts/Updates/Deletes, aber Persistence problematisch | MIT | **derzeit nicht für diesen Produktivfall** |
| **Qdrant local** | persistenter Python-Local-Mode vorhanden | reichhaltige Payload-Filter | gut | Apache-2.0 | Local Mode eher Prototyp; Servermodus stärker |

`sqlite-vec` ist inzwischen weit mehr als nur ein BLOB-Distance-Helper: Die offizielle Dokumentation nennt Float-, Int8- und Binärvektoren sowie Metadata-, Auxiliary- und Partition-Key-Spalten; die Erweiterung ist reines C ohne zusätzliche Abhängigkeiten und läuft auf Linux, macOS, Windows, WASM und sogar Raspberry Pi. Sie wird jedoch ausdrücklich weiterhin als pre-v1 bezeichnet. citeturn19view2 Das macht sie sehr attraktiv als kleine, transparente Exact-Komponente, aber ich würde die Anwendung hinter einem eigenen `VectorIndex`-Interface halten.

USearch ist für die zweite Ebene attraktiver als hnswlib, weil der Index **memory-mapped geöffnet werden kann**, ohne ihn vollständig in den Prozess-RAM zu laden. Die offizielle Implementierung unterstützt HNSW, serialisierte und memory-mapped Indizes, Löschungen und reduzierte Datentypen wie BF16/F16/Int8. Metadatenverwaltung ist bewusst nicht sein Schwerpunkt; genau deshalb passt die Kombination mit SQLite gut. citeturn19view3

LanceDB ist die ernsthafteste Alternative, wenn nur **ein** Storage-System gewünscht wird. Seine Python-API unterstützt unterschiedliche Vector-Index-Konfigurationen einschließlich IVF- und HNSW-Varianten, Scalar Indexes für Metadaten und explizites Prefiltering vor der Vektorsuche. `update()` und `delete()` gehören ebenfalls zur eingebetteten API. citeturn14search22 Für dieses Projekt würde ich SQLite+USearch dennoch leicht vorziehen, weil die Hierarchie, Corpus-Manifeste, Content-Hashes, arbiträre Dokumentmengen und andere Forschungsmetadaten ohnehin perfekt in ein relationales Schema passen und der ANN-Index dann ein vollständig regenerierbarer Cache bleibt.

DuckDB VSS sieht auf den ersten Blick ähnlich attraktiv aus, scheidet unter den genannten RAM-/Robustheitsbedingungen derzeit jedoch aus. Die aktuelle DuckDB-Dokumentation bezeichnet die VSS-Erweiterung weiter als experimentell; nur Float32-Vektoren werden unterstützt, der HNSW-Index ist nicht buffer-managed und muss vollständig in den RAM passen. Persistente HNSW-Indizes benötigen weiterhin ein experimentelles Flag, und DuckDB warnt explizit vor Produktionsnutzung dieser Persistence wegen WAL-/Recovery-Problemen. Zudem wird der persistente Index bei einem Checkpoint vollständig serialisiert, statt nur inkrementelle Änderungen zu schreiben. citeturn14search16turn14search9 Inserts, Updates und Deletes im laufenden Index werden unterstützt, gelöschte Knoten müssen aber später kompaktiert werden. citeturn14search9

Qdrant muss man in zwei Produkte auseinanderhalten. `QdrantClient(path="...")` bietet tatsächlich einen persistenten in-process Local Mode ohne laufenden Qdrant-Server; Qdrant selbst bezeichnet diesen Modus allerdings primär als Entwicklungs-, Prototyping- und Testmodus und empfiehlt beim Skalieren den Wechsel in den Serverbetrieb. citeturn16search2 Der vollständige Qdrant-Server ist dagegen für diesen Anwendungsfall technisch sehr gut ausgestattet: Payload-Indexes unterstützen Filterfelder, HNSW kann filter-aware suchen und Quantisierung/on-disk-Optionen sind vorgesehen. citeturn15search15turn15search28 Er wäre meine Wahl, falls ein zusätzlicher lokaler Rust-Daemon akzeptabel wäre. Für ein wirklich eingebettetes Python-Desktop-Werkzeug ist er unnötig schwer.

hnswlib bleibt ein solider Benchmark-Baseline: HNSW, Updates und Python-Support sind etabliert, aber Metadatenfilter sind nicht seine Stärke und der klassische Nutzungsmodus ist stärker RAM-orientiert als der mmap-Ansatz von USearch. citeturn12view3

FAISS ist algorithmisch der flexibelste Werkzeugkasten: Flat Search, IVF, HNSW und Product Quantization lassen sich sehr fein abstimmen. Für das konkrete Produktproblem ist diese Stärke aber zugleich Aufwand: relationale Hierarchie- und Scope-Logik müsste vollständig außerhalb von FAISS gepflegt und je nach Indextyp auf ID-Selektoren bzw. eigene Kandidatenlogik abgebildet werden. Als Benchmark-Engine ist FAISS hervorragend; als primärer Anwendungs-Store würde ich es hier nicht wählen. Das offizielle Projekt steht unter MIT-Lizenz: [FAISS Repository](https://github.com/facebookresearch/faiss).

Für die übrigen Lizenzquellen: [LanceDB](https://github.com/lancedb/lancedb), [hnswlib](https://github.com/nmslib/hnswlib), [USearch](https://github.com/unum-cloud/usearch), [sqlite-vec](https://github.com/asg017/sqlite-vec), [Qdrant](https://github.com/qdrant/qdrant) und [DuckDB](https://github.com/duckdb/duckdb).

**Build-Zeiten würde ich nicht als feste Minutenwerte spezifizieren.** Bei HNSW hängen sie massiv von CPU, Dimension, `M` und `ef_construction` ab; DuckDB dokumentiert beispielsweise explizit, dass höheres `ef_construction` die Bauzeit zugunsten der Genauigkeit erhöht. citeturn14search9 Statt eines fiktiven Laptop-Benchmarks sollte das Repository einen reproduzierbaren 100k-/1M-Benchmark enthalten. Wichtig für die Architektur ist die Größenordnung: sqlite-vec/Flat Search hat praktisch **keinen separaten ANN-Build**, HNSW muss einen Graphen konstruieren, und IVF/PQ benötigt zusätzlich Training bzw. Partitionierung.

## Vorgeschlagene Pipeline und Scope-Strategie

Die Pipeline sollte deterministisch in einzelne, cachebare Artefakte zerlegt werden:

```text
serverseitiger Corpus-Manifest
        │
        ▼
lokaler Sync / Versions-Diff
        │
        ▼
Originalsegment
        │
        ├──> source_hash
        │
        ▼
Abkürzungs-/Normalisierungspipeline
        │
        ├──> expanded_text + Provenienz + expansion_hash
        │
        ▼
Embedding-Cache auf dem PC
        │
        ├──> model_fingerprint + embedding_key
        │
        ▼
SQLite
  ├── Dokumentbaum / Eltern-Kind-Beziehungen
  ├── Typen / Labels / Dokumentauswahl
  ├── Versionen / Hashes
  └── segment_id ↔ vector_id
        │
        ├───────────────┐
        ▼               ▼
 Exact Search        USearch HNSW
 kleine Scopes       große Scopes
        │               │
        └───────┬───────┘
                ▼
          exact rerank
                │
                ▼
  ähnliche Passage / Equivalence candidates
                │
                ▼
   Few-shot: Coverage + MMR
```

Das SQLite-Schema sollte mindestens `document_id`, `document_version`, `segment_id`, `parent_id`, einen materialisierten Hierarchiepfad, `segment_type`, `subtype`, `ordinal`, Sprach-/Quellenmetadaten sowie die drei Hashes für Original, expandierte Eingabe und Embedding enthalten.

Für einen Scope wird **nicht** für jede denkbare Teilmenge ein eigener Vektorindex gebaut. Stattdessen kompiliert SQLite den Scope dynamisch in eine Menge von `vector_id`s. Bei einer Million IDs kann eine reine Bitmaske die Scope-Mitgliedschaft in nur rund **122 KiB** repräsentieren; bei 160.000 Segmenten sind es knapp 20 KiB. Damit ist selbst eine temporäre Scope-Maske trivial klein.

Danach sollte die Suchstrategie von der **Kandidatengröße C**, nicht von der Gesamtgröße N abhängen:

```python
if scope_cardinality <= exact_threshold:
    # z. B. per sqlite-vec oder mmap + NumPy
    results = exact_search(query_vector, scoped_ids)
else:
    # breite Suche
    candidates = ann_search(
        query_vector,
        scope_filter,
        overfetch=k * overfetch_factor,
    )
    results = exact_rerank(candidates)
```

`exact_threshold` sollte nicht hart aus der Literatur übernommen werden. Ein brauchbarer Startwert wäre beispielsweise **20.000–50.000 Kandidaten**, danach wird er anhand der Zielhardware kalibriert. Das ist besonders wichtig, weil ein restriktiver Filter ein HNSW-Verfahren in einen ungünstigen Betriebsmodus bringen kann: Wenn nur ein winziger Teil der Knoten gültig ist, ist es oft einfacher und zuverlässiger, diese wenigen Vektoren direkt auszurechnen.

Das ergibt für die beschriebenen Scopes eine natürliche Regel:

| Scope | Suchweg |
|---|---|
| ein Dokument / ein kleiner Ast | exact |
| einige Dokumente / bestimmter Subentry-Typ | meist exact |
| alle Heads | je tatsächlicher Anzahl exact oder ANN |
| mehrere hunderttausend Segmente | HNSW + Scope-Filter + exact rerank |
| Gesamtkorpus | HNSW + exact rerank |

Für **Near-Duplicate/Equivalence** würde ich ANN nie als endgültigen Klassifikator betrachten. Dense Search erzeugt Kandidaten; danach folgt mindestens ein exaktes Cosine-Reranking und, wo sinnvoll, ein billiges textuelles Zweitsignal wie normalisierte Edit-Distanz oder Token-/Character-n-gram-Ähnlichkeit. Der Cosine-Threshold wird auf Goldpaaren pro Embedding-/Expansion-Version kalibriert. Ein Wert wie `0.90` oder `0.95` ist **nicht modellübergreifend semantisch definiert**.

Dasselbe gilt für Hierarchie: Für ein Head-vs-Subentry-Experiment sollten `segment_type` und `parent_id` echte Metadaten bleiben. Es ist wesentlich einfacher, einen SQL-Scope zu ändern, als eine Familie vorab partitionierter Vektorindizes synchron zu halten.

## Local-first, Versionierung und inkrementelles Caching

Der **PC des Nutzers sollte Build Authority sein**. Das folgt nicht nur aus der Key-Anforderung, sondern reduziert auch die Serverkomplexität:

```text
Server
  corpus/
    manifest-<corpus-root>.json
    documents/...
  optional-artifacts/
    ...

                  HTTPS / sync
                      │
                      ▼

User-PC
  metadata.sqlite
  embedding-cache/
  vector-shards/
  index/
  API key im lokalen Keychain/ENV
```

Der Server muss niemals OpenAI-, Voyage- oder andere Nutzer-Credentials sehen. API- oder lokale Model-Inferenz findet nur auf dem PC statt. Das fertige Vektorergebnis ist normales numerisches Anwendungsdatenmaterial; ob man es anschließend auf den Server hochlädt, ist eine separate Datenschutz-/Sharingentscheidung.

Ich würde vier Hash-Ebenen einführen.

**Quellsegment:**

```text
source_hash =
    SHA256(
        segmentation_version
        || canonical_UTF8_original_text
    )
```

Dabei sollte „canonical“ nur technisch harmlose Transformationen wie festgelegte Unicode-Normalisierung und Zeilenendungen meinen. Historische Schreibweisen dürfen nicht stillschweigend verändert werden.

**Expansion:**

```text
expansion_key =
    SHA256(
        source_hash
        || expansion_pipeline_version
        || dictionary_hash
        || rules_hash
        || optional_llm_model_and_prompt_fingerprint
    )
```

**Embedding:**

```text
embedding_key =
    SHA256(
        expanded_text_hash
        || provider
        || model_id
        || model_revision
        || dimensions
        || document/query_mode
        || preprocessing_fingerprint
    )
```

`document/query_mode` ist wichtig: Moderne Retrievalmodelle wie Voyage verwenden unterschiedliche Query- und Dokumentprompts; beim lokalen `voyage-4-nano` übernehmen `encode_query` und `encode_document` diese Rollen explizit. citeturn19view1

**Dokument und Korpus:**

```text
document_version_hash =
    MerkleHash(
        document_metadata,
        ordered_segment_tree
    )

corpus_root =
    SHA256(
        sorted(document_id, document_version_hash)
    )
```

Damit sieht ein Update beispielsweise so aus:

```text
Corpus V41:
    doc A -> hash A7
    doc B -> hash B3
    doc C -> hash C9

Corpus V42:
    doc A -> hash A7       unchanged
    doc B -> hash B4       changed
    doc C -> hash C9       unchanged
```

Nur B wird differenziert. Und selbst in B werden nur Segmente neu embedded, deren `embedding_key` neu ist. Wird ein unveränderter Text lediglich an eine andere Position im Baum verschoben, kann derselbe gecachte Embedding-Vektor wiederverwendet werden.

Eine wichtige Feinheit ist dabei:

> **Embeddings deduplizieren, Indexeinträge nicht zwangsläufig.**

Wenn derselbe Text in fünf Dokumenten vorkommt, sollte der API-Aufruf nur einmal stattfinden. Für die Suchlogik können dennoch fünf `segment_id`-Einträge mit demselben numerischen Vektor sinnvoll sein, weil jedes Auftreten andere Eltern, Dokumentversionen und Scopes besitzt. Das macht hierarchische Filterung erheblich einfacher.

Die Embedding-Caches würde ich nicht als eine Million `.npy`-Dateien speichern. Besser sind append-only Shards:

```text
cache/
  manifest.sqlite

  vectors/
    000000.f16
    000001.f16
    ...
```

SQLite speichert `embedding_key → shard, offset, dimension, dtype`. Die Indizes selbst sind **Derived Artifacts**:

```text
index_artifact_id =
    SHA256(
        corpus_root
        || embedding_model_fingerprint
        || backend_name_and_version
        || index_parameters
        || schema_version
    )
```

Ein verteilter Paketstand könnte enthalten:

```text
metadata.sqlite
vectors-0000.f16
vectors-0001.f16
ann.usearch
manifest.json
checksums.sha256
```

Dabei sind die Vektorshards und das Manifest wertvoller als die konkrete HNSW-Datei. Ändert sich die Indexbibliothek oder stellt sich binäre Inkompatibilität heraus, wird nur der ANN-Index neu erzeugt; die teuren Modellaufrufe sind weiterhin gecacht.

Updates sollten transaktional als neue Generation entstehen:

```text
index.tmp.<new-root>/
       ↓ validate
       ↓ fsync/checksum
atomic rename
       ↓
index.<new-root>/
```

Der alte Stand bleibt bis nach erfolgreicher Aktivierung erhalten. Damit kann ein Stromausfall während eines Laptop-Builds weder die einzige Embeddingkopie noch den letzten funktionierenden Index zerstören.

Ein serverseitiger Index ist trotzdem möglich, beispielsweise bei mehreren Nutzern:

```text
PC: Query → Embedding
               │
               │ nur Query-Vektor + Scope
               ▼
Server: Vektorsuche → segment_ids
```

Damit erfüllt man weiterhin die Forderung, dass der Modellaufruf vom Nutzer-PC ausgeht. Allerdings gibt man Query-Vektoren an den Server weiter und erhöht dessen Betriebs- und RAM-Verantwortung. Daher würde ich dies als **Multi-User-Profil**, nicht als Default implementieren.

## Abkürzungsexpansion vor dem Embedding

Die wissenschaftlich ehrliche Antwort auf „hilft Expansion?“ lautet:

> **Plausibel ja, aber für genau diese Kombination aus historischen Latein-/Deutschsegmenten und modernen Sentence Embeddings nicht ausreichend publiziert, um es ohne A/B-Test als gegeben anzunehmen.**

Die historische Normalisierungsliteratur unterstützt vor allem die Aussage, dass es keinen universellen Normalisierer gibt. Eine große Vergleichsstudie untersucht regelbasierte Methoden, Edit-/Distanzverfahren, statistische Verfahren und neuronale Encoder-Decoder über acht Sprachen und findet gerade keine einfache allgemeingültige State-of-the-Art-Regel. citeturn22search2 Kontextuelle Normalisierung ist ebenfalls ein eigenes Forschungsproblem; neuere Arbeiten weisen darauf hin, dass wortisolierte Verfahren bei ambigen historischen Formen prinzipielle Grenzen besitzen. citeturn22search30 Für mittel-/historisches Deutsch gibt es sogar explizite Untersuchungen dazu, ob Normalisierung nachgelagerte Dokumentklassifikation verbessert – ein weiterer Grund, Downstream-Effekte direkt zu messen statt Normalisierungsgenauigkeit mit Retrievalqualität gleichzusetzen. citeturn22search26

Für Embeddings gibt es zwei gegenläufige Mechanismen.

Expansion kann helfen, weil beispielsweise:

```text
"eccl. s. mar."
        ↓
"ecclesia sanctae Mariae"
```

eine moderne bzw. normalisierte semantische Repräsentation leichter mit einer ausgeschriebenen Suchpassage aus einer anderen Edition in Verbindung bringen kann. Gleichzeitig erzeugt eine falsche Kontextauflösung:

```text
"cap."
  ├─ capitulum?
  ├─ capella?
  └─ capellanus?
```

einen semantisch selbstbewussteren, aber falschen Input. Ein moderner Subword-Encoder kann dagegen zumindest einen Teil der ursprünglichen Formähnlichkeit bewahren.

Daher würde ich **drei Ansichten** im Benchmark führen:

```text
A  original
B  deterministic-expanded
C  original + expanded
```

Optional kommt hinzu:

```text
D  normalize(E(original) + α E(expanded))
```

Das Doppel-Embedding D kostet bei API-Nutzung etwa das Doppelte an Embedding-Tokens, kann danach aber zu nur einem gespeicherten Vektor kombiniert werden. Es lohnt sich nur, wenn der Benchmark einen klaren Gewinn zeigt.

Die eigentliche Expansion würde ich stufenweise ausführen.

**Dictionary/Rules zuerst.** Quelle, Epoche, Sprache und Segmenttyp können unterschiedliche Lexika bekommen. Jede Expansion erhält Provenienz:

```json
{
  "surface": "dñi",
  "expansion": "domini",
  "method": "dictionary",
  "dictionary_version": "latin-chancery-v7",
  "confidence": 1.0
}
```

Das ist billig, deterministisch und vollständig cachebar. Für häufige, eindeutige Abbreviaturen ist das die beste Produktionsstufe.

**Kontextregeln zweitens.** Beispielsweise kann die Kombination aus unmittelbar benachbarten Tokens, grammatischen Endungen und Dokumenttyp mehrere Dictionarykandidaten disambiguieren. Das bleibt deterministisch und versionsfähig.

**LLM nur für ungelöste Fälle.** Der Aufruf findet gemäß Architektur auf dem Nutzer-PC statt, wird mit Modell-, Prompt- und Kontextversion in den Hash aufgenommen und anschließend permanent gecacht. Ich würde LLM-Expansion nicht für jede triviale Abkürzung verwenden: Sie erhöht Kosten, Varianz und die Gefahr stiller editorischer Interpretation.

Originaltext und Expansion dürfen nie gegeneinander überschrieben werden. Das Datenmodell sollte mindestens enthalten:

```text
surface_text
expanded_text
expansion_annotations
expansion_pipeline_version
```

Für eine belastbare Evaluation braucht man nicht zwingend hunderttausende Goldexpansionen. Einige tausend gezielt geschichtete Fälle reichen, um die entscheidende Frage zu beantworten. Dabei sollte man nach Abkürzungsdichte, Sprache, Jahrhundert, Quelle und Segmenttyp stratifizieren.

Die wichtigste Auswertung ist **nicht** nur Expansion Accuracy:

| Test | Sinn |
|---|---|
| Expansion token/character accuracy | Ist die Expansion philologisch korrekt? |
| Recall@k / nDCG@k | Hilft sie tatsächlich dem Retrieval? |
| PR-AUC Äquivalenz | Werden Varianten besser zusammengeführt? |
| False-positive rate | Führt falsche Expansion zu falschen Nachbarn? |
| Few-shot extraction F1 | Verbessert sich die eigentliche Zielaufgabe? |

Falls B gegenüber A nur die Normalisierungsaccuracy verbessert, aber nDCG bzw. Extraktions-F1 nicht, sollte B **nicht** zum Embedding-Default werden.

## Few-shot-Auswahl: Relevanz, Diversität und Labelabdeckung

Für Demonstrationsselektion gibt es deutlich bessere Evidenz als für historische Abkürzungsexpansion. Liu et al. zeigten, dass semantisch ähnliche Beispiele für In-Context Learning systematisch besser als zufällige Beispiele sein können und berichteten bei bestimmten Aufgaben große Verbesserungen; sie stellten außerdem fest, dass task-spezifisch feinjustierte Retriever noch bessere Demonstrationen auswählen können. citeturn21search0turn21search4

Rubin, Herzig und Berant gingen einen Schritt weiter und lernten einen Retriever anhand der Wirkung eines Kandidatenbeispiels auf das Sprachmodell; auf drei Sequence-to-Sequence-Aufgaben übertraf dieser Ansatz die verglichenen Retrievalbaselines. citeturn21search1turn21search5 Das spricht stark dafür, den Vektorindex als **Kandidatenretriever** zu verwenden, aber die Demonstrationsauswahl als eigene, messbare Komponente zu behandeln.

Similarity-only hat allerdings ein klassisches Problem. Bei:

```text
query
 ├─ Beispiel A: sehr ähnlich, Label X
 ├─ Beispiel B: fast identisch zu A, Label X
 ├─ Beispiel C: fast identisch zu A, Label X
 └─ Beispiel D: etwas weniger ähnlich, enthält seltene Struktur Y
```

sind A+B+C möglicherweise drei nahezu redundante Promptbeispiele. Die Arbeit von Levy, Bogin und Berant zeigt bei compositional semantic parsing, dass kollektiv strukturdiverse Demonstrationen die Generalisierung gegenüber rein lokal ähnlichen Beispielen erheblich verbessern können. citeturn21search2turn21search6 Das ist keine direkte Garantie für historische Information Extraction, aber eine gute Begründung für einen kontrollierten Relevanz-/Diversitätsmix.

Ich würde deshalb diese Auswahl implementieren:

```text
Scope
  ↓
Top 50–100 nach semantischer Ähnlichkeit
  ↓
optional: leakage/group filtering
  ↓
reserviere Slots für notwendige Labels/Strukturen
  ↓
MMR auf verbleibenden Kandidaten
  ↓
4–12 endgültige Demonstrationen
```

MMR lässt sich einfach über die bereits vorhandenen Embeddings berechnen:

\[
\operatorname{score}(x)
=
\lambda\,\operatorname{sim}(q,x)
-
(1-\lambda)\max_{s\in S}\operatorname{sim}(x,s)
\]

Ein vernünftiger **Startwert**, ausdrücklich kein universeller Literaturwert, wäre etwa `λ = 0,7`: Relevanz bleibt dominant, starke Duplikate werden aber bestraft.

Für strukturierte Extraktion würde ich zusätzlich Coverage als Nebenbedingung behandeln. Sind beispielsweise vier Feldtypen zentral, kann die Selektion zunächst möglichst relevante Demonstrationen suchen, die diese Feldtypen abdecken, und erst danach die Restplätze per MMR vergeben. Formal kann man auch einen Coverage-Bonus ergänzen:

\[
\operatorname{score}(x)
=
\lambda_q\,sim(q,x)
-
\lambda_d\max_{s\in S} sim(x,s)
+
\beta\,\Delta coverage(x)
\]

Ich würde Labelabdeckung allerdings **nicht blind erzwingen**. Ein semantisch vollkommen unpassendes Beispiel nur wegen eines seltenen Labels kann schaden. Praktisch sollte deshalb zunächst ein Mindest-Relevanzthreshold gelten und Coverage nur innerhalb des plausiblen Kandidatenpools optimiert werden.

Vier Varianten sollten im Experiment gegeneinander laufen:

```text
Random
Similarity-only
Similarity + MMR
Similarity + label/structure coverage + MMR
```

Entscheidend ist nicht die durchschnittliche Cosine-Distanz der ausgewählten Beispiele, sondern die Extraktionsleistung des eigentlichen LLM: micro/macro F1, Feld-Exact-Match, Halluzinations-/Invalid-Output-Rate und insbesondere F1 für seltene Labels.

Der Retrievalindex selbst sollte parallel gegen exakte Suche validiert werden. Für beispielsweise 500 repräsentative Queries berechnet man zunächst die echten Top-k per vollständigem Dot Product und misst anschließend den HNSW-Recall unter unterschiedlichen Scopes. Für Near-Duplicate-Candidate-Generation würde ich als internes Qualitätsziel eher **≈98 % oder höher Recall@k** anstreben als maximale Geschwindigkeit; bei nur einer Million Segmenten besteht wenig Grund, aggressive ANN-Verluste zu akzeptieren.

## Ressourcenbudget für 160.000 und eine Million Segmente

Die größte steuerbare Größe ist die Vektordimension. Bei der vorgeschlagenen Voyage-Konfiguration mit **512 Dimensionen** ergibt sich allein für das numerische Array:

| Repräsentation, 512d | 160k Segmente | 1M Segmente |
|---|---:|---:|
| Float32 | **312,5 MiB** | **1,91 GiB** |
| FP16/BF16 | **156,3 MiB** | **0,95 GiB** |
| Int8 | **78,1 MiB** | **0,48 GiB** |

Diese Werte sind direkt `N × Dimension × Bytes pro Wert`; Metadaten und ANN-Graph sind noch nicht enthalten. `voyage-4-nano` ist ausdrücklich für niedrigere Dimensionen und quantisierte Ausgaben trainiert, und USearch unterstützt ebenfalls niedrigere Präzisionen. citeturn19view1turn19view3

Bei nur **256 Dimensionen** halbieren sich die Werte nochmals:

| Repräsentation, 256d | 160k | 1M |
|---|---:|---:|
| Float32 | 156,3 MiB | 0,95 GiB |
| FP16/BF16 | 78,1 MiB | 0,48 GiB |
| Int8 | 39,1 MiB | 0,24 GiB |

Das ist ein Grund, 256/512 Dimensionen im Domänenbenchmark explizit gegen 1024 zu testen. Eine Reduktion von 1024 auf 512 spart bei einer Million Float32-Vektoren fast zwei GiB, bevor der ANN-Graph überhaupt betrachtet wird.

Für HNSW muss zusätzlich der Nachbarschaftsgraph budgetiert werden. DuckDBs HNSW-Default illustriert die üblichen Parameter: `M=16`, `M0=2*M`, `ef_construction=128`. citeturn14search9 Als **Planungsabschätzung**, nicht als Zusage einer bestimmten Library, würde ich für Labels, Links und Verwaltungsdaten bei `M≈16` grob weitere **0,15–0,30 GiB pro eine Million Einträge** reservieren. Der echte Wert muss am ausgewählten USearch-Build gemessen werden.

Damit ist für den empfohlenen Fall ungefähr folgende Größenordnung realistisch:

| Profil | 160k | 1M |
|---|---:|---:|
| 512d BF16-Vektoren | 156 MiB | 0,95 GiB |
| HNSW-Overhead, grobe Engineering-Reserve | ~25–50 MiB | ~0,15–0,30 GiB |
| **ANN-Artefakt grob** | **~0,18–0,22 GiB** | **~1,1–1,3 GiB** |
| Scope-Bitset | ~20 KiB | ~122 KiB |

Mit einem **memory-mapped** Index bedeutet eine 1,2-GiB-Datei nicht automatisch 1,2 GiB private Prozess-RSS; Betriebssystem und Page Cache laden benötigte Seiten dynamisch. Genau dieser Punkt ist einer der Vorteile von USearch gegenüber einem Index, der beim Öffnen vollständig deserialisiert werden muss. citeturn19view3

Der lokale Embedding-Encoder kommt getrennt hinzu. Der `voyage-4-nano`-Model-Card nennt rund 0,3 Milliarden Parameter und BF16-Gewichte. Schon die nackten BF16-Gewichte liegen daher größenordnungsmäßig bei deutlich über einem halben Gigabyte; Framework, Tokenizer und Aktivierungen erhöhen den realen Prozessbedarf. citeturn19view1 Bei sehr knappen Laptops spricht dies entweder für einen kleineren lokalen Baseline-Encoder oder dafür, Query-Embeddings über eine API vom Nutzer-PC zu berechnen. Der Indexprozess und das Embeddingmodell müssen zudem nicht zwingend im selben Prozess oder dauerhaft gleichzeitig resident sein.

Für den Bulk-Build sollte immer streaming gearbeitet werden:

```text
1000–10000 Segmente lesen
→ expandieren
→ Embedding-Cache abfragen
→ nur Cache-Misses batchweise embedden
→ Vektorshard schreiben
→ Index ergänzen
→ Batch verwerfen
```

Dadurch muss zu keinem Zeitpunkt die Matrix aller eine Million Float32-Vektoren als Python-Array im RAM liegen.

Für die Storage-Planung würde ich auf einem 1M-Korpus etwa das **Zwei- bis Dreifache der endgültigen ANN-Größe** frei halten: kanonischer Vektorcache, aktueller Index und temporäre nächste Indexgeneration müssen beim atomaren Update zeitweise nebeneinander existieren. Das ist Disk-Budget, nicht RAM-Budget.

## Entscheidungsbild und Quellenbasis

Unter den genannten Anforderungen ergibt sich damit ein relativ klares Zielbild:

```text
                         ┌───────────────────────────┐
                         │ canonical corpus/server   │
                         │ texts + version manifests │
                         └─────────────┬─────────────┘
                                       │ diff
                                       ▼
┌────────────────────────────────────────────────────────────┐
│                        USER PC                             │
│                                                            │
│  original text                                             │
│       ↓                                                    │
│  deterministic abbreviation expansion                     │
│       ↓                                                    │
│  content-addressed expansion cache                         │
│       ↓                                                    │
│  embedding                                                │
│  ├─ API with user's key                                    │
│  └─ local CPU model                                        │
│       ↓                                                    │
│  content-addressed embedding cache                         │
│       ↓                                                    │
│  SQLite: hierarchy + metadata + versions                   │
│       │                                                    │
│       ├── narrow scope → exact vector search               │
│       │                                                    │
│       └── broad scope → USearch mmap HNSW                  │
│                          ↓                                 │
│                     exact rerank                           │
│                          ↓                                 │
│        similar passages / equivalence candidates           │
│                          ↓                                 │
│        similarity + coverage + MMR examples                │
└────────────────────────────────────────────────────────────┘
```

**Embedding-Entscheidung:** zuerst `voyage-4-large@512`, `voyage-4@512`, `voyage-4-nano@512`, `text-embedding-3-large@512` und einen kleinen lokalen multilingualen Baseline auf einem historischen Goldset vergleichen. Die heutigen API-Kosten für eine Million kurzer Segmente sind so niedrig, dass Qualitätsdifferenzen wichtiger sind als wenige Dollar Initialkosten. Die Voyage-4-Familie bekommt aufgrund ihres modellübergreifend kompatiblen Embeddingraums einen besonderen architektonischen Vorteil. citeturn18search10turn18search18turn19view1turn7view2

**Index-Entscheidung:** SQLite bleibt Source of Truth; USearch ist ein wegwerfbarer mmap-HNSW-Beschleuniger. `sqlite-vec` bzw. eine memmapped Matrix übernimmt exakte Suchen in kleinen Scopes. LanceDB ist Plan B, falls ein einzelner eingebetteter Store wichtiger ist als die klare Trennung der Verantwortlichkeiten. DuckDB VSS würde ich wegen seiner aktuellen RAM- und Persistence-Einschränkungen nicht einsetzen; Qdrant würde ich erst wählen, wenn ein lokaler zusätzlicher Dienst ausdrücklich akzeptabel wird. citeturn19view2turn19view3turn14search22turn14search16turn16search2

**Versionierungs-Entscheidung:** Embeddings werden nach *Textinhalt + Expansionversion + Modellfingerprint* adressiert, Dokumente über hierarchische Merkle-/Content-Hashes und ANN-Indizes über *Corpus Root + Modell + Engine + Parameter*. Ein neues Korpusrelease re-embeddet daher ausschließlich neue Inhalte; ein neuer Index kann jederzeit ohne erneuten Modellaufruf aus dem Vektorcache entstehen.

**Abkürzungs-Entscheidung:** Dictionary/Rules als Default, kontextsensitive Verfahren danach, LLM nur für Ambiguitäten und vollständig gecacht. Original und expandierte Ansicht bleiben erhalten. Ob für Retrieval A, B oder C verwendet wird, entscheidet ein Downstream-A/B-Test – nicht die intuitive Annahme, dass „normaler“ Text automatisch bessere Embeddings ergibt. Die historische Normalisierungsliteratur bietet gerade keine universelle Methode, die dies rechtfertigen würde. citeturn22search2turn22search30

**Few-shot-Entscheidung:** semantischer Retrievalpool → Relevanzschwelle → Label-/Strukturcoverage → MMR. Reine Ähnlichkeit ist ein starker Baseline und der Forschung zufolge deutlich besser als Random-Selektion, aber Diversität hat gerade bei struktureller Generalisierung einen eigenständigen Nutzen. Für die konkrete Extraktionsaufgabe muss der Gewinner anhand des finalen Extraktions-F1 bestimmt werden. citeturn21search4turn21search1turn21search6

Die wichtigsten Primär-/offiziellen Quellen hinter dieser Empfehlung sind: OpenAIs aktuelle Embedding-Modell- und Dimensionsdokumentation. citeturn7view0turn7view2turn1search0 Voyage-4-Modell-, Preis- und Open-Weight-Dokumentation. citeturn18search10turn18search18turn19view1 Die offiziellen Projekte von sqlite-vec und USearch. citeturn19view2turn19view3 LanceDBs Python-API zu Scalar-/Vector-Indizes, Prefiltering und Updates. citeturn14search22 DuckDBs aktuelle VSS-Dokumentation einschließlich RAM-, Persistence- und Update-Einschränkungen. citeturn14search16turn14search9 Qdrants Dokumentation zu Local Mode, Payload-Indizes und Quantisierung. citeturn16search2turn15search15turn15search28 Für historische Normalisierung Bollmann sowie Makarov/Clematide. citeturn22search2turn22search30 Für In-Context-Beispielauswahl Liu et al., Rubin et al. und Levy et al. citeturn21search4turn21search1turn21search6

**In einem Satz:** Für dieses System würde ich **auf dem Nutzer-PC expandieren und embedden, alle Embeddings content-addressed cachen, Hierarchie und Scopes in SQLite halten, kleine Scopes exakt durchsuchen, große Scopes über einen memory-mapped USearch-HNSW beschleunigen und Few-shot-Beispiele anschließend mit Coverage + MMR diversifizieren**; als ersten Embedding-Kandidaten würde ich aufgrund von Kosten, Multilingualität, 512/256-d-Kompression und insbesondere der API↔lokal-Kompatibilität die **Voyage-4-Familie** gegen OpenAI und einen kleinen lokalen E5-Baseline benchmarken. citeturn18search18turn19view1turn19view3