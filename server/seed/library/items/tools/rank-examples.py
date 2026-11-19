# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a19dc1-de53-7d4a-9742-36ebe8aaa9ac"
# name = "rank_examples"
# description = "Rank candidate examples by how close their documents are to the entry, using its stored vectors."
# runtime = "python"
# model_use = "none"
#
# [translations."de"]
# name = "rank_examples"
# description = "Ordnet Beispielkandidaten danach, wie nah ihre Dokumente dem Eintrag sind, anhand seiner gespeicherten Vektoren."
# input_labels = {"candidates" = "Beispielkandidaten", "records" = "Gespeicherte Vektoren"}
# input_descriptions = {"candidates" = "Die Beispiele, die gewählt werden können.", "records" = "Die gespeicherten Textvektoren des Eintrags und der Dokumente der Kandidaten."}
# setting_labels = {"count" = "Anzahl der Beispiele", "policy" = "Rangfolge"}
# setting_descriptions = {"count" = "Wie viele Beispiele höchstens zurückkommen.", "policy" = "Wie Beispiele gewählt werden: durch Vergleich ganzer Dokumente (mean_pooling) oder indem für jede Textstelle des Eintrags das nächste Beispiel gesucht wird, die längste Textstelle zuerst (subentry_selection)."}
# output_labels = {"examples" = "Beispiele", "note" = "Hinweis"}
# output_descriptions = {"examples" = "Die nächsten Beispiele, die besten zuerst, nie eines aus dem Dokument des Eintrags.", "note" = "Warum weniger Beispiele als verlangt zurückkamen; sonst leer."}
#
# [inputs.candidates]
# label = "Candidate examples"
# accepts = ["item_refs", "text_units"]
# required = true
# description = "The examples that may be chosen."
#
# [inputs.records]
# label = "Stored vectors"
# accepts = ["text_units"]
# required = true
# description = "The stored text vectors of the entry and of the candidates' documents."
#
# [parameters.count]
# label = "Number of examples"
# type = "integer"
# minimum = 1
# maximum = 100
# default = 5
# description = "How many examples to return at most."
#
# [parameters.policy]
# label = "Ranking"
# type = "enum"
# values = ["mean_pooling", "subentry_selection"]
# default = "mean_pooling"
# description = "How examples are chosen: by comparing whole documents (mean_pooling), or by finding the closest example for each passage of the entry, longest passage first (subentry_selection)."
#
# [outputs.examples]
# label = "Examples"
# kind = "item_refs"
# description = "The closest examples, best first, never one from the entry's own document."
#
# [outputs.note]
# label = "Note"
# kind = "text"
# description = "Why fewer examples came back than asked for; empty otherwise."
#
# [limits]
# timeout_seconds = 300
# memory_megabytes = 512
# output_megabytes = 2
# ///
# /// script
# requires-python = "==3.12.*"
# dependencies = []
# [tool.uv]
# exclude-newer = "2026-10-20T00:00:00Z"
# ///

# The example ranking of the embedding adapter (workflow design 0.4 and 0.8 R3): the one
# owner of ranking examples by vectors in DMW. It reads only vectors "Embed the corpus" stored
# for the Run's corpus version (records of kind corpus-vectors/1, written by encode_corpus)
# and never expands or encodes. Two policies, as v1 had:
#
# - mean_pooling (annotation): v1's NER pipeline, not the package
#   (legacy/pipelines/NER/src/ner/scripts/example_retrieval.py:46-86): each document is the
#   mean of its unit vectors; the score is the inner product of the two means.
# - subentry_selection (modelling, extraction): v1 OPA through the package's selection_logic
#   (legacy/deps/Embedding/src/embedding/selection_logic.py): each of the entry's units,
#   longest text first, adds the candidate of its best hit; the rest is filled by the
#   candidates the units' top 5 x count hits reach, by best score times the text length of
#   the unit that first reached them. A parity check against that v1 code is recorded in
#   the hand-over of "Embed the corpus" (2 Nov).
#
# A record of kind corpus-vectors/1 is little-endian: uint32 unit count n, uint32 dimension d,
# n uint32 unit text lengths (code points of header + " " + subentry), then n x d float32,
# each unit vector L2-normalised.

import array
import base64
import struct
import sys

RECORD_KIND = "corpus-vectors/1"
EMBED_THE_CORPUS = "Embed the corpus"


def vectors_of(data):
    """A record's unit vectors (lists of floats) and their text lengths."""
    if len(data) < 8:
        raise ValueError("A corpus-vectors/1 record is shorter than its header.")
    count, dimension = struct.unpack_from("<II", data, 0)
    lengths_end = 8 + 4 * count
    if count < 1 or dimension < 1 or len(data) != lengths_end + 4 * count * dimension:
        raise ValueError("A corpus-vectors/1 record does not hold what its header says.")
    lengths = list(struct.unpack_from(f"<{count}I", data, 8))
    values = array.array("f")
    values.frombytes(data[lengths_end:])
    if sys.byteorder != "little":
        values.byteswap()
    vectors = [
        values[index * dimension : (index + 1) * dimension].tolist() for index in range(count)
    ]
    return vectors, lengths


