# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a19dd4-065b-7e3d-ac45-f74a203ac87f"
# name = "encode_corpus"
# description = "Encode a corpus's expanded entries with the pinned embedding model, one vector per subentry with its header, as stored records."
# runtime = "python"
# model_use = "embedding"
#
# [translations."de"]
# name = "encode_corpus"
# description = "Kodiert die erweiterten Einträge eines Korpus mit dem gebundenen Embedding-Modell, ein Vektor je Untereintrag mit seinem Kopf, als gespeicherte Datensätze."
# input_labels = {"expanded" = "Ausgeschriebene Einträge"}
# input_descriptions = {"expanded" = "Kopf und Untereinträge jedes Dokuments mit ausgeschriebenen Abkürzungen, aus einem früheren Schritt desselben Durchlaufs."}
# setting_labels = {"batch_size" = "Stapelgröße", "header_type" = "Kopfteil", "part_type" = "Untereintragsteil"}
# setting_descriptions = {"batch_size" = "Wie viele Texte gemeinsam kodiert werden; mehr ist schneller, braucht aber mehr Speicher.", "header_type" = "Welche Art von Textteil als Kopf eines Dokuments gilt.", "part_type" = "Welche Art von Textteil als Untereintrag gilt."}
# output_labels = {"vectors" = "Gespeicherte Vektoren"}
# output_descriptions = {"vectors" = "Ein gespeicherter Datensatz je Dokument, um später ähnliche Einträge zu finden: ein Vektor für jeden Untereintrag, zusammen mit dem Kopf des Dokuments gelesen, oder für den Kopf allein, wo es keine gibt, und die Länge jedes Textes vor dem Ausschreiben der Abkürzungen."}
#
# [inputs.expanded]
# label = "Expanded entries"
# accepts = ["derived"]
# required = true
# description = "Each document's header and subentries with abbreviations written out, from an earlier step of the same Run."
#
# [parameters.batch_size]
# label = "Batch size"
# type = "integer"
# minimum = 1
# maximum = 512
# default = 32
# description = "How many texts are encoded together; more is faster but needs more memory."
#
# [parameters.header_type]
# label = "Header part"
# type = "string"
# default = "head"
# description = "Which kind of text part counts as a document's header."
#
# [parameters.part_type]
# label = "Subentry part"
# type = "string"
# default = "subentry"
# description = "Which kind of text part counts as a subentry."
#
# [outputs.vectors]
# label = "Stored vectors"
# kind = "derived_records"
# description = "One stored record per document, to find similar entries later: a vector for each subentry read together with the document's header, or for the header alone where there are none, and each text's length before abbreviations were written out."
#
# [model]
# location = "local"
# id = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"
# revision = "4328cf26390c98c5e3c738b4460a05b95f4911f5"
# dimension = 768
#
# [limits]
# timeout_seconds = 14400
# memory_megabytes = 8192
# output_megabytes = 1100
# ///
# /// script
# requires-python = "==3.12.*"
# dependencies = ["embedding[encode]==0.5.1"]
# [tool.uv]
# exclude-newer = "2026-10-20T00:00:00Z"
# ///

# The corpus encoding of the embedding adapter (workflow design 0.4, "Embed the corpus"; 0.8
# R2), beside embed_units, which keeps its own job unchanged: a PC-local index of a small scope,
# such as the ontology terms "Match equivalent terms" compares. Both encode through the pinned
# package. This one encodes only what the Run's expand step gave it: the documents "Embed the corpus"
# found without vectors (scope `without_records`), so a corpus update re-encodes only its
# changed documents. One vector per subentry, its text the document's header, a space and the
# subentry, as v1 encoded it (legacy/deps/Embedding/src/embedding/lemma_embedding.py:177-182);
# a document without subentries is one vector of its header. Vectors are L2-normalised, as
# v1's were. The package encodes (LocalSentenceTransformer); expansion happened before, in
# expand_abbreviations, with the project's one abbreviation table.
#
# Each record is corpus-vectors/1, little-endian: uint32 unit count n, uint32 dimension d,
# n uint32 raw text lengths (code points of header + " " + subentry, before expansion, as
# v1's selection_logic weighed them), then n x d float32. rank_examples reads it.

import base64
import hashlib
import json
import math
import struct
from pathlib import Path

RECORD_KIND = "corpus-vectors/1"
PREPROCESSING = "expanded/header-plus-subentry/1"
RECORDS_FORMAT = "dmw-derived-records/1"
ENCODE_CHUNK = 1024


def canonical(value):
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def segment(unit):
    """A unit reference's document and its last step's type and ordinal (`type.n`)."""
    document, separator, path = unit.partition("#")
    if not separator:
        return document, None, 0
    step = path.rsplit("/", 1)[-1]
    kind, _, ordinal = step.partition(".")
    return document, kind, int(ordinal) if ordinal else 0


def documents_of(units, header_type, part_type):
    """Each document's texts to encode, in reading order, with their raw lengths: header +
    " " + each part, or the header alone. Units of other types are not encoded."""
    documents = {}
    for unit in units:
        document, kind, ordinal = segment(unit["unit"])
        entry = documents.setdefault(document, {"header": None, "parts": []})
        if kind == header_type:
            entry["header"] = (unit["text"], unit["raw_length"])
        elif kind == part_type:
            entry["parts"].append((ordinal, unit["text"], unit["raw_length"]))
    result = {}
    for document, entry in documents.items():
        header_text, header_length = entry["header"] or ("", 0)
        parts = sorted(entry["parts"])
        if parts:
            texts = [
                (f"{header_text} {text}".strip(), header_length + 1 + length)
                for _, text, length in parts
            ]
        else:
            texts = [(header_text, header_length)]
        if any(text for text, _ in texts):
            result[document] = texts
    return result


def normalised(vector):
    norm = math.sqrt(sum(value * value for value in vector))
    return [value / norm for value in vector] if norm > 0 else list(vector)


def record_bytes(vectors, lengths, dimension):
    """A corpus-vectors/1 record."""
    if len(vectors) != len(lengths) or any(len(vector) != dimension for vector in vectors):
        raise ValueError("Every vector of a record has the model's dimension.")
    head = struct.pack(f"<II{len(lengths)}I", len(vectors), dimension, *lengths)
    return head + b"".join(struct.pack(f"<{dimension}f", *vector) for vector in vectors)


def expanded_units(reference, folder):
    """The units of an expanded-units/1 derived value, checked against its manifest."""
    manifest = reference["manifest"]
    if reference["kind"] != "expanded-units/1" or manifest.get("format") != "expanded-units/1":
        raise ValueError("The expanded input must be expanded-units/1 from expand_abbreviations.")
    if (
        "sha256:" + hashlib.sha256(canonical(manifest).encode("utf-8")).hexdigest()
        != reference["digest"]
    ):
        raise ValueError("The expanded units' manifest does not match its digest.")
    (entry,) = manifest["files"]
    path = folder / entry["path"]
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for line in handle:
            digest.update(line)
    if "sha256:" + digest.hexdigest() != entry["sha256"]:
        raise ValueError("The expanded units changed after expand_abbreviations wrote them.")
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            yield json.loads(line)


def main():
    from dmw_tool_sdk import (
        derived_data,
        file_reference,
        model,
        model_folder,
        output_folder,
        read_request,
        report_progress,
        write_result,
    )
    from embedding.local_encoder import LocalSentenceTransformer, resolve_cached_model

    request = read_request()
    parameters = request["parameters"]
    reference = request["inputs"]["expanded"]
    units = expanded_units(reference, Path(derived_data(reference["digest"])))
    documents = documents_of(units, parameters["header_type"], parameters["part_type"])
    identity_model = model()
    cached = resolve_cached_model(model_folder(), identity_model["id"], identity_model["revision"])
    # On the PC's graphics card when torch sees one, else on the CPU (Johannes, 3 Nov 2026).
    encoder = LocalSentenceTransformer(
        cached.path, device="auto", batch_size=parameters["batch_size"]
    )
    dimension = encoder.dimension
    if dimension != identity_model["dimension"]:
        raise ValueError("The embedding model's dimension differs from the tool's header.")
    identity = {
        "encoder": {
            "id": identity_model["id"],
            "revision": cached.revision,
            "dimension": dimension,
        },
        "package": "embedding 0.5.1",
        "preprocessing": PREPROCESSING,
        "normalisation": "l2",
        "abbreviation_table": reference["manifest"]["table"],
        "header_type": parameters["header_type"],
        "part_type": parameters["part_type"],
    }
    file = output_folder("vectors") / "records.jsonl"
    total, done = sum(len(texts) for texts in documents.values()), 0
    with file.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(
            canonical({"format": RECORDS_FORMAT, "kind": RECORD_KIND, "identity": identity}) + "\n"
        )
        pending = []  # (document, texts), encoded a chunk of units at a time
        for document, texts in sorted(documents.items()):
            pending.append((document, texts))
            if sum(len(texts) for _, texts in pending) >= ENCODE_CHUNK:
                done += write_records(handle, pending, encoder, dimension)
                report_progress(done, total)
                pending = []
        done += write_records(handle, pending, encoder, dimension)
        report_progress(done, total)
    write_result(
        {
            "vectors": {
                "kind": RECORD_KIND,
                "identity": identity,
                "records": file_reference(file),
                "record_count": len(documents),
            }
        }
    )


def write_records(handle, pending, encoder, dimension):
    """Encode the pending documents' texts in one call and write one record line each."""
    texts = [text for _, document_texts in pending for text, _ in document_texts]
    if not texts:
        return 0
    vectors = iter(encoder.encode(texts))
    for document, document_texts in pending:
        own = [normalised(next(vectors)) for _ in document_texts]
        data = record_bytes(own, [length for _, length in document_texts], dimension)
        handle.write(
            canonical({"document": document, "data": base64.b64encode(data).decode("ascii")}) + "\n"
        )
    return len(texts)


if __name__ == "__main__":
    main()