def dot(left, right):
    return sum(a * b for a, b in zip(left, right, strict=True))


def mean(vectors):
    return [sum(column) / len(vectors) for column in zip(*vectors, strict=True)]


def rank_by_mean(entry, candidates, count):
    """v1 NER: the inner product of the mean vectors; ties by candidate reference."""
    query = mean(entry[0])
    scored = [(dot(query, mean(vectors)), item) for item, (vectors, _) in candidates.items()]
    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    return [(item, score) for score, item in scored[:count]]


def rank_by_subentries(entry, candidates, count):
    """v1 OPA's selection_logic (legacy/deps/Embedding/src/embedding/selection_logic.py, as v1
    ran it, legacy commit bd7b237) over the candidates' unit vectors. This follows v1's code
    until the package's own copy is fixed upstream; then this calls it and the copy goes.
    Equal to v1's in 500 of 500 random fictional cases (parity check, 2 Nov hand-over). The
    pinned package's own copy cannot be called today:
    at 0.5.0 it reads `Hit.id_`, which its `Hit` no longer has (AttributeError on any input;
    also on its dev and main branches). As v1 ran it, a chosen candidate keeps the score it
    was chosen with (v1's updates compared a subentry ID with a candidate ID and never
    matched), and the result is sorted by that score, rounded to five places as v1's `Hit`."""
    units = [(vector, length) for vector, length in zip(entry[0], entry[1], strict=True)]
    units.sort(key=lambda unit: -unit[1])  # longest first; Python's sort keeps ties in order
    hits_per_unit = []
    for vector, length in units:
        hits = [
            (round(dot(vector, candidate_vector), 5), item)
            for item, (vectors, _) in candidates.items()
            for candidate_vector in vectors
        ]
        hits.sort(key=lambda hit: (-hit[0], hit[1]))
        hits_per_unit.append((hits[: count * 5], length))
    chosen = {}
    for hits, _ in hits_per_unit:  # level 1: each unit adds the candidate of its best hit
        if hits and hits[0][1] not in chosen and len(chosen) < count:
            chosen[hits[0][1]] = hits[0][0]
    pool = {}
    if len(chosen) < count:  # level 2: score x the length of the unit that first found it
        for hits, length in hits_per_unit:
            for score, item in hits:
                if item in chosen:
                    continue
                if item not in pool:
                    pool[item] = [score, length]
                elif score > pool[item][0]:
                    pool[item][0] = score
        ordered = sorted(pool.items(), key=lambda entry: -entry[1][0] * entry[1][1])
        for item, (score, _) in ordered[: count - len(chosen)]:
            chosen[item] = score
    return sorted(chosen.items(), key=lambda pair: -pair[1])


def ranked(scope, texts, count, policy):
    """The examples and the note, from the frozen records' descriptor and unit texts."""
    if (
        scope is None
        or scope.get("kind") != "derived_records"
        or scope.get("record_kind") != RECORD_KIND
    ):
        raise ValueError(f"The records input must be derived_records@1 of kind {RECORD_KIND}.")
    if scope["status"] != "complete":
        return [], f'This corpus version has no complete index yet: run "{EMBED_THE_CORPUS}".'
    if scope["subject"] is None:
        return [], "The entry is not a document of this corpus version."
    vectors = {
        document: vectors_of(base64.b64decode(text, validate=True))
        for document, text in texts.items()
    }
    entry = vectors[scope["subject"]]
    candidates = {
        candidate["item"]: vectors[candidate["document"]] for candidate in scope["candidates"]
    }
    if not candidates:
        return [], "No candidate was eligible."
    rank = rank_by_mean if policy == "mean_pooling" else rank_by_subentries
    results = rank(entry, candidates, count)
    note = "" if len(results) == count else f"Only {len(candidates)} candidates were eligible."
    # Each hit names the candidate example item itself, never its document (RankedReference
    # reads a bare `<id>@<version>` as a document version without `refers_to`).
    return [{"ref": item, "score": score, "refers_to": "item"} for item, score in results], note


def main():
    from dmw_tool_sdk import iter_text_units, read_request, scope_of, write_result

    request = read_request()
    parameters = request["parameters"]
    texts = {unit["unit"]: unit["text"] for unit in iter_text_units("records")}
    examples, note = ranked(scope_of("records"), texts, parameters["count"], parameters["policy"])
    write_result({"examples": examples, "note": note})


if __name__ == "__main__":
    main()
